"""Nettoyage des datasets et conversion vers les catégories du modèle (tâche B2).

Applique les règles de docs/PRD.md, section 12.1. Pour chaque exemple :

1. garder seulement les étiquettes converties vers une catégorie du modèle ;
2. retirer les espaces au bord des entités, écarter les positions invalides ;
3. passer en O les champs à remplir ([adresse], [Name]...) et les rôles pris pour des noms
   (le Prêteur, Salarié...) ;
   Même chose pour les dates de naissance d'AI4Privacy sans contexte de naissance ;
4. retirer la civilité du début des NOM (Mme, M., Monsieur...) ;
5. supprimer les doublons, et garder la plus longue de deux entités qui se chevauchent ;
6. fusionner les morceaux voisins : NOM séparés par des espaces, ADRESSE séparés par des
   espaces ou une virgule. Une adresse faite seulement de ville, région ou département devient O.

Le résultat suit le format commun de la section 12.2 : {"id", "source", "text", "entities"}.
"""

import re
from collections import Counter

from src.models.labels import ALL_CATEGORIES, CATEGORIES

CONVERSION = {
    "ai4privacy": {
        "FIRSTNAME": "NOM", "MIDDLENAME": "NOM", "LASTNAME": "NOM",
        "EMAIL": "EMAIL",
        "PHONENUMBER": "TELEPHONE",
        "STREET": "ADRESSE", "BUILDINGNUMBER": "ADRESSE", "SECONDARYADDRESS": "ADRESSE",
        "ZIPCODE": "ADRESSE", "CITY": "ADRESSE", "STATE": "ADRESSE", "COUNTY": "ADRESSE",
        "DOB": "DATE_NAISSANCE",
        "PASSWORD": "MOT_DE_PASSE",
    },
    "gretel": {
        "name": "NOM", "first_name": "NOM", "last_name": "NOM",
        "email": "EMAIL",
        "phone_number": "TELEPHONE",
        "street_address": "ADRESSE", "address": "ADRESSE",
        "date_of_birth": "DATE_NAISSANCE",
        "password": "MOT_DE_PASSE",
    },
}

LANGUE = {"ai4privacy": "fr", "gretel": "France"}

# Morceaux d'adresse qui, seuls, ne forment pas une adresse (AI4Privacy)
LIEUX_SEULS = {"CITY", "STATE", "COUNTY"}

# Séparateurs autorisés entre deux morceaux à fusionner. Les autres catégories ne fusionnent jamais.
SEPARATEURS = {
    "NOM": re.compile(r"\s*"),
    "ADRESSE": re.compile(r"[\s,]*"),
}

CHAMP_A_REMPLIR = re.compile(r"[\[\]{}<>]|_{2,}|X{3,}|x{3,}")
CHAMP_A_REMPLIR_NOM = re.compile(r"[\[\]{}<>_]|X{3,}|x{3,}")  # un vrai nom ne contient jamais « _ »
# Un mot de passe peut contenir n'importe quel caractère : champ à remplir seulement s'il est entre crochets
CHAMP_A_REMPLIR_MOT_DE_PASSE = re.compile(r"^[\[{<].*[\]}>]$")


def est_champ_a_remplir(valeur: str, categorie: str) -> bool:
    """Vrai si la valeur est un champ à remplir ([adresse], [Name], ID_Utilisateur...)."""
    if categorie == "MOT_DE_PASSE":
        return bool(CHAMP_A_REMPLIR_MOT_DE_PASSE.match(valeur))
    if categorie == "NOM":
        return bool(CHAMP_A_REMPLIR_NOM.search(valeur))
    return bool(CHAMP_A_REMPLIR.search(valeur))

CIVILITE = re.compile(
    r"^(?:M\.|Mme\.?|Mlle\.?|Monsieur|Madame|Mademoiselle|Dr\.?|Me|Mr\.?|Mrs\.?|Ms\.?)\s+"
)

ARTICLE = re.compile(r"^(?:le|la|les|l'|l’|un|une|des|du|votre|notre|mon|ma|son|sa|leur)\b", re.IGNORECASE)

# AI4Privacy annote DOB des dates quelconques (« une séance de formation le [July 25, 2003] »).
# On ne garde que celles dont le voisinage parle de naissance. « connaissance » et « ne » exclus.
CONTEXTE_NAISSANCE = re.compile(
    r"(?<![a-zà-ÿ])(?:naissance|naquit|anniversaire|né(?:\(e\)|[.·]e|e)?(?:\(s\)|s)?|ddn|dob|birth\w*|born)"
    r"(?![a-zà-ÿ])",
    re.IGNORECASE,
)
CARACTERES_AVANT, CARACTERES_APRES = 60, 40


def a_contexte_de_naissance(text: str, start: int, end: int) -> bool:
    """Vrai si le texte parle de naissance juste avant ou juste après text[start:end]."""
    avant = text[max(0, start - CARACTERES_AVANT):start]
    apres = text[end:end + CARACTERES_APRES]
    return bool(CONTEXTE_NAISSANCE.search(avant) or CONTEXTE_NAISSANCE.search(apres))


ROLES = {
    "salarié", "salariée", "employé", "employée", "employeur", "emprunteur", "emprunteuse",
    "prêteur", "prêteuse", "client", "cliente", "bénéficiaire", "vendeur", "vendeuse",
    "acheteur", "acheteuse", "fournisseur", "consultant", "consultante", "assureur", "assuré",
    "assurée", "actionnaire", "prestataire", "prestataire de services", "participant",
    "participante", "titulaire", "partie", "parties", "arbitre", "utilisateur", "utilisatrice",
    "locataire", "bailleur", "souscripteur", "garant", "mandataire", "destinataire", "expéditeur",
}


def est_role(valeur: str) -> bool:
    """Vrai si un NOM est en fait un rôle (« le Prêteur », « Salarié »)."""
    valeur = valeur.strip()
    return bool(ARTICLE.match(valeur)) or valeur.lower() in ROLES


def _entites_utiles(example: dict, conversion: dict, stats: Counter) -> list[dict]:
    """Étapes 1 à 4 : conversion, positions, champs à remplir, rôles, civilités."""
    text = example["text"]
    entites = []
    for e in example["entities"]:
        if e["label"] not in conversion:
            continue
        start, end = e["start"], e["end"]
        if not 0 <= start < end <= len(text):
            stats["position_invalide"] += 1
            continue
        valeur = text[start:end]
        start += len(valeur) - len(valeur.lstrip())
        end -= len(valeur) - len(valeur.rstrip())
        if start >= end:
            stats["position_invalide"] += 1
            continue
        categorie = conversion[e["label"]]
        valeur = text[start:end]
        if est_champ_a_remplir(valeur, categorie):
            stats["champ_a_remplir"] += 1
            continue
        if e["label"] == "DOB" and not a_contexte_de_naissance(text, start, end):
            stats["naissance_sans_contexte"] += 1
            continue
        if categorie == "NOM":
            if est_role(valeur):
                stats["role"] += 1
                continue
            civilite = CIVILITE.match(valeur)
            if civilite:
                start += civilite.end()
                stats["civilite_retiree"] += 1
                if start >= end:
                    continue
        entites.append({"start": start, "end": end, "label": categorie, "origine": e["label"]})
    return entites


def _sans_chevauchement(entites: list[dict], stats: Counter) -> list[dict]:
    """Étape 5 : supprime les doublons, garde la plus longue de deux entités qui se chevauchent."""
    gardees = []
    for e in sorted(entites, key=lambda e: (-(e["end"] - e["start"]), e["start"])):
        if any(e["start"] < g["end"] and g["start"] < e["end"] for g in gardees):
            stats["chevauchement_ou_doublon"] += 1
            continue
        gardees.append(e)
    return sorted(gardees, key=lambda e: e["start"])


def _fusion(text: str, entites: list[dict], stats: Counter) -> list[dict]:
    """Étape 6 : fusion des morceaux voisins, puis retrait des lieux isolés."""
    groupes = []
    for e in entites:
        precedent = groupes[-1] if groupes else None
        separateur = SEPARATEURS.get(e["label"])
        if (
            precedent is not None
            and separateur is not None
            and precedent["label"] == e["label"]
            and separateur.fullmatch(text[precedent["end"]:e["start"]])
        ):
            precedent["end"] = e["end"]
            precedent["origines"].add(e["origine"])
            stats["fusion"] += 1
        else:
            groupes.append({**e, "origines": {e["origine"]}})

    resultat = []
    for g in groupes:
        if g["label"] == "ADRESSE" and g["origines"] <= LIEUX_SEULS:
            stats["lieu_isole"] += 1
            continue
        resultat.append({"start": g["start"], "end": g["end"], "label": g["label"]})
    return resultat


def clean_example(example: dict, stats: Counter | None = None) -> dict:
    """Nettoie un exemple chargé par loader.py et le met au format commun."""
    stats = stats if stats is not None else Counter()
    conversion = CONVERSION[example["source"]]
    entites = _entites_utiles(example, conversion, stats)
    entites = _sans_chevauchement(entites, stats)
    entites = _fusion(example["text"], entites, stats)
    return {"id": example["id"], "source": example["source"], "text": example["text"], "entities": entites}


def clean_dataset(examples: list[dict]) -> tuple[list[dict], Counter]:
    """Nettoie tout un dataset : filtre le français, supprime les textes en double, nettoie chaque exemple.

    Retourne les exemples propres et un compteur de ce qui a été retiré ou modifié.
    """
    stats = Counter()
    propres, textes_vus = [], set()
    for example in examples:
        if example["language"] != LANGUE[example["source"]]:
            stats["autre_langue"] += 1
            continue
        if example["text"] in textes_vus:
            stats["texte_en_double"] += 1
            continue
        textes_vus.add(example["text"])
        propres.append(clean_example(example, stats))
    return propres, stats


def check_example(example: dict, categories: list[str] = CATEGORIES) -> None:
    """Vérifie le format de la section 12.2 du PRD. Lève une AssertionError sinon."""
    assert set(example) == {"id", "source", "text", "entities"}, example.get("id")
    assert example["id"].startswith(example["source"] + "_"), example["id"]
    assert example["source"] in {"ai4privacy", "gretel", "manuel"}, example["id"]
    fin_precedente = 0
    for e in example["entities"]:
        assert set(e) == {"start", "end", "label"}, example["id"]
        assert e["label"] in categories, (example["id"], e["label"])
        assert fin_precedente <= e["start"] < e["end"] <= len(example["text"]), example["id"]
        valeur = example["text"][e["start"]:e["end"]]
        assert valeur == valeur.strip(), (example["id"], valeur)
        fin_precedente = e["end"]


def check_manual_example(example: dict) -> None:
    """Même vérification pour le test manuel, qui contient aussi les catégories à règles."""
    check_example(example, categories=ALL_CATEGORIES)
