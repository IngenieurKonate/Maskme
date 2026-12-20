"""Lecture des fichiers chargés dans l'application (.txt et .pdf) et extraction du texte (tâche K2)."""

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError


class FileReadError(ValueError):
    """Fichier qu'on ne sait pas lire. Le message s'affiche tel quel dans l'application."""


class UnsupportedFileError(FileReadError):
    pass


class NoTextError(FileReadError):
    """PDF sans texte sélectionnable, en général un scan."""


def read_file(filename: str, content: bytes) -> str:
    """Texte d'un fichier .txt (UTF-8, sinon latin-1) ou .pdf (pypdf)."""
    extension = Path(filename).suffix.lower()
    if extension == ".txt":
        return _read_txt(content)
    if extension == ".pdf":
        return _read_pdf(content)
    raise UnsupportedFileError("Seuls les fichiers .txt et .pdf sont pris en charge.")


def _read_txt(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")  # -sig retire le BOM que Windows ajoute parfois
    except UnicodeDecodeError:
        # latin-1 décode n'importe quels octets : c'est le format des vieux fichiers Windows
        return content.decode("latin-1")


def _read_pdf(content: bytes) -> str:
    try:
        pages = [page.extract_text() or "" for page in PdfReader(BytesIO(content)).pages]
    except (PdfReadError, ValueError, KeyError) as erreur:
        raise FileReadError("Ce PDF est illisible ou endommagé.") from erreur
    text = "\n\n".join(page.strip() for page in pages if page.strip())
    if not text:
        raise NoTextError("Ce PDF ne contient pas de texte lisible.")
    return text
