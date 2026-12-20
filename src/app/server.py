"""Serveur local : sert la page (static/) et répond à ses appels /api/...

N'écoute que 127.0.0.1. La détection et la table de correspondance restent ici.
"""

import threading
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src.app.sessions import Conversation, Document
from src.models.detector import Detector
from src.services.chat_service import ChatError, NotConfiguredError, send_message
from src.services.file_reader_service import FileReadError, NoTextError, read_file

STATIC = Path(__file__).parent / "static"
MAX_FILE_MB = 20


def build_detector() -> Detector:
    """Le détecteur de l'application : modèle principal et règles (PRD 12.4)."""
    # imports ici : torch met plusieurs secondes à charger, les tests s'en passent
    from src.config import get_models_dir
    from src.models.camembert_detector import CamembertDetector
    from src.models.combined_detector import CombinedDetector
    from src.models.rules_detector import RulesDetector

    return CombinedDetector(
        model=CamembertDetector(get_models_dir() / "main_model" / "final"),
        rules=RulesDetector(),
    )


class TextIn(BaseModel):
    text: str


class ToggleIn(BaseModel):
    tag: str


class SelectionIn(BaseModel):
    start: int
    end: int


class MessageIn(BaseModel):
    text: str
    kept: list[str] = []  # valeurs que l'utilisateur a choisi de laisser en clair


def create_app(detector: Detector | None = None, send=send_message,
               open_browser_at: str | None = None) -> FastAPI:
    """Construit l'application. Les tests passent un faux détecteur et un faux LLM."""
    etat = {"detector": detector, "document": None, "conversation": Conversation()}
    # FastAPI répond depuis plusieurs threads : un seul touche à l'état à la fois
    verrou = threading.Lock()

    @asynccontextmanager
    async def lifespan(_app):
        if etat["detector"] is None:
            print("Chargement du modèle…")
            etat["detector"] = build_detector()
        if open_browser_at:
            webbrowser.open(open_browser_at)
        yield

    app = FastAPI(title="Maskme", lifespan=lifespan, docs_url=None, redoc_url=None)
    # contre le DNS rebinding : un site externe ne peut pas viser ce serveur
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.middleware("http")
    async def sans_cache(request, call_next):
        # sans cet en-tête, le navigateur garde l'ancien app.js après une mise à jour ;
        # no-cache = il redemande à chaque fois, et reçoit un 304 si rien n'a changé
        reponse = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            reponse.headers["Cache-Control"] = "no-cache"
        return reponse

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    # Mode Document

    def nouveau_document(text: str, name: str | None = None) -> dict:
        entites = etat["detector"].detect(text)
        with verrou:
            etat["document"] = Document(text, entites, name)
            return etat["document"].view()

    def document_courant() -> Document:
        if etat["document"] is None:
            raise HTTPException(404, "Aucun document en cours.")
        return etat["document"]

    @app.post("/api/document")
    def masquer_texte(entree: TextIn):
        if not entree.text.strip():
            raise HTTPException(422, "Le texte est vide.")
        return nouveau_document(entree.text)

    @app.post("/api/document/file")
    def masquer_fichier(file: UploadFile):
        contenu = file.file.read(MAX_FILE_MB * 1024 * 1024 + 1)
        if len(contenu) > MAX_FILE_MB * 1024 * 1024:
            raise HTTPException(413, f"Ce fichier dépasse {MAX_FILE_MB} Mo.")
        try:
            texte = read_file(file.filename or "", contenu)
        except NoTextError as erreur:
            raise HTTPException(422, {"code": "pdf_sans_texte", "message": str(erreur)}) from erreur
        except FileReadError as erreur:
            raise HTTPException(422, {"code": "illisible", "message": str(erreur)}) from erreur
        if not texte.strip():
            raise HTTPException(422, {"code": "vide", "message": "Ce fichier est vide."})
        return nouveau_document(texte, file.filename)

    @app.post("/api/document/toggle")
    def laisser_en_clair(entree: ToggleIn):
        with verrou:
            document = document_courant()
            try:
                document.toggle(entree.tag)
            except KeyError as erreur:
                raise HTTPException(404, "Étiquette inconnue.") from erreur
            return document.view()

    @app.post("/api/document/mask")
    def masquer_a_la_main(entree: SelectionIn):
        with verrou:
            document = document_courant()
            if not 0 <= entree.start < entree.end <= len(document.text):
                raise HTTPException(422, "Sélection hors du texte.")
            try:
                document.mask(entree.start, entree.end)
            except ValueError as erreur:
                raise HTTPException(409, str(erreur)) from erreur
            return document.view()

    @app.delete("/api/document")
    def effacer():
        with verrou:
            etat["document"] = None
        return {}

    # Mode Conversation

    @app.post("/api/conversation/preview")
    def reperer(entree: TextIn):
        """Repérage pendant la frappe. Rien n'est numéroté à ce stade."""
        return {"entities": [{"start": e.start, "end": e.end, "label": e.label, "text": e.text}
                             for e in etat["detector"].detect(entree.text)]}

    @app.post("/api/conversation/messages")
    def ajouter_message(entree: MessageIn):
        """Masque le message et l'ajoute au fil. La réponse se demande à part (/reply) :
        la page peut afficher le message protégé pendant l'attente."""
        if not entree.text.strip():
            raise HTTPException(422, "Le message est vide.")
        with verrou:
            etat["conversation"].add_user_message(entree.text, etat["detector"], entree.kept)
            return etat["conversation"].view()

    @app.post("/api/conversation/reply")
    def demander_reponse():
        conversation = etat["conversation"]
        if not conversation.waiting:
            raise HTTPException(409, "Aucun message en attente de réponse.")
        try:
            conversation.reply(send)  # hors du verrou : le LLM peut mettre plusieurs secondes
        except NotConfiguredError as erreur:
            raise HTTPException(503, str(erreur)) from erreur
        except ChatError as erreur:
            raise HTTPException(502, str(erreur)) from erreur
        return conversation.view()

    @app.get("/api/conversation")
    def lire_conversation():
        return etat["conversation"].view()

    @app.post("/api/conversation/new")
    def nouvelle_conversation():
        with verrou:
            etat["conversation"] = Conversation()  # la numérotation repart de 1
            return etat["conversation"].view()

    return app
