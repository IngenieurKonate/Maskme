"""Tests des scripts de préparation des données (scripts/data/)."""

import re
from collections import Counter

import pytest

from scripts.data.cleaning import check_example, check_manual_example, clean_dataset, clean_example
from scripts.data.manual_test import build_manual_test, parse_annotated
from scripts.data.splitting import make_splits
from src.models.labels import ALL_CATEGORIES, CATEGORIES, ID2LABEL, RULE_CATEGORIES


def exemple(source, texte, *entites, language=None):
    """Construit un exemple brut ; chaque entité est (valeur, étiquette d'origine)."""
    resultat, debut = [], 0
    for valeur, label in entites:
        start = texte.index(valeur, debut)
        resultat.append({"start": start, "end": start + len(valeur), "label": label})
        debut = start + len(valeur)
    langue = language or {"ai4privacy": "fr", "gretel": "France"}[source]
    return {"id": f"{source}_000001", "source": source, "language": langue, "text": texte, "entities": resultat}


def valeurs(propre):
    return [(propre["text"][e["start"]:e["end"]], e["label"]) for e in propre["entities"]]


# --- Nettoyage -------------------------------------------------------------------------------

def test_conversion_et_etiquettes_ignorees():
    brut = exemple("ai4privacy", "Mot de passe xK9pL2 pour Awa, IBAN FR7630006000011234567890189",
                   ("xK9pL2", "PASSWORD"), ("Awa", "FIRSTNAME"), ("FR7630006000011234567890189", "IBAN"))
    assert valeurs(clean_example(brut)) == [("xK9pL2", "MOT_DE_PASSE"), ("Awa", "NOM")]


def test_nom_fusionne_sur_espace_mais_pas_sur_virgule():
    brut = exemple("ai4privacy", "Présents : Moussa Koné, Awa Traoré.",
                   ("Moussa", "FIRSTNAME"), ("Koné", "LASTNAME"), ("Awa", "FIRSTNAME"), ("Traoré", "LASTNAME"))
    assert valeurs(clean_example(brut)) == [("Moussa Koné", "NOM"), ("Awa Traoré", "NOM")]


def test_adresse_fusionnee_sur_virgule():
    brut = exemple("ai4privacy", "J'habite 12 rue des Lilas, 75011 Paris.",
                   ("12", "BUILDINGNUMBER"), ("rue des Lilas", "STREET"), ("75011", "ZIPCODE"), ("Paris", "CITY"))
    assert valeurs(clean_example(brut)) == [("12 rue des Lilas, 75011 Paris", "ADRESSE")]


def test_ville_isolee_devient_O():
    brut = exemple("ai4privacy", "Le séminaire aura lieu à Lyon, Rhône.", ("Lyon", "CITY"), ("Rhône", "STATE"))
    assert valeurs(clean_example(brut)) == []


def test_emails_voisins_non_fusionnes():
    brut = exemple("ai4privacy", "Écrire à a@b.fr, c@d.fr", ("a@b.fr", "EMAIL"), ("c@d.fr", "EMAIL"))
    assert len(clean_example(brut)["entities"]) == 2


def test_chevauchement_civilite_et_doublon():
    texte = "Contrat signé par Mme Dörthe Hesse-Losekann le 3 mai."
    brut = exemple("gretel", texte, ("Mme Dörthe Hesse-Losekann", "name"))
    brut["entities"].append({"start": texte.index("Dörthe"), "end": texte.index(" le"), "label": "name"})
    assert valeurs(clean_example(brut)) == [("Dörthe Hesse-Losekann", "NOM")]


def test_champs_a_remplir_et_roles_passent_en_O():
    brut = exemple("gretel", "Entre le Prêteur et [Nom du salarié], né le [date de naissance], Salarié.",
                   ("le Prêteur", "name"), ("[Nom du salarié]", "name"),
                   ("[date de naissance]", "date_of_birth"), ("Salarié", "name"))
    assert valeurs(clean_example(brut)) == []


def test_mot_de_passe_avec_tirets_bas_garde_mais_nom_avec_tiret_bas_retire():
    brut = exemple("gretel", "Utilisateur ID_Utilisateur, mot de passe __hRsJc4dHJA, ou [mot de passe]",
                   ("ID_Utilisateur", "name"), ("__hRsJc4dHJA", "password"), ("[mot de passe]", "password"))
    assert valeurs(clean_example(brut)) == [("__hRsJc4dHJA", "MOT_DE_PASSE")]


@pytest.mark.parametrize(("texte", "gardee"), [
    ("Awa est née le 03/07/2000.", True),
    ("Je soussigné(e), né(e) le 03/07/2000 à Bouaké", True),
    ("Votre date de naissance : 03/07/2000", True),
    ("03/07/2000 est votre date de naissance.", True),
    ("Les personnes nées avant le 03/07/2000", True),
    ("Une séance de formation le 03/07/2000.", False),
    ("À notre connaissance, la réunion est le 03/07/2000.", False),  # contient « naissance »
    ("Merci de ne le partager qu'après le 03/07/2000.", False),  # « ne » n'est pas « né »
])
def test_date_de_naissance_ai4privacy_seulement_avec_contexte(texte, gardee):
    propre = clean_example(exemple("ai4privacy", texte, ("03/07/2000", "DOB")))
    assert valeurs(propre) == ([("03/07/2000", "DATE_NAISSANCE")] if gardee else [])


def test_date_de_naissance_gretel_toujours_gardee():
    brut = exemple("gretel", '"1","Awa Koné","1923-08-22"', ("1923-08-22", "date_of_birth"))
    assert valeurs(clean_example(brut)) == [("1923-08-22", "DATE_NAISSANCE")]


def test_espaces_au_bord_retires():
    brut = exemple("ai4privacy", "Appelez  06 12 34 56 78 demain", (" 06 12 34 56 78 ", "PHONENUMBER"))
    assert valeurs(clean_example(brut)) == [("06 12 34 56 78", "TELEPHONE")]


def test_clean_dataset_filtre_langue_et_doublons():
    a = exemple("ai4privacy", "Bonjour Awa", ("Awa", "FIRSTNAME"))
    b = dict(a, id="ai4privacy_000002")
    c = exemple("ai4privacy", "Hello Awa", ("Awa", "FIRSTNAME"), language="en")
    propres, stats = clean_dataset([a, b, c])
    assert len(propres) == 1
    assert stats["texte_en_double"] == 1 and stats["autre_langue"] == 1
    check_example(propres[0])


# --- Découpage -------------------------------------------------------------------------------

def faux_exemples(source, n):
    return [{"id": f"{source}_{i:06d}", "source": source, "text": str(i), "entities": []} for i in range(n)]


def test_splits_stratifies_sans_fuite_et_reproductibles():
    sources = {"ai4privacy": faux_exemples("ai4privacy", 1000), "gretel": faux_exemples("gretel", 100)}
    splits = make_splits(sources)
    ids = [{e["id"] for e in splits[nom]} for nom in ("train", "validation", "test")]
    assert not (ids[0] & ids[1]) and not (ids[0] & ids[2]) and not (ids[1] & ids[2])
    assert sum(len(i) for i in ids) == 1100
    gretel_par_split = [sum(e["source"] == "gretel" for e in splits[nom]) for nom in ("train", "validation", "test")]
    assert gretel_par_split == [80, 10, 10]
    assert make_splits(sources) == splits


# --- Test manuel -----------------------------------------------------------------------------

def test_parse_annotated():
    texte, entites = parse_annotated("Je suis [[NOM|Awa]], tél [[TELEPHONE|07 08]].")
    assert texte == "Je suis Awa, tél 07 08."
    assert [texte[e["start"]:e["end"]] for e in entites] == ["Awa", "07 08"]


def luhn(numero):
    chiffres = [int(c) for c in re.sub(r"\D", "", numero)]
    total = 0
    for i, c in enumerate(reversed(chiffres)):
        if i % 2:
            c = c * 2 - 9 if c * 2 > 9 else c * 2
        total += c
    return total % 10 == 0


def iban_valide(iban):
    iban = iban.replace(" ", "")
    return int("".join(str(int(c, 36)) for c in iban[4:] + iban[:4])) % 97 == 1


def test_test_manuel_valide_et_complet():
    exemples = build_manual_test()
    assert len(exemples) >= 100
    for e in exemples:
        check_manual_example(e)
    compte = Counter(ent["label"] for e in exemples for ent in e["entities"])
    assert set(compte) == set(ALL_CATEGORIES)
    assert min(compte.values()) >= 10, compte
    for e in exemples:
        for ent in e["entities"]:
            valeur = e["text"][ent["start"]:ent["end"]]
            if ent["label"] == "CARTE_BANCAIRE":
                assert luhn(valeur), valeur
            if ent["label"] == "IBAN":
                assert iban_valide(valeur), valeur


# --- Alignement ------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def tokenizer():
    transformers = pytest.importorskip("transformers")
    try:
        return transformers.AutoTokenizer.from_pretrained("almanach/camembert-base")
    except OSError:
        pytest.skip("tokenizer CamemBERT indisponible (pas de connexion ni de cache)")


def test_alignement_bio(tokenizer):
    from scripts.data.alignment import IGNORE, encode_example

    texte = "Je soussigné Koné Moussa, né le 03/07/2000."
    exemple_propre = {"id": "manuel_000", "source": "manuel", "text": texte, "entities": [
        {"start": 13, "end": 24, "label": "NOM"}, {"start": 32, "end": 42, "label": "DATE_NAISSANCE"}]}
    (passage,) = encode_example(exemple_propre, tokenizer)
    labels = passage["labels"]
    assert labels[0] == IGNORE and labels[-1] == IGNORE
    etiquettes = [ID2LABEL[x] for x in labels[1:-1]]
    assert etiquettes.count("B-NOM") == 1 and etiquettes.count("B-DATE_NAISSANCE") == 1
    assert "I-NOM" in etiquettes
    assert all(not x.endswith(tuple(RULE_CATEGORIES)) for x in etiquettes)
    assert {e.split("-", 1)[-1] for e in etiquettes} <= set(CATEGORIES) | {"O"}


def test_alignement_texte_long_en_passages(tokenizer):
    from scripts.data.alignment import encode_example

    texte = "Bonjour Awa. " * 400
    entites = [{"start": m.start(), "end": m.end(), "label": "NOM"} for m in re.finditer("Awa", texte)]
    passages = encode_example({"id": "x_1", "source": "manuel", "text": texte, "entities": entites},
                              tokenizer, max_length=128, stride=32)
    assert len(passages) > 1
    assert all(len(p["input_ids"]) <= 128 for p in passages)
    assert all(len(p["labels"]) == len(p["input_ids"]) for p in passages)


def test_exemples_des_regles():
    from scripts.data.rules_test import CATEGORIES_EVALUEES, build_rules_test

    exemples = build_rules_test()
    for e in exemples:
        check_manual_example(e)
    compte = Counter(ent["label"] for e in exemples for ent in e["entities"])
    assert set(compte) == set(CATEGORIES_EVALUEES)
    assert min(compte.values()) >= 10
    assert sum(not e["entities"] for e in exemples) >= 3  # pièges sans annotation
    assert len({e["id"] for e in exemples}) == len(exemples)
