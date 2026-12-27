# Image de l'application en ligne, avec le modèle dedans. Elle reste privée (licence des données).
# Construite par deploiement/deployer.sh, qui prépare un dossier contenant seulement :
# requirements.txt, src/ et maskme/models/main_model/final/ (copié depuis le Drive).
FROM python:3.12-slim

ENV PIP_NO_CACHE_DIR=1 PYTHONUNBUFFERED=1
WORKDIR /app

# torch sans CUDA : pas de GPU sur Cloud Run, et plusieurs Go en moins
RUN pip install torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt

# du plus stable au plus changeant : modifier le code ne renvoie pas le modèle
COPY maskme/ /maskme/
COPY src/ src/
# modules compilés d'avance : le conteneur démarre plus vite
RUN python -m compileall -q src

# le même chemin que sur le Drive : config.py trouve le modèle sans changement
ENV RACINE_DRIVE=/maskme HF_HUB_OFFLINE=1

RUN useradd --no-create-home maskme
USER maskme

# Cloud Run donne le port par la variable PORT
CMD ["python", "-m", "src.app"]
