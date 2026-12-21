"""Tests de la lecture des fichiers .txt et .pdf (K2)."""

from io import BytesIO

import pytest
from pypdf import PdfWriter

from src.services.file_reader_service import (
    FileReadError,
    NoTextError,
    UnsupportedFileError,
    read_file,
)


def pdf_avec_texte(texte: str) -> bytes:
    """Petit PDF d'une page, écrit à la main (texte ASCII, police Helvetica)."""
    flux = f"BT /F1 12 Tf 20 100 Td ({texte}) Tj ET".encode()
    objets = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 200] /Contents 4 0 R "
         b"/Resources << /Font << /F1 5 0 R >> >> >>"),
        b"<< /Length %d >>\nstream\n" % len(flux) + flux + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    sortie, positions = b"%PDF-1.4\n", []
    for numero, objet in enumerate(objets, start=1):
        positions.append(len(sortie))
        sortie += b"%d 0 obj\n" % numero + objet + b"\nendobj\n"
    table = len(sortie)
    sortie += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1)
    sortie += b"".join(b"%010d 00000 n \n" % p for p in positions)
    sortie += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objets) + 1, table)
    return sortie


def test_txt_utf8():
    assert read_file("note.txt", "Née à Bouaké".encode()) == "Née à Bouaké"


def test_txt_avec_bom_windows():
    assert read_file("note.TXT", "\ufeffBonjour".encode()) == "Bonjour"


def test_txt_latin1():
    assert read_file("vieux.txt", "Née à Bouaké".encode("latin-1")) == "Née à Bouaké"


def test_pdf_avec_texte():
    assert "Je suis Awa Traore" in read_file("courrier.pdf", pdf_avec_texte("Je suis Awa Traore"))


def test_pdf_sans_texte():
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    tampon = BytesIO()
    writer.write(tampon)
    with pytest.raises(NoTextError):
        read_file("scan.pdf", tampon.getvalue())


def test_pdf_endommage():
    with pytest.raises(FileReadError):
        read_file("casse.pdf", b"ceci n'est pas un pdf")


def test_extension_non_prise_en_charge():
    with pytest.raises(UnsupportedFileError):
        read_file("contrat.docx", b"...")
