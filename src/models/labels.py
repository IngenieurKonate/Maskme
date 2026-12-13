"""Jeu d'étiquettes commun au modèle baseline et au modèle principal.

Schéma BIO : B- marque le début d'une entité, I- sa suite, O l'absence d'entité.

Deux familles de catégories :
- CATEGORIES : détectées par le modèle CamemBERT (besoin du contexte). Elles seules
  servent à construire les étiquettes BIO.
- RULE_CATEGORIES : détectées par des règles (formats définis), jamais par le modèle.
"""

CATEGORIES = ["NOM", "EMAIL", "TELEPHONE", "ADRESSE", "DATE_NAISSANCE", "MOT_DE_PASSE"]

RULE_CATEGORIES = ["IBAN", "CARTE_BANCAIRE", "IP", "CLE_API", "CRYPTO", "PIN", "PASSEPORT"]

ALL_CATEGORIES = CATEGORIES + RULE_CATEGORIES

LABELS = ["O"] + [f"{prefix}-{category}" for category in CATEGORIES for prefix in ("B", "I")]

LABEL2ID = {label: index for index, label in enumerate(LABELS)}
ID2LABEL = {index: label for label, index in LABEL2ID.items()}
