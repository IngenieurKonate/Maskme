"""Contrat commun de détection des données personnelles.

Le modèle baseline et le modèle principal implémentent tous les deux la classe
Detector. L'application et l'évaluation n'utilisent que cette interface, ce qui
permet de passer d'un modèle à l'autre sans modifier le reste du code.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Entity:
    """Entité détectée, repérée par ses positions dans le texte original."""

    start: int  # position du premier caractère
    end: int  # position qui suit le dernier caractère (text[start:end])
    label: str  # une catégorie de src.models.labels.CATEGORIES
    text: str  # segment du texte original
    score: float  # confiance du modèle, entre 0 et 1


class Detector(ABC):
    """Interface implémentée par chaque modèle de détection."""

    @abstractmethod
    def detect(self, text: str) -> list[Entity]:
        """Retourne les entités détectées, triées par position et sans chevauchement."""
