"""Évalue un modèle entraîné et écrit ses rapports sur le Drive (tâches B10 et K6).

À lancer en local, depuis la racine du projet :
    python -m scripts.evaluation.run main_model
    python -m scripts.evaluation.run baseline
    python -m scripts.evaluation.run main_model --only cpu

Le modèle est lu dans models/<modèle>/final/. Fichiers écrits dans reports/main_model/ ou
reports/baseline_model/ : metrics_test.json, metrics_test_manuel.json, cpu_performance.json.
Une matrice de confusion par split est enregistrée dans reports/figures/.
Les réglages sont dans configs/evaluation.yaml.
"""

import argparse
import platform
import random
from pathlib import Path

import yaml

from scripts.data.loader import read_jsonl
from scripts.evaluation.cpu_performance import measure_cpu_performance
from scripts.evaluation.metrics import evaluate_detector, save_json
from src.config import get_data_dir, get_models_dir, get_reports_dir
from src.models.camembert_detector import CamembertDetector
from src.models.detector import Detector, Entity
from src.models.labels import CATEGORIES

CONFIG = Path(__file__).resolve().parents[2] / "configs" / "evaluation.yaml"
DOSSIER_RAPPORT = {"main_model": "main_model", "baseline": "baseline_model"}


class CachedDetector(Detector):
    """Garde les entités de chaque texte, pour ne pas lancer le modèle deux fois."""

    def __init__(self, detector: Detector):
        self.detector = detector
        self.cache: dict[str, list[Entity]] = {}

    def detect(self, text: str) -> list[Entity]:
        if text not in self.cache:
            self.cache[text] = self.detector.detect(text)
        return self.cache[text]


def main() -> None:
    parser = argparse.ArgumentParser(description="Évalue un modèle entraîné.")
    parser.add_argument("model", choices=sorted(DOSSIER_RAPPORT))
    parser.add_argument("--only", choices=["metrics", "cpu"], help="ne faire qu'une des deux parties")
    args = parser.parse_args()

    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    splits_dir = get_data_dir() / "splits"
    rapports = get_reports_dir() / DOSSIER_RAPPORT[args.model]
    detector = CamembertDetector(get_models_dir() / args.model / "final")

    # Les performances passent en premier : le pic de mémoire ne doit pas inclure l'évaluation
    if args.only != "metrics":
        reglages = config["cpu"]
        textes = [e["text"] for e in read_jsonl(splits_dir / f"{reglages['split']}.jsonl")]
        random.Random(reglages["seed"]).shuffle(textes)
        mesures = measure_cpu_performance(
            detector, textes[:reglages["num_texts"]],
            warmup=reglages["warmup"], num_threads=reglages["num_threads"],
        )
        save_json({"model": args.model, "machine": platform.processor(), **mesures},
                  rapports / "cpu_performance.json")
        print("Performances CPU :", mesures)

    if args.only != "cpu":
        # Importé ici pour ne pas compter matplotlib dans la mémoire mesurée plus haut
        from scripts.evaluation.figures import confusion_counts, plot_confusion, save_figure

        for split in config["splits"]:
            exemples = read_jsonl(splits_dir / f"{split}.jsonl")
            avec_cache = CachedDetector(detector)
            resultat = evaluate_detector(avec_cache, exemples, categories=CATEGORIES, progress=True)
            save_json({"model": args.model, "split": split, **resultat},
                      rapports / f"metrics_{split}.json")
            save_figure(plot_confusion(confusion_counts(avec_cache, exemples)),
                        get_reports_dir() / "figures" / f"{rapports.name}_confusion_{split}.png")
            print(f"{split} :", resultat["global"])

    print("Rapports écrits dans", rapports)


if __name__ == "__main__":
    main()
