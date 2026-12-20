"""Lance l'application : python -m src.app (depuis la racine du dépôt)."""

import uvicorn

from src.app.server import create_app

HOST, PORT = "127.0.0.1", 8000

if __name__ == "__main__":
    adresse = f"http://{HOST}:{PORT}"
    print(f"Maskme : {adresse} (Ctrl+C pour arrêter)")
    uvicorn.run(create_app(open_browser_at=adresse), host=HOST, port=PORT, log_level="warning")
