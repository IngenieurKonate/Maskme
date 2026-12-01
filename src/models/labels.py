"""Jeu d'étiquettes commun au modèle baseline et au modèle principal.

Schéma BIO : B- marque le début d'une entité, I- sa suite, O l'absence d'entité.
"""

CATEGORIES = ["NOM", "EMAIL", "TELEPHONE", "ADRESSE", "DATE_NAISSANCE"]

LABELS = ["O"] + [f"{prefix}-{category}" for category in CATEGORIES for prefix in ("B", "I")]

LABEL2ID = {label: index for index, label in enumerate(LABELS)}
ID2LABEL = {index: label for label, index in LABEL2ID.items()}
