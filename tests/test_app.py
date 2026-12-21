"""Parcours complet des deux modes, avec les règles et un faux LLM.

Le vrai modèle est trop lent à charger pour des tests ; l'appli ne dépend que de detect().
"""

import pytest
from fastapi.testclient import TestClient

from src.app.server import create_app
from src.models.rules_detector import RulesDetector
from src.services.chat_service import ChatError, NotConfiguredError

TEXTE = ("Mon IBAN est FR76 3000 6000 0112 3456 7890 189, écrire à awa@mail.fr ou à Inès. "
         "Mot de passe : Lyon2024! Inès confirmera.")


class FauxLLM:
    def __init__(self):
        self.recu = []
        self.panne = None

    def __call__(self, messages):
        if self.panne:
            raise self.panne
        self.recu.append(messages)
        return "Bien reçu. J'écris à [EMAIL_1] pour le compte [IBAN_1]."


@pytest.fixture
def llm():
    return FauxLLM()


@pytest.fixture
def client(llm):
    app = create_app(detector=RulesDetector(), send=llm)
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def test_page_et_hote_refuse(client):
    assert client.get("/").status_code == 200
    # Un nom d'hôte étranger est refusé (protection contre le « DNS rebinding »)
    assert client.get("/", headers={"host": "exemple.com"}).status_code == 400


def test_la_page_n_est_jamais_gardee_en_cache(client):
    # sinon le navigateur sert l'ancien app.js après une mise à jour
    assert client.get("/").headers["cache-control"] == "no-cache"
    assert client.get("/static/app.js").headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get("/api/conversation").headers


# Mode Document

def test_masquage_d_un_texte(client):
    vue = client.post("/api/document", json={"text": TEXTE}).json()
    assert [r["tag"] for r in vue["rows"]] == ["[IBAN_1]", "[EMAIL_1]", "[MOT_DE_PASSE_1]"]
    assert "FR76" not in vue["masked"] and "[IBAN_1]" in vue["masked"]


def test_laisser_en_clair_puis_masquer_de_nouveau(client):
    client.post("/api/document", json={"text": TEXTE})
    vue = client.post("/api/document/toggle", json={"tag": "[MOT_DE_PASSE_1]"}).json()
    assert "Lyon2024!" in vue["masked"]
    assert [r["kept"] for r in vue["rows"]] == [False, False, True]
    vue = client.post("/api/document/toggle", json={"tag": "[MOT_DE_PASSE_1]"}).json()
    assert "Lyon2024!" not in vue["masked"]


def test_masquer_un_mot_oublie_partout_avec_le_numero_suivant(client):
    client.post("/api/document", json={"text": TEXTE})
    debut = TEXTE.index("Inès")
    vue = client.post("/api/document/mask", json={"start": debut, "end": debut + 4}).json()
    assert "Inès" not in vue["masked"]  # les deux occurrences
    assert vue["masked"].count("[NOM_1]") == 2
    ligne = next(r for r in vue["rows"] if r["tag"] == "[NOM_1]")
    assert ligne["manual"] and ligne["value"] == "Inès"
    # Les étiquettes déjà attribuées n'ont pas changé
    assert [r["tag"] for r in vue["rows"] if not r["manual"]] == ["[IBAN_1]", "[EMAIL_1]", "[MOT_DE_PASSE_1]"]


def test_selection_sur_une_donnee_deja_reperee(client):
    client.post("/api/document", json={"text": TEXTE})
    debut = TEXTE.index("awa@mail.fr")
    assert client.post("/api/document/mask", json={"start": debut, "end": debut + 3}).status_code == 409


def test_fichier_txt_et_pdf_sans_texte(client):
    vue = client.post("/api/document/file", files={"file": ("note.txt", TEXTE.encode())}).json()
    assert vue["name"] == "note.txt" and len(vue["rows"]) == 3
    reponse = client.post("/api/document/file", files={"file": ("scan.pdf", b"%PDF-1.4 rien")})
    assert reponse.status_code == 422
    reponse = client.post("/api/document/file", files={"file": ("photo.png", b"...")})
    assert reponse.status_code == 422


def test_effacer(client):
    client.post("/api/document", json={"text": TEXTE})
    client.delete("/api/document")
    assert client.post("/api/document/toggle", json={"tag": "[IBAN_1]"}).status_code == 404


# Mode Conversation

def test_le_llm_ne_recoit_que_des_etiquettes(client, llm):
    client.post("/api/conversation/messages", json={"text": TEXTE})
    vue = client.post("/api/conversation/reply").json()

    envoye = str(llm.recu[0])
    for secret in ("FR76", "awa@mail.fr", "Lyon2024!"):
        assert secret not in envoye
    # La réponse s'affiche avec les vraies valeurs, remises en place localement (PRD F7)
    reponse = vue["messages"][1]["segments"]
    assert {"tag": "[EMAIL_1]", "value": "awa@mail.fr"} in reponse
    assert not vue["waiting"]


def test_numerotation_coherente_sur_toute_la_conversation(client, llm):
    client.post("/api/conversation/messages", json={"text": "Mon mail : awa@mail.fr"})
    client.post("/api/conversation/reply")
    client.post("/api/conversation/messages", json={"text": "Et b@mail.fr, puis awa@mail.fr"})
    client.post("/api/conversation/reply")
    assert llm.recu[1][-1]["content"] == "Et [EMAIL_2], puis [EMAIL_1]"


def test_valeur_laissee_en_clair_avant_l_envoi(client, llm):
    client.post("/api/conversation/messages",
                json={"text": "Mon mail : awa@mail.fr", "kept": ["awa@mail.fr"]})
    client.post("/api/conversation/reply")
    assert llm.recu[0][-1]["content"] == "Mon mail : awa@mail.fr"


def test_panne_du_llm_puis_reessai(client, llm):
    client.post("/api/conversation/messages", json={"text": "Bonjour"})
    llm.panne = ChatError("Le LLM est injoignable.")
    assert client.post("/api/conversation/reply").status_code == 502
    assert client.get("/api/conversation").json()["waiting"]  # le message attend toujours
    llm.panne = None
    assert client.post("/api/conversation/reply").status_code == 200


def test_llm_non_configure(client, llm):
    client.post("/api/conversation/messages", json={"text": "Bonjour"})
    llm.panne = NotConfiguredError("Aucun LLM configuré")
    assert client.post("/api/conversation/reply").status_code == 503


def test_nouvelle_conversation_remet_la_numerotation_a_zero(client, llm):
    client.post("/api/conversation/messages", json={"text": "awa@mail.fr"})
    client.post("/api/conversation/reply")
    assert client.post("/api/conversation/new").json()["messages"] == []
    client.post("/api/conversation/messages", json={"text": "b@mail.fr"})
    client.post("/api/conversation/reply")
    assert llm.recu[-1][-1]["content"] == "[EMAIL_1]"


def test_reperage_pendant_la_frappe(client):
    entites = client.post("/api/conversation/preview", json={"text": "Écrire à awa@mail.fr"}).json()
    assert entites["entities"] == [{"start": 9, "end": 20, "label": "EMAIL", "text": "awa@mail.fr"}]
