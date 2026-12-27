#!/usr/bin/env bash
# Garde le serveur éveillé (à lancer une seule fois) : Cloud Scheduler ouvre la page toutes les
# 5 minutes. Sans visite, Cloud Run éteint l'instance, et la suivante attend environ 30 s
# que le modèle se recharge.
#
#   PROJET=mon-projet-gcp ./deploiement/eveil.sh
#
# Coût : Cloud Run facture le temps des requêtes, pas l'attente entre deux. Une instance gardée
# en permanence (--min-instances 1) coûterait, elle, environ 39 $ par mois.
# Google peut quand même éteindre l'instance de temps en temps : l'attente devient rare, pas nulle.
set -euo pipefail

: "${PROJET:?Indiquer le projet Google Cloud : PROJET=... $0}"
REGION=europe-west1
export CLOUDSDK_CORE_PROJECT="$PROJET"

gcloud services enable cloudscheduler.googleapis.com
NUMERO="$(gcloud projects describe "$PROJET" --format 'value(projectNumber)')"
# la page d'accueil n'ouvre pas de session : ces visites ne laissent rien en mémoire
gcloud scheduler jobs create http maskme-eveil --location "$REGION" \
  --schedule "*/5 * * * *" --http-method GET --attempt-deadline 60s \
  --uri "https://maskme-$NUMERO.$REGION.run.app/"
