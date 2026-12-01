"""Configuration commune : chemins vers le Drive partagé.

Le chemin racine est lu dans la variable d'environnement RACINE_DRIVE :
- en local, elle est définie dans le fichier .env ;
- sur Colab, elle est définie par la cellule de configuration du notebook.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def get_drive_root() -> Path:
    """Retourne le chemin du dossier Maskme sur le Drive partagé."""
    root = os.getenv("RACINE_DRIVE")
    if not root:
        raise RuntimeError("La variable RACINE_DRIVE n'est pas définie (voir .env.example).")
    return Path(root)


def get_data_dir() -> Path:
    """Dossier des données (raw, clean, splits)."""
    return get_drive_root() / "data"


def get_models_dir() -> Path:
    """Dossier des modèles entraînés (baseline, main_model)."""
    return get_drive_root() / "models"


def get_reports_dir() -> Path:
    """Dossier des rapports (baseline_model, comparaison, figures, main_model)."""
    return get_drive_root() / "reports"
