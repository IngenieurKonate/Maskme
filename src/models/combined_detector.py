"""Détecteur combiné : le modèle et les règles, la règle l'emporte (tâche K7, PRD 12.4).

Les deux détecteurs lisent le même texte original, en parallèle et non l'un après l'autre :
toutes les positions se rapportent donc au même texte. Quand une entité du modèle chevauche
une entité d'une règle, on garde celle de la règle : elle vise un format vérifié (Luhn,
modulo 97...) et se trompe rarement.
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
