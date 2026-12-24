"""Fragmentation des entités : combien de détections recouvrent chaque entité annotée ?

Complète la matrice de confusion, qui associe chaque entité à une seule détection et ne
montre donc pas le découpage en morceaux. Lancé depuis la racine du dépôt Maskme :
    python "../Rapport/analyses/fragmentation.py"
Écrit fragmentation.json à côté de ce script. Sur CPU, avec les modèles du Drive.
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from scripts.data.loader import read_jsonl  # noqa: E402
from src.config import get_data_dir, get_models_dir  # noqa: E402
from src.models.camembert_detector import CamembertDetector  # noqa: E402
from src.models.labels import CATEGORIES  # noqa: E402


def classer(detector, exemples):
    """Pour chaque entité annotée : exacte, une seule détection (limite fausse),
    plusieurs détections (morcelée) ou aucune (oubliée)."""
    compte = Counter()
    for ex in exemples:
        detections = [d for d in detector.detect(ex["text"]) if d.label in CATEGORIES]
        for e in ex["entities"]:
            if e["label"] not in CATEGORIES:
                continue
            touchent = [d for d in detections if d.start < e["end"] and e["start"] < d.end]
            exacte = any((d.start, d.end, d.label) == (e["start"], e["end"], e["label"])
                         for d in touchent)
            if exacte:
                compte["exacte"] += 1
            elif len(touchent) >= 2:
                compte["morcelee"] += 1
            elif len(touchent) == 1:
                compte["une_detection_limite_ou_categorie_fausse"] += 1
            else:
                compte["oubliee"] += 1
    total = sum(compte.values())
    return {"total": total, **{k: {"nombre": n, "part": round(n / total, 4)}
                               for k, n in sorted(compte.items())}}


if __name__ == "__main__":
    resultat = {}
    for split in ("test", "test_manuel"):
        exemples = read_jsonl(get_data_dir() / "splits" / f"{split}.jsonl")
        for nom, dossier in (("baseline", "baseline"), ("main_model", "main_model")):
            detecteur = CamembertDetector(get_models_dir() / dossier / "final")
            resultat[f"{nom}/{split}"] = classer(detecteur, exemples)
            print(nom, split, resultat[f"{nom}/{split}"], flush=True)
    sortie = Path(__file__).with_name("fragmentation.json")
    sortie.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("écrit :", sortie)
