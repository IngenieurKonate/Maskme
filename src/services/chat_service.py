"""Envoi de la conversation masquée au LLM externe (tâche K3, PRD 12.6).

Le service parle le format « chat completions » d'OpenAI, que suivent aussi Mistral, Groq,
Gemini, OpenRouter ou Ollama : on change de fournisseur dans .env, sans toucher au code.

    LLM_BASE_URL=https://api.mistral.ai/v1
    LLM_MODEL=mistral-small-latest
    LLM_API_KEY=...

Ce module ne reçoit que des textes déjà masqués. C'est le seul qui sort de l'ordinateur.
"""

import os

import httpx
from dotenv import load_dotenv

load_dotenv()

DEFAULT_BASE_URL = "https://api.mistral.ai/v1"
TIMEOUT_S = 60

# Sans cette consigne, un LLM a tendance à « corriger » [NOM_1] en un vrai prénom ou à
# changer son format. Le démasquage ne retrouverait plus la valeur.
SYSTEM_PROMPT = (
    "Certaines informations personnelles de la conversation ont été remplacées par des "
    "étiquettes comme [NOM_1], [EMAIL_1] ou [IBAN_1]. Quand tu en as besoin, recopie ces "
    "étiquettes exactement, crochets compris. Ne cherche jamais à deviner ce qu'elles cachent."
)


class ChatError(RuntimeError):
    """Le LLM n'a pas pu répondre (réseau, service indisponible, réponse illisible)."""


class NotConfiguredError(ChatError):
    """LLM_API_KEY ou LLM_MODEL manque dans .env."""


def send_message(messages: list[dict[str, str]], client: httpx.Client | None = None) -> str:
    """Envoie l'historique masqué au LLM et retourne sa réponse.

    messages : [{"role": "user" | "assistant", "content": "..."}]
    client : pour les tests ; par défaut, un client HTTP ordinaire.
    """
    api_key = os.getenv("LLM_API_KEY")
    model = os.getenv("LLM_MODEL")
    if not api_key or not model:
        raise NotConfiguredError("Aucun LLM configuré : renseignez LLM_API_KEY et LLM_MODEL dans .env.")
    base_url = (os.getenv("LLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")

    client = client or httpx.Client(timeout=TIMEOUT_S)
    try:
        reponse = client.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model,
                  "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *messages]},
        )
        reponse.raise_for_status()
        return reponse.json()["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as erreur:
        raise ChatError(f"Le LLM a refusé la requête (code {erreur.response.status_code}).") from erreur
    except httpx.HTTPError as erreur:
        raise ChatError("Le LLM est injoignable.") from erreur
    except (KeyError, IndexError, TypeError, ValueError) as erreur:
        raise ChatError("Réponse du LLM dans un format inattendu.") from erreur
