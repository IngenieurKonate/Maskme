"""Téléchargement et lecture des datasets bruts (tâche B1).

Les fichiers bruts sont rangés sur le Drive dans data/raw/, un sous-dossier par dataset.
Seules les parties françaises et la documentation sont téléchargées.

Chaque exemple chargé a la forme :
    {"id": ..., "source": ..., "language": ..., "text": ..., "entities": [{"start", "end", "label"}]}
avec les étiquettes d'origine du dataset (la conversion se fait dans cleaning.py).
"""

import json
import shutil
import time
from pathlib import Path

import pandas as pd

AI4P_REPO = "ai4privacy/pii-masking-200k"
AI4P_DIR = "ai4privacy_pii_masking_200k"
AI4P_FILES = [
    "README.md", "LICENSE", "license.md", "french_pii_62k.jsonl",
    "pii_class_counts.json", "summary.json", "pii_class_count_histogram.png",
]
AI4P_DATA = "french_pii_62k.jsonl"

GRETEL_REPO = "gretelai/synthetic_pii_finance_multilingual"
GRETEL_DIR = "gretel_synthetic_pii_finance"
GRETEL_FILES = [
    "README.md",
    "data/France_train-00000-of-00001.parquet",
    "data/France_test-00000-of-00001.parquet",
]
GRETEL_DATA = ["France_train-00000-of-00001.parquet", "France_test-00000-of-00001.parquet"]


def _retry(action, tries: int = 3, wait: float = 2.0):
    """Relance une lecture qui échoue : le Drive renvoie parfois une erreur passagère."""
    for attempt in range(1, tries + 1):
        try:
            return action()
        except OSError:
            if attempt == tries:
                raise
            time.sleep(wait)


def download_raw(raw_dir: Path) -> list[Path]:
    """Télécharge les fichiers absents de raw_dir depuis Hugging Face. Retourne les fichiers ajoutés."""
    from huggingface_hub import hf_hub_download

    added = []
    for repo, folder, files in [(AI4P_REPO, AI4P_DIR, AI4P_FILES), (GRETEL_REPO, GRETEL_DIR, GRETEL_FILES)]:
        target_dir = Path(raw_dir) / folder
        target_dir.mkdir(parents=True, exist_ok=True)
        for filename in files:
            target = target_dir / Path(filename).name
            if target.exists():
                continue
            cached = hf_hub_download(repo_id=repo, filename=filename, repo_type="dataset")
            shutil.copy(cached, target)
            added.append(target)
    return added


def load_ai4privacy(raw_dir: Path) -> list[dict]:
    """Charge la partie française d'AI4Privacy."""
    path = Path(raw_dir) / AI4P_DIR / AI4P_DATA
    lines = _retry(lambda: path.read_text(encoding="utf-8").splitlines())
    examples = []
    for index, line in enumerate(lines):
        row = json.loads(line)
        examples.append({
            "id": f"ai4privacy_{index:06d}",
            "source": "ai4privacy",
            "language": row["language"],
            "text": row["source_text"],
            "entities": [
                {"start": e["start"], "end": e["end"], "label": e["label"]} for e in row["privacy_mask"]
            ],
        })
    return examples


def load_gretel(raw_dir: Path) -> list[dict]:
    """Charge la partie française de Gretel (fichiers train et test réunis)."""
    folder = Path(raw_dir) / GRETEL_DIR
    frames = [_retry(lambda name=name: pd.read_parquet(folder / name)) for name in GRETEL_DATA]
    data = pd.concat(frames, ignore_index=True)
    examples = []
    for index, row in enumerate(data.itertuples(index=False)):
        examples.append({
            "id": f"gretel_{index:06d}",
            "source": "gretel",
            "language": row.language,
            "text": row.generated_text,
            "entities": [
                {"start": e["start"], "end": e["end"], "label": e["label"]} for e in json.loads(row.pii_spans)
            ],
        })
    return examples


def read_jsonl(path: Path) -> list[dict]:
    """Lit un fichier JSONL (un exemple par ligne)."""
    text = _retry(lambda: Path(path).read_text(encoding="utf-8"))
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def write_jsonl(examples: list[dict], path: Path) -> None:
    """Écrit un exemple par ligne, en UTF-8, sans échapper les accents."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for example in examples:
            f.write(json.dumps(example, ensure_ascii=False) + "\n")
