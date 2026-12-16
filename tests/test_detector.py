"""Tests du détecteur CamemBERT (src/models/camembert_detector.py), sans modèle entraîné."""

import pytest
import torch

from src.models.camembert_detector import (
    CamembertDetector,
    TokenPrediction,
    merge_passages,
    tokens_to_entities,
)
from src.models.labels import CATEGORIES, ID2LABEL, LABEL2ID, LABELS


def tokens(texte, *morceaux):
    """Construit les tokens à partir de (morceau, étiquette) ou (morceau, étiquette, score)."""
    resultat, position = [], 0
    for morceau, label, *score in morceaux:
        start = texte.index(morceau, position)
        position = start + len(morceau)
        resultat.append(TokenPrediction(start, position, label, score[0] if score else 1.0))
    return resultat


def lisibles(entites):
    return [(e.text, e.label) for e in entites]


# --- Regroupement des tokens -----------------------------------------------------------------

def test_regroupement_et_score_moyen():
    texte = "Bonjour Koné Moussa."
    (entite,) = tokens_to_entities(texte, tokens(
        texte, ("Bonjour", "O"), ("Kon", "B-NOM", 0.9), ("é", "I-NOM", 0.8), ("Moussa", "I-NOM", 0.7),
        (".", "O")))
    assert (entite.text, entite.label) == ("Koné Moussa", "NOM")
    assert texte[entite.start:entite.end] == entite.text
    assert entite.score == pytest.approx(0.8)


def test_b_separe_deux_entites_voisines():
    texte = "Awa Moussa"
    assert lisibles(tokens_to_entities(texte, tokens(texte, ("Awa", "B-NOM"), ("Moussa", "B-NOM")))) == [
        ("Awa", "NOM"), ("Moussa", "NOM")]


def test_i_sans_b_ouvre_une_entite():
    texte = "chez Awa, a@b.fr"
    resultat = tokens_to_entities(texte, tokens(
        texte, ("chez", "O"), ("Awa", "I-NOM"), (",", "O"), ("a@b.fr", "I-EMAIL")))
    assert lisibles(resultat) == [("Awa", "NOM"), ("a@b.fr", "EMAIL")]


def test_extension_au_mot_entier():
    texte = "Mme Coulibaly arrive"
    resultat = tokens_to_entities(texte, tokens(
        texte, ("Mme", "O"), ("Cou", "O"), ("li", "B-NOM"), ("baly", "O"), ("arrive", "O")))
    assert lisibles(resultat) == [("Coulibaly", "NOM")]


def test_extension_s_arrete_a_la_ponctuation():
    texte = "l'ami d'Awa."
    assert lisibles(tokens_to_entities(texte, tokens(texte, ("Awa", "B-NOM"), (".", "O")))) == [
        ("Awa", "NOM")]


@pytest.mark.parametrize(("token", "attendu"), [
    ("75011.", "75011"),            # le tokenizer colle le point aux chiffres
    ("(42685", "42685"),            # parenthèse ouverte seule
    ("(88).3343", "(88).3343"),     # paire de parenthèses gardée
    ("+225", "+225"),
    ("Abidjan2024!", "Abidjan2024!"),  # « ! » peut finir un mot de passe
])
def test_ponctuation_au_bord(token, attendu):
    assert lisibles(tokens_to_entities(token, tokens(token, (token, "B-ADRESSE")))) == [
        (attendu, "ADRESSE")]


def test_deux_groupes_dans_un_mot_n_en_font_qu_un():
    texte = "Coulibaly"
    resultat = tokens_to_entities(texte, tokens(
        texte, ("Couli", "B-NOM", 0.9), ("baly", "B-ADRESSE", 0.4)))
    assert lisibles(resultat) == [("Coulibaly", "NOM")]


# --- Réunion des passages --------------------------------------------------------------------

def test_passages_gardent_la_prediction_la_plus_loin_du_bord():
    # « c » est au bord du premier passage et plus au centre dans le second
    premier = [TokenPrediction(i, i + 1, "O", 1.0) for i in range(3)]
    second = [TokenPrediction(i, i + 1, "B-NOM" if i == 2 else "O", 1.0) for i in range(1, 6)]
    reunis = merge_passages([premier, second])
    assert [t.start for t in reunis] == [0, 1, 2, 3, 4, 5]
    assert reunis[2].label == "B-NOM"


# --- Détecteur complet, avec un petit modèle non entraîné ------------------------------------

@pytest.fixture(scope="module")
def tokenizer():
    from transformers import AutoTokenizer

    try:
        return AutoTokenizer.from_pretrained("almanach/camembert-base")
    except OSError:
        pytest.skip("tokenizer CamemBERT indisponible (pas de connexion ni de cache)")


def sauver_petit_modele(dossier, tokenizer, id2label):
    from transformers import CamembertConfig, CamembertForTokenClassification

    torch.manual_seed(0)
    config = CamembertConfig(
        vocab_size=len(tokenizer), hidden_size=16, num_hidden_layers=1, num_attention_heads=2,
        intermediate_size=16, max_position_embeddings=514, pad_token_id=tokenizer.pad_token_id,
        id2label=id2label, label2id={label: i for i, label in id2label.items()},
    )
    CamembertForTokenClassification(config).save_pretrained(dossier)
    tokenizer.save_pretrained(dossier)
    return dossier


@pytest.fixture(scope="module")
def detector(tmp_path_factory, tokenizer):
    return CamembertDetector(sauver_petit_modele(tmp_path_factory.mktemp("modele"), tokenizer, ID2LABEL))


def test_detect_respecte_le_contrat_sur_un_texte_long(detector):
    texte = "Bonjour Koné Moussa, né le 03/07/2000 à Bouaké.\n" * 100  # plusieurs passages
    assert len(detector._predict_passages(texte)) > 1
    entites = detector.detect(texte)
    assert entites
    fin_precedente = 0
    for e in entites:
        assert fin_precedente <= e.start < e.end <= len(texte)
        assert e.text == texte[e.start:e.end] == e.text.strip()
        assert e.label in CATEGORIES
        assert 0 <= e.score <= 1
        fin_precedente = e.end


def test_lots_et_passages_ne_changent_pas_le_resultat(detector, monkeypatch):
    texte = "Bonjour Koné Moussa, né le 03/07/2000 à Bouaké.\n" * 100
    attendu = [(e.start, e.end, e.label) for e in detector.detect(texte)]
    monkeypatch.setattr(detector, "batch_size", 1)
    assert [(e.start, e.end, e.label) for e in detector.detect(texte)] == attendu


def test_texte_vide(detector):
    assert detector.detect("") == [] and detector.detect("  \n ") == []


def test_dossier_sans_modele(tmp_path):
    with pytest.raises(FileNotFoundError):
        CamembertDetector(tmp_path)


def test_modele_avec_d_autres_etiquettes_refuse(tmp_path, tokenizer):
    with pytest.raises(ValueError, match="étiquettes"):
        CamembertDetector(sauver_petit_modele(tmp_path, tokenizer, {0: "O", 1: "B-NOM", 2: "I-NOM"}))


# --- Aller-retour avec l'alignement d'entraînement -------------------------------------------

def test_aller_retour_entites_bio_entites(tokenizer):
    """Un modèle parfait doit retrouver exactement les entités annotées."""
    from scripts.data.alignment import encode_example

    texte = "Je soussigné Koné Moussa, né le 03/07/2000, joignable à a.b@mail.fr. " * 30
    entites = []
    for valeur, label in [("Koné Moussa", "NOM"), ("03/07/2000", "DATE_NAISSANCE"), ("a.b@mail.fr", "EMAIL")]:
        position = texte.find(valeur)
        while position != -1:
            entites.append({"start": position, "end": position + len(valeur), "label": label})
            position = texte.find(valeur, position + 1)
    entites.sort(key=lambda e: e["start"])
    exemple = {"id": "manuel_000", "source": "manuel", "text": texte, "entities": entites}

    encodes = encode_example(exemple, tokenizer, max_length=64, stride=16)
    offsets = tokenizer(texte, truncation=True, max_length=64, stride=16,
                        return_overflowing_tokens=True, return_offsets_mapping=True)["offset_mapping"]
    passages = [
        [TokenPrediction(s, e, LABELS[label], 1.0)
         for (s, e), label in zip(positions, passage["labels"], strict=True) if label >= LABEL2ID["O"]]
        for positions, passage in zip(offsets, encodes, strict=True)
    ]
    assert len(passages) > 1
    retrouvees = tokens_to_entities(texte, merge_passages(passages))
    assert [(e.start, e.end, e.label) for e in retrouvees] == [
        (e["start"], e["end"], e["label"]) for e in entites]
