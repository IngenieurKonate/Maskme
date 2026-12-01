"""Détecteur CamemBERT commun au modèle baseline et au modèle principal.

Implémente l'interface Detector (src/models/detector.py) : charge un modèle sauvegardé
(models/baseline/final/ ou models/main_model/final/) et s'exécute sur CPU.
Prend en charge le découpage en passages de 512 tokens avec un chevauchement de 128,
le regroupement des tokens B-/I- en entités, l'extension aux limites des mots
et la fusion des doublons entre passages (voir docs/PRD.md, section 12.4).
"""
