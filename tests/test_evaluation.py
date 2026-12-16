"""Tests du code d'évaluation commun (scripts/evaluation/)."""

import json

import pytest
import torch

from scripts.evaluation.cpu_performance import measure_cpu_performance
from scripts.evaluation.metrics import evaluate_detector, save_json
from src.models.detector import Detector, Entity
from src.models.labels import CATEGORIES


class FauxDetecteur(Detector):
    """Renvoie des entités fixées à l'avance pour chaque texte."""

    def __init__(self, reponses):
        self.reponses = reponses
        self.appels = 0

    def detect(self, text):
        self.appels += 1
        return [Entity(s, e, label, text[s:e], 1.0) for s, e, label in self.reponses.get(text, [])]


def exemple(texte, *entites, source="gretel"):
    return {"id": f"{source}_0", "source": source, "text": texte,
            "entities": [{"start": s, "end": e, "label": label} for s, e, label in entites]}


def test_scores_globaux_par_categorie_et_par_source():
    exemples = [
        exemple("Awa et Moussa", (0, 3, "NOM"), (7, 13, "NOM")),
        exemple("a@b.fr", (0, 6, "EMAIL"), source="ai4privacy"),
    ]
    # Une entité juste, une mauvaise frontière (0, 5), une entité oubliée (Moussa)
    detecteur = FauxDetecteur({"Awa et Moussa": [(0, 3, "NOM")], "a@b.fr": [(0, 5, "EMAIL")]})
    r = evaluate_detector(detecteur, exemples)
    assert r["global"] == {
        "precision": 0.5, "recall": 0.3333, "f1": 0.4, "masking_recall": 0.5333, "support": 3}
    assert r["per_category"]["NOM"] == {
        "precision": 1.0, "recall": 0.5, "f1": 0.6667, "masking_recall": 0.3333, "support": 2}
    assert r["per_category"]["EMAIL"]["f1"] == 0.0
    assert set(r["per_source"]) == {"ai4privacy", "gretel"}
    assert r["per_source"]["gretel"]["support"] == 2


def test_mauvais_label_compte_comme_erreur():
    r = evaluate_detector(FauxDetecteur({"Awa": [(0, 3, "ADRESSE")]}), [exemple("Awa", (0, 3, "NOM"))])
    assert r["global"]["f1"] == 0.0
    assert r["per_category"]["ADRESSE"]["support"] == 0


def test_categories_limite_l_evaluation():
    exemples = [exemple("Awa 1234", (0, 3, "NOM"), (4, 8, "PIN"), source="manuel")]
    detecteur = FauxDetecteur({"Awa 1234": [(0, 3, "NOM")]})
    assert evaluate_detector(detecteur, exemples)["global"]["recall"] == 0.5
    r = evaluate_detector(detecteur, exemples, categories=CATEGORIES)
    assert r["global"]["recall"] == 1.0 and "PIN" not in r["per_category"]
    with pytest.raises(ValueError, match="inconnues"):
        evaluate_detector(detecteur, exemples, categories=["PRENOM"])


def test_aucune_entite_ne_provoque_pas_d_erreur():
    r = evaluate_detector(FauxDetecteur({}), [exemple("rien")])
    assert r["global"] == {
        "precision": 0.0, "recall": 0.0, "f1": 0.0, "masking_recall": 0.0, "support": 0}


def test_rappel_de_masquage():
    """Trois erreurs en correspondance exacte, mais une seule vraie fuite : « Moussa »."""
    texte = "Koné Moussa (15552) 03/07/2000"
    annote = exemple(texte, (0, 11, "NOM"), (13, 18, "ADRESSE"), (20, 30, "DATE_NAISSANCE"))
    detecteur = FauxDetecteur({texte: [(0, 4, "NOM"), (12, 19, "ADRESSE"), (20, 30, "TELEPHONE")]})
    r = evaluate_detector(detecteur, [annote])
    assert r["global"]["recall"] == 0.0
    assert r["global"]["masking_recall"] == 0.76  # 19 caractères sur 25, espaces exclus
    par_categorie = {c: s["masking_recall"] for c, s in r["per_category"].items()}
    assert par_categorie == {"NOM": 0.4, "ADRESSE": 1.0, "DATE_NAISSANCE": 1.0, "TELEPHONE": 0.0}


def test_save_json(tmp_path):
    save_json({"modèle": "é"}, tmp_path / "a" / "b.json")
    assert json.loads((tmp_path / "a" / "b.json").read_text(encoding="utf-8")) == {"modèle": "é"}


def test_performance_cpu():
    threads = torch.get_num_threads()
    detecteur = FauxDetecteur({})
    r = measure_cpu_performance(detecteur, ["a", "b", "c"], warmup=2, num_threads=1)
    assert detecteur.appels == 5  # 2 d'échauffement + 3 mesurés
    assert r["num_texts"] == 3 and r["num_threads"] == 1
    assert 0 <= r["latency_mean_ms"] and r["memory_max_mb"] > 0
    assert r["model_size_mb"] is None  # pas de modèle
    assert torch.get_num_threads() == threads  # réglage d'origine rétabli
    with pytest.raises(ValueError):
        measure_cpu_performance(detecteur, [])
