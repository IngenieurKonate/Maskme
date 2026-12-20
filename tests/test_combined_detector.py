"""Tests du détecteur combiné (K7) : modèle et règles, la règle l'emporte."""

from src.models.combined_detector import CombinedDetector
from src.models.detector import Detector, Entity


class Fixe(Detector):
    """Détecteur qui renvoie toujours les mêmes entités."""

    def __init__(self, *entites):
        self.entites = list(entites)

    def detect(self, text):
        return self.entites


TEXTE = "Awa, mot de passe Riz@2024x, mail awa@mail.fr"


def entite(valeur, label, score=0.9):
    start = TEXTE.index(valeur)
    return Entity(start, start + len(valeur), label, valeur, score)


def test_reunit_le_modele_et_les_regles_dans_l_ordre():
    combine = CombinedDetector(model=Fixe(entite("Awa", "NOM")),
                               rules=Fixe(entite("awa@mail.fr", "EMAIL", 1.0)))
    assert [e.text for e in combine.detect(TEXTE)] == ["Awa", "awa@mail.fr"]


def test_la_regle_l_emporte_en_cas_de_chevauchement():
    # Le modèle prend le mot de passe pour un e-mail et le coupe mal : la règle corrige.
    combine = CombinedDetector(model=Fixe(entite("Riz@2024", "EMAIL")),
                               rules=Fixe(entite("Riz@2024x", "MOT_DE_PASSE", 1.0)))
    assert [(e.label, e.text) for e in combine.detect(TEXTE)] == [("MOT_DE_PASSE", "Riz@2024x")]


def test_aucune_entite():
    assert CombinedDetector(model=Fixe(), rules=Fixe()).detect(TEXTE) == []
