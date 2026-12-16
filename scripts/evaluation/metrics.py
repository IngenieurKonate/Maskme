"""Métriques de détection communes aux deux modèles (tâche B7).

Calcul de la précision, du rappel et du F1 au niveau des entités : globalement, par catégorie
et par source. Les entités prédites par Detector.detect() sont comparées aux annotations :
une entité est correcte si start, end et label correspondent exactement
(voir docs/PRD.md, section 12.5).

Le rappel de masquage complète ces scores : c'est la part des caractères personnels réellement
masqués, même si la limite ou la catégorie trouvée est fausse.
"""

import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from tqdm.auto import tqdm

from src.models.detector import Detector
from src.models.labels import ALL_CATEGORIES


def compute_scores(corrects: int, predits: int, attendus: int,
                   caracteres_masques: int, caracteres_attendus: int) -> dict:
    """Scores à partir des nombres d'entités et de caractères. Valent 0 si le calcul est impossible."""
    precision = corrects / predits if predits else 0.0
    rappel = corrects / attendus if attendus else 0.0
    f1 = 2 * precision * rappel / (precision + rappel) if precision + rappel else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(rappel, 4),
        "f1": round(f1, 4),
        "masking_recall": round(
            caracteres_masques / caracteres_attendus if caracteres_attendus else 0.0, 4),
        "support": attendus,
    }


def evaluate_detector(detector: Detector, examples: list[dict],
                      categories: Iterable[str] | None = None, progress: bool = False) -> dict:
    """Précision, rappel et F1 par entité, globaux, par catégorie et par source.

    categories limite l'évaluation à ces catégories, dans les annotations comme dans les
    prédictions. À utiliser sur le test manuel, qui contient les 13 catégories : CATEGORIES pour
    un modèle seul, RULE_CATEGORIES pour les règles seules. Par défaut, toutes sont évaluées.

    « support » est le nombre d'entités annotées. « masking_recall » est la part des caractères
    personnels (espaces exclus) couverts par une détection, quelle que soit sa catégorie.
    """
    retenues = list(ALL_CATEGORIES if categories is None else categories)
    inconnues = set(retenues) - set(ALL_CATEGORIES)
    if inconnues:
        raise ValueError(f"Catégories inconnues : {sorted(inconnues)}")

    # Compteurs indexés par (source, catégorie)
    corrects, predits, attendus = Counter(), Counter(), Counter()
    caracteres_masques, caracteres_attendus = Counter(), Counter()
    for example in tqdm(examples, desc="Évaluation", disable=not progress):
        source = example["source"]
        annotees = {
            (e["start"], e["end"], e["label"]) for e in example["entities"] if e["label"] in retenues
        }
        detections = detector.detect(example["text"])
        detectees = {(e.start, e.end, e.label) for e in detections if e.label in retenues}
        for compteur, entites in [
            (attendus, annotees), (predits, detectees), (corrects, annotees & detectees),
        ]:
            compteur.update((source, label) for _, _, label in entites)

        masques = {position for e in detections for position in range(e.start, e.end)}
        for start, end, label in annotees:
            positions = [p for p in range(start, end) if not example["text"][p].isspace()]
            caracteres_attendus[source, label] += len(positions)
            caracteres_masques[source, label] += sum(p in masques for p in positions)

    def scores(source: str | None = None, categorie: str | None = None) -> dict:
        def total(compteur: Counter) -> int:
            return sum(
                n for (s, c), n in compteur.items()
                if source in (None, s) and categorie in (None, c)
            )

        return compute_scores(total(corrects), total(predits), total(attendus),
                              total(caracteres_masques), total(caracteres_attendus))

    presentes = {c for _, c in attendus} | {c for _, c in predits}
    return {
        "global": scores(),
        "per_category": {c: scores(categorie=c) for c in retenues if c in presentes},
        "per_source": {s: scores(source=s) for s in sorted({e["source"] for e in examples})},
    }


def save_json(resultat: dict, path: str | Path) -> None:
    """Écrit un résultat en JSON lisible (UTF-8)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
