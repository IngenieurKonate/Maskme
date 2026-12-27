#!/usr/bin/env bash
# Construit l'image et met l'application en ligne sur Cloud Run.
#
#   PROJET=mon-projet-gcp ./deploiement/deployer.sh
#   PROJET=mon-projet-gcp IMAGE=<image déjà construite> ./deploiement/deployer.sh
#
# À préparer une seule fois : gcloud auth login, un projet avec facturation, les API
# run, cloudbuild, artifactregistry et secretmanager, le dépôt d'images « maskme »,
# le compte de service « maskme-app » et le secret « llm-api-key » qu'il a le droit de lire.
#
# RACINE_DRIVE et LLM_MODEL viennent de .env (ou de l'environnement). La clé du LLM n'est
# jamais lue ici : Cloud Run la prend dans Secret Manager.
set -euo pipefail
cd "$(dirname "$0")/.."

: "${PROJET:?Indiquer le projet Google Cloud : PROJET=... $0}"
REGION=europe-west1
SERVICE=maskme
if [[ -f .env ]]; then set -a; source .env; set +a; fi
: "${RACINE_DRIVE:?RACINE_DRIVE manque (voir .env.example)}"
: "${LLM_MODEL:?LLM_MODEL manque (voir .env.example)}"

if [[ -z "${IMAGE:-}" ]]; then
  IMAGE="$REGION-docker.pkg.dev/$PROJET/maskme/app:$(git rev-parse --short HEAD)"

  # Dossier d'envoi à part, hors du dépôt : on n'y met que le nécessaire. .env ne peut pas partir
  # dans l'image, et le modèle ne peut ni finir sur GitHub ni être écarté par .gitignore.
  ENVOI="$(mktemp -d)"
  trap 'rm -rf "$ENVOI"' EXIT
  FINAL=models/main_model/final
  mkdir -p "$ENVOI/maskme/$FINAL"
  cp deploiement/Dockerfile deploiement/requirements.txt "$ENVOI/"
  rsync -a --exclude __pycache__ src "$ENVOI/"
  for f in config.json model.safetensors tokenizer.json tokenizer_config.json; do
    cp "$RACINE_DRIVE/$FINAL/$f" "$ENVOI/maskme/$FINAL/"
  done
  # sur le Drive, le modèle n'est lisible que par son propriétaire ; dans l'image,
  # l'application tourne avec un autre utilisateur
  chmod -R a+rX "$ENVOI"

  if [[ "${LOCAL:-}" ]]; then  # LOCAL=1 : seulement construire, avec le Docker de la machine
    docker build -t maskme-app "$ENVOI"
    exit
  fi

  gcloud builds submit "$ENVOI" --project "$PROJET" --region "$REGION" --tag "$IMAGE" --timeout 30m
fi

# Cloud Run accepte deux adresses pour un même service ; la première se déduit du numéro de projet
NUMERO="$(gcloud projects describe "$PROJET" --format 'value(projectNumber)')"
HOTES="$SERVICE-$NUMERO.$REGION.run.app"
AUTRE="$(gcloud run services describe "$SERVICE" --project "$PROJET" --region "$REGION" \
  --format 'value(status.url)' 2>/dev/null | sed 's#https://##' || true)"
if [[ -n "$AUTRE" && "$AUTRE" != "$HOTES" ]]; then HOTES="$HOTES,$AUTRE"; fi

# max-instances 1 : les sessions sont en mémoire, deux instances ne les partageraient pas
# min-instances 0 : rien à payer quand personne ne l'utilise
# OMP_NUM_THREADS : PyTorch voit les 6 processeurs de la machine hôte et lance trop de threads ;
#   à 2, autant que de vCPU, une page prend 2 s au lieu de 5,6 s
# cpu-boost : plus de processeur pendant le démarrage, donc un premier chargement plus court
gcloud run deploy "$SERVICE" --project "$PROJET" --region "$REGION" --image "$IMAGE" \
  --service-account "maskme-app@$PROJET.iam.gserviceaccount.com" \
  --cpu 2 --memory 4Gi --min-instances 0 --max-instances 1 --max 1 --cpu-boost \
  --allow-unauthenticated \
  --set-env-vars "^@^ALLOWED_HOSTS=$HOTES@LLM_MODEL=$LLM_MODEL@LLM_BASE_URL=${LLM_BASE_URL:-}@OMP_NUM_THREADS=2" \
  --set-secrets "LLM_API_KEY=llm-api-key:latest"
