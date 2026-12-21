"""Tests du service de chat (K3), sans réseau : un faux transport répond à la place du LLM."""

import json

import httpx
import pytest

from src.services.chat_service import ChatError, NotConfiguredError, send_message


@pytest.fixture
def config(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "cle-de-test")
    monkeypatch.setenv("LLM_MODEL", "modele-test")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.test/v1/")


def faux_client(repondre):
    return httpx.Client(transport=httpx.MockTransport(repondre))


def test_envoie_l_historique_masque_et_rend_la_reponse(config):
    recu = {}

    def repondre(requete):
        recu["url"] = str(requete.url)
        recu["auth"] = requete.headers["Authorization"]
        recu["corps"] = json.loads(requete.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "Bonjour [NOM_1]"}}]})

    historique = [{"role": "user", "content": "Je suis [NOM_1]."}]
    assert send_message(historique, client=faux_client(repondre)) == "Bonjour [NOM_1]"
    assert recu["url"] == "https://llm.test/v1/chat/completions"
    assert recu["auth"] == "Bearer cle-de-test"
    assert recu["corps"]["model"] == "modele-test"
    # La consigne système d'abord, puis exactement l'historique masqué
    assert recu["corps"]["messages"][0]["role"] == "system"
    assert recu["corps"]["messages"][1:] == historique


def test_modele_qui_reflechit_seul_le_texte_est_garde(config):
    # mistral-large renvoie sa réflexion puis son texte, en morceaux
    morceaux = [{"type": "thinking", "thinking": [{"type": "text", "text": "je réfléchis"}]},
                {"type": "text", "text": "Bonjour "}, {"type": "text", "text": "[NOM_1]"}]
    client = faux_client(lambda requete: httpx.Response(
        200, json={"choices": [{"message": {"content": morceaux}}]}))
    assert send_message([{"role": "user", "content": "Je suis [NOM_1]."}], client=client) == "Bonjour [NOM_1]"


def test_sans_configuration(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("LLM_MODEL", "modele-test")
    with pytest.raises(NotConfiguredError):
        send_message([{"role": "user", "content": "Bonjour"}])


def test_refus_du_service(config):
    client = faux_client(lambda requete: httpx.Response(401, json={"error": "cle invalide"}))
    with pytest.raises(ChatError, match="401"):
        send_message([{"role": "user", "content": "Bonjour"}], client=client)


def test_service_injoignable(config):
    def couper(requete):
        raise httpx.ConnectError("pas de réseau", request=requete)

    with pytest.raises(ChatError, match="injoignable"):
        send_message([{"role": "user", "content": "Bonjour"}], client=faux_client(couper))


def test_reponse_dans_un_format_inattendu(config):
    client = faux_client(lambda requete: httpx.Response(200, json={"rien": True}))
    with pytest.raises(ChatError, match="format"):
        send_message([{"role": "user", "content": "Bonjour"}], client=client)
