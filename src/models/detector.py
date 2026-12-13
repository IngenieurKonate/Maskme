"""Contrat commun de détection des données personnelles.

Le détecteur CamemBERT (baseline ou modèle principal), le détecteur à règles et le
détecteur combiné implémentent tous la classe Detector. L'application et l'évaluation
n'utilisent que cette interface, ce qui permet de passer d'un détecteur à l'autre sans
modifier le reste du code.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Entity:
    """Entité détectée, repérée par ses positions dans le texte original."""

    start: int  # position du premier caractère
    end: int  # position qui suit le dernier caractère (text[start:end])
    label: str  # une catégorie de src.models.labels.ALL_CATEGORIES
    text: str  # segment du texte original
    score: float  # confiance entre 0 et 1 (1.0 pour une règle)


class Detector(ABC):
    """Interface implémentée par chaque détecteur (modèle, règles, combiné)."""

    @abstractmethod
    def detect(self, text: str) -> list[Entity]:
        """Retourne les entités détectées, triées par position et sans chevauchement."""
