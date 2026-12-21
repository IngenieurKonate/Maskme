"""Détecteur combiné (K7) : modèle et règles sur le même texte, la règle l'emporte.

En cas de chevauchement on garde la règle : elle vérifie un format (Luhn, modulo 97...)
et se trompe rarement.
"""

from src.models.detector import Detector, Entity


class CombinedDetector(Detector):
    """Détecteur utilisé par l'application."""

    def __init__(self, model: Detector, rules: Detector):
        self.model = model
        self.rules = rules

    def detect(self, text: str) -> list[Entity]:
        regles = self.rules.detect(text)
        modele = [e for e in self.model.detect(text)
                  if not any(e.start < r.end and r.start < e.end for r in regles)]
        return sorted(regles + modele, key=lambda e: e.start)
