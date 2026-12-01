"""Alignement des entités sur les tokens pour l'entraînement.

Convertit les entités (positions en caractères) en étiquettes BIO par token,
avec découpage en passages qui se chevauchent. Utilisé par la baseline
et par le modèle principal (voir docs/PRD.md, section 12.2).
"""
