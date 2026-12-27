"""L'application en ligne : une session par navigateur, expiration, adresse et port."""

import pytest
from fastapi.testclient import TestClient

from src.app import __main__ as lancement
from src.app.server import SESSION_COOKIE, create_app
from src.app.sessions import VisitorStore
from src.models.rules_detector import RulesDetector


def faux_llm(messages):
    return "Reçu."


@pytest.fixture
def app():
    return create_app(detector=RulesDetector(), send=faux_llm)


def navigateur(app, base_url="http://127.0.0.1"):
    """Chaque TestClient garde ses propres cookies, comme un navigateur."""
    return TestClient(app, base_url=base_url)


# Une session par navigateur

def test_deux_navigateurs_ne_se_melangent_pas_en_mode_document(app):
    awa, ben = navigateur(app), navigateur(app)
    awa.post("/api/document", json={"text": "Écrire à awa@mail.fr"})
    ben.post("/api/document", json={"text": "Écrire à ben@mail.fr"})
    vue = awa.post("/api/document/toggle", json={"tag": "[EMAIL_1]"}).json()
    assert vue["text"] == "Écrire à awa@mail.fr"


def test_deux_navigateurs_ne_se_melangent_pas_en_mode_conversation(app):
    awa, ben = navigateur(app), navigateur(app)
    awa.post("/api/conversation/messages", json={"text": "Mon mail : awa@mail.fr"})
    assert ben.get("/api/conversation").json()["messages"] == []
    ben.post("/api/conversation/messages", json={"text": "Mon mail : ben@mail.fr"})
    assert "ben@mail.fr" not in awa.get("/api/conversation").text


def test_effacer_chez_l_un_ne_touche_pas_l_autre(app):
    awa, ben = navigateur(app), navigateur(app)
    awa.post("/api/document", json={"text": "Écrire à awa@mail.fr"})
    ben.delete("/api/document")
    assert awa.post("/api/document/toggle", json={"tag": "[EMAIL_1]"}).status_code == 200


def test_cookie_illisible_par_la_page_et_reserve_au_https_en_ligne(app):
    local = navigateur(app).get("/api/conversation").headers["set-cookie"]
    assert "HttpOnly" in local and "Secure" not in local
    en_ligne = navigateur(app, "https://127.0.0.1").get("/api/conversation").headers["set-cookie"]
    assert "Secure" in en_ligne


# Expiration

def test_session_inconnue_annoncee_puis_nouveau_depart(app):
    client = navigateur(app)
    client.cookies.set(SESSION_COOKIE, "session-effacee", domain="127.0.0.1")
    reponse = client.post("/api/document/toggle", json={"tag": "[EMAIL_1]"})
    assert reponse.status_code == 410
    assert reponse.json()["detail"]["code"] == "session_expiree"
    # l'ancien cookie est retiré : l'appel suivant ouvre une session neuve
    assert client.get("/api/conversation").json()["messages"] == []


def test_session_effacee_apres_une_heure_sans_activite():
    maintenant = [0.0]
    store = VisitorStore(ttl_s=3600, clock=lambda: maintenant[0])
    cle, visiteur = store.create()
    maintenant[0] = 3599
    assert store.get(cle) is visiteur  # cette visite relance le délai
    maintenant[0] = 3599 + 3600
    assert store.get(cle) is visiteur
    maintenant[0] += 3601
    assert store.get(cle) is None


def test_les_sessions_expirees_quittent_la_memoire_sans_qu_on_les_redemande():
    maintenant = [0.0]
    store = VisitorStore(ttl_s=3600, clock=lambda: maintenant[0])
    store.create()
    maintenant[0] = 3601
    store.create()
    assert len(store) == 1


def test_sans_duree_une_session_n_expire_jamais():
    maintenant = [0.0]
    store = VisitorStore(clock=lambda: maintenant[0])
    cle, visiteur = store.create()
    maintenant[0] = 1e9
    assert store.get(cle) is visiteur


# Adresse et port

def test_adresse_publique_acceptee_par_variable_d_environnement(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "maskme.run.app, autre.run.app")
    client = navigateur(create_app(detector=RulesDetector()))
    assert client.get("/", headers={"host": "maskme.run.app"}).status_code == 200
    assert client.get("/", headers={"host": "autre.run.app"}).status_code == 200
    assert client.get("/", headers={"host": "exemple.com"}).status_code == 400


@pytest.fixture
def lance(monkeypatch):
    """Lance main() sans démarrer de serveur, et note les réglages reçus."""
    recu = {}
    monkeypatch.setattr(lancement, "create_app", lambda **options: recu.update(app=options))
    monkeypatch.setattr(lancement.uvicorn, "run", lambda _app, **options: recu.update(serveur=options))

    def _lance():
        lancement.main()
        return recu
    return _lance


def test_lancement_local_inchange(monkeypatch, lance):
    monkeypatch.delenv("PORT", raising=False)
    recu = lance()
    assert (recu["serveur"]["host"], recu["serveur"]["port"]) == ("127.0.0.1", 8000)
    assert recu["app"] == {"open_browser_at": "http://127.0.0.1:8000"}


def test_lancement_en_ligne(monkeypatch, lance):
    monkeypatch.setenv("PORT", "8080")
    recu = lance()
    assert (recu["serveur"]["host"], recu["serveur"]["port"]) == ("0.0.0.0", 8080)
    assert recu["serveur"]["forwarded_allow_ips"] == "*"  # le HTTPS s'arrête au proxy de Cloud Run
    assert recu["app"] == {"session_ttl_s": 3600}  # pas de navigateur à ouvrir


# Démarrage

def test_premiere_detection_faite_au_demarrage(monkeypatch):
    # la première est bien plus lente : au serveur de l'attendre, pas au premier visiteur
    textes = []

    class Espion(RulesDetector):
        def detect(self, text):
            textes.append(text)
            return super().detect(text)

    monkeypatch.setattr("src.app.server.build_detector", Espion)
    with TestClient(create_app(), base_url="http://127.0.0.1"):
        assert len(textes) == 1
