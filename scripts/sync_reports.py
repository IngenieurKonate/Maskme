"""Copie les rapports du Drive vers le dossier reports/ du dépôt local.

Le Drive est la référence : notebooks et scripts écrivent leurs rapports via
get_reports_dir(). Ce script recopie ces fichiers dans reports/ pour qu'ils
puissent être committés sur GitHub.

À lancer en local (pas sur Colab), depuis la racine du projet :
    python scripts/sync_reports.py
"""

import shutil
import sys
from pathlib import Path

RACINE_DEPOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE_DEPOT))

from src.config import get_reports_dir  # noqa: E402

SOUS_DOSSIERS = ["baseline_model", "comparaison", "figures", "main_model"]
EXTENSIONS = {".json", ".png", ".csv"}


def sync_reports() -> int:
    """Copie les fichiers du Drive vers reports/. Retourne le nombre de fichiers copiés."""
    source = get_reports_dir()
    destination = RACINE_DEPOT / "reports"

    if not source.is_dir():
        raise FileNotFoundError(f"Dossier introuvable sur le Drive : {source}")

    nb_copies = 0
    for nom in SOUS_DOSSIERS:
        dossier_source = source / nom
        dossier_destination = destination / nom
        dossier_destination.mkdir(parents=True, exist_ok=True)

        if not dossier_source.is_dir():
            print(f"[absent]  {nom}/ n'existe pas sur le Drive")
            continue

        for fichier in sorted(dossier_source.iterdir()):
            if fichier.is_file() and fichier.suffix.lower() in EXTENSIONS:
                shutil.copy2(fichier, dossier_destination / fichier.name)
                print(f"[copié]   {nom}/{fichier.name}")
                nb_copies += 1

    return nb_copies


if __name__ == "__main__":
    total = sync_reports()
    print(f"\n{total} fichier(s) copié(s) vers {RACINE_DEPOT / 'reports'}")
