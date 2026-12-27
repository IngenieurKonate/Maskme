"""Le serveur : sert la page (static/) et répond à ses appels /api/...

La détection et la table de correspondance restent ici. Chaque navigateur a sa session,
reconnue par un cookie. Adresse d'écoute : voir __main__.py.
"""

import os
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src.app.sessions import Conversation, Document, Visitor, VisitorStore
from src.models.detector import Detector
from src.services.chat_service import ChatError, NotConfiguredError, send_message
from src.services.file_reader_service import FileReadError, NoTextError, read_file

STATIC = Path(__file__).parent / "static"
MAX_FILE_MB = 20
SESSION_COOKIE = "maskme_session"
LOCAL_HOSTS = ["127.0.0.1", "localhost"]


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


class SessionExpiredError(Exception):
    """Le navigateur présente une session que le serveur n'a plus."""


def create_app(detector: Detector | None = None, send=send_message,
               open_browser_at: str | None = None, session_ttl_s: float | None = None) -> FastAPI:
    """Construit l'application. Les tests passent un faux détecteur et un faux LLM.

    session_ttl_s : durée d'une session sans activité (None : jamais effacée).
    """
    etat = {"detector": detector}
    visiteurs = VisitorStore(session_ttl_s)

    @asynccontextmanager
    async def lifespan(_app):
        if etat["detector"] is None:
            print("Chargement du modèle…")
            etat["detector"] = build_detector()
            # la toute première détection prend plusieurs secondes : on la fait ici,
            # pour que le premier visiteur ne l'attende pas
            etat["detector"].detect("Bonjour, je suis Awa.")
        if open_browser_at:
            webbrowser.open(open_browser_at)
        yield

    app = FastAPI(title="Maskme", lifespan=lifespan, docs_url=None, redoc_url=None)
    # contre le DNS rebinding : un site externe ne peut pas viser ce serveur.
    # En ligne, ALLOWED_HOSTS ajoute l'adresse publique (ou plusieurs, séparées par des virgules).
    publics = [h.strip() for h in os.getenv("ALLOWED_HOSTS", "").split(",") if h.strip()]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS + publics)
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

    # Sessions

    def visiteur_courant(request: Request, response: Response) -> Visitor:
        cle = request.cookies.get(SESSION_COOKIE)
        if cle:
            visiteur = visiteurs.get(cle)
            if visiteur is None:
                raise SessionExpiredError
            return visiteur
        cle, visiteur = visiteurs.create()
        # sans durée : le cookie disparaît avec le navigateur
        response.set_cookie(SESSION_COOKIE, cle, httponly=True, samesite="lax",
                            secure=request.url.scheme == "https")
        return visiteur

    Visiteur = Annotated[Visitor, Depends(visiteur_courant)]

    @app.exception_handler(SessionExpiredError)
    def session_expiree(_request, _erreur):
        reponse = JSONResponse(status_code=410, content={"detail": {
            "code": "session_expiree", "message": "Votre session a expiré."}})
        reponse.delete_cookie(SESSION_COOKIE)  # l'appel suivant ouvrira une session neuve
        return reponse

    # Mode Document

    def nouveau_document(visiteur: Visitor, text: str, name: str | None = None) -> dict:
        entites = etat["detector"].detect(text)
        with visiteur.lock:
            visiteur.document = Document(text, entites, name)
            return visiteur.document.view()

    def document_courant(visiteur: Visitor) -> Document:
        if visiteur.document is None:
            raise HTTPException(404, "Aucun document en cours.")
        return visiteur.document

    @app.post("/api/document")
    def masquer_texte(entree: TextIn, visiteur: Visiteur):
        if not entree.text.strip():
            raise HTTPException(422, "Le texte est vide.")
        return nouveau_document(visiteur, entree.text)

    @app.post("/api/document/file")
    def masquer_fichier(file: UploadFile, visiteur: Visiteur):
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
        return nouveau_document(visiteur, texte, file.filename)

    @app.post("/api/document/toggle")
    def laisser_en_clair(entree: ToggleIn, visiteur: Visiteur):
        with visiteur.lock:
            document = document_courant(visiteur)
            try:
                document.toggle(entree.tag)
            except KeyError as erreur:
                raise HTTPException(404, "Étiquette inconnue.") from erreur
            return document.view()

    @app.post("/api/document/mask")
    def masquer_a_la_main(entree: SelectionIn, visiteur: Visiteur):
        with visiteur.lock:
            document = document_courant(visiteur)
            if not 0 <= entree.start < entree.end <= len(document.text):
                raise HTTPException(422, "Sélection hors du texte.")
            try:
                document.mask(entree.start, entree.end)
            except ValueError as erreur:
                raise HTTPException(409, str(erreur)) from erreur
            return document.view()

    @app.delete("/api/document")
    def effacer(visiteur: Visiteur):
        with visiteur.lock:
            visiteur.document = None
        return {}

    # Mode Conversation

    @app.post("/api/conversation/preview")
    def reperer(entree: TextIn, _visiteur: Visiteur):
        """Repérage pendant la frappe. Rien n'est numéroté à ce stade."""
        return {"entities": [{"start": e.start, "end": e.end, "label": e.label, "text": e.text}
                             for e in etat["detector"].detect(entree.text)]}

    @app.post("/api/conversation/messages")
    def ajouter_message(entree: MessageIn, visiteur: Visiteur):
        """Masque le message et l'ajoute au fil. La réponse se demande à part (/reply) :
        la page peut afficher le message protégé pendant l'attente."""
        if not entree.text.strip():
            raise HTTPException(422, "Le message est vide.")
        with visiteur.lock:
            visiteur.conversation.add_user_message(entree.text, etat["detector"], entree.kept)
            return visiteur.conversation.view()

    @app.post("/api/conversation/reply")
    def demander_reponse(visiteur: Visiteur):
        conversation = visiteur.conversation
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
    def lire_conversation(visiteur: Visiteur):
        return visiteur.conversation.view()

    @app.post("/api/conversation/new")
    def nouvelle_conversation(visiteur: Visiteur):
        with visiteur.lock:
            visiteur.conversation = Conversation()  # la numérotation repart de 1
            return visiteur.conversation.view()

    return app
