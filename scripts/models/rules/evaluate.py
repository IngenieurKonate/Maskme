"""Évalue les règles et le détecteur combiné sur le test manuel (tâche K7).

À lancer en local, depuis la racine du projet :
    python -m scripts.models.rules.evaluate

Même barème que les deux modèles (scripts/evaluation/metrics.py). Fichiers écrits sur le
Drive dans reports/comparaison/ :
- metrics_rules_test_manuel.json : les règles seules, sur les 9 catégories qu'elles couvrent ;
- metrics_combined_test_manuel.json : modèle principal + règles, sur les 13 catégories,
  c'est-à-dire ce que fait vraiment l'application.
"""

from scripts.data.loader import read_jsonl
from scripts.evaluation.metrics import evaluate_detector, save_json
from src.config import get_data_dir, get_models_dir, get_reports_dir
from src.models.combined_detector import CombinedDetector
from src.models.labels import ALL_CATEGORIES, RULE_CATEGORIES
from src.models.rules_detector import RulesDetector

# Les règles trouvent aussi ces deux-là, en renfort du modèle (note du 17/12)
CATEGORIES_REGLES = [*RULE_CATEGORIES, "MOT_DE_PASSE", "EMAIL"]


def main() -> None:
    exemples = read_jsonl(get_data_dir() / "splits" / "test_manuel.jsonl")
    dossier = get_reports_dir() / "comparaison"
    regles = RulesDetector()

    resultat = evaluate_detector(regles, exemples, categories=CATEGORIES_REGLES)
    save_json({"model": "rules", "split": "test_manuel", **resultat},
              dossier / "metrics_rules_test_manuel.json")
    print("Règles seules :", resultat["global"])

    # importé ici : charger CamemBERT n'est utile que pour cette partie
    from src.models.camembert_detector import CamembertDetector

    combine = CombinedDetector(CamembertDetector(get_models_dir() / "main_model" / "final"), regles)
    resultat = evaluate_detector(combine, exemples, categories=ALL_CATEGORIES, progress=True)
    save_json({"model": "combined", "split": "test_manuel", **resultat},
              dossier / "metrics_combined_test_manuel.json")
    print("Modèle + règles :", resultat["global"])


if __name__ == "__main__":
    main()
