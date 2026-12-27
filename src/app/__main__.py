"""Lance l'application : python -m src.app (depuis la racine du dépôt).

Sur l'ordinateur : 127.0.0.1:8000, et le navigateur s'ouvre.
En ligne : l'hébergeur (Cloud Run) impose son port par la variable PORT. Le serveur écoute
alors toutes les adresses du conteneur, et une session s'efface après 1 h sans activité.
"""

import os

import uvicorn

from src.app.server import create_app

HOST, PORT = "127.0.0.1", 8000
ONLINE_SESSION_TTL_S = 3600


def main() -> None:
    port = os.getenv("PORT")
    if port:
        # le HTTPS s'arrête au proxy de l'hébergeur : on croit ses en-têtes X-Forwarded-*
        uvicorn.run(create_app(session_ttl_s=ONLINE_SESSION_TTL_S), host="0.0.0.0", port=int(port),
                    log_level="warning", proxy_headers=True, forwarded_allow_ips="*")
        return
    adresse = f"http://{HOST}:{PORT}"
    print(f"Maskme : {adresse} (Ctrl+C pour arrêter)")
    uvicorn.run(create_app(open_browser_at=adresse), host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
