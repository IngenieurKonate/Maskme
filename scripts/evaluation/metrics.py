"""Métriques de détection communes aux deux modèles.

Calcul de la précision, du rappel et du F1 au niveau des entités, globalement
et par catégorie. Les entités prédites par Detector.detect() sont comparées aux
annotations : une entité est correcte si start, end et label correspondent
exactement (voir docs/PRD.md, section 12.5).
"""
