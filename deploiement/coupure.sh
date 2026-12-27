#!/usr/bin/env bash
# Installe la coupure automatique du lien public (à lancer une seule fois) :
# budget -> message Pub/Sub -> workflow coupure.yaml -> Cloud Run fermé au public.
#
#   PROJET=mon-projet-gcp ./deploiement/coupure.sh
#
# Il reste ensuite à relier le budget au sujet « maskme-budget » (gcloud billing budgets update
# --notifications-rule-pubsub-topic). Pour rouvrir le lien après une coupure :
#   gcloud run services update maskme --project PROJET --region europe-west1 --ingress all
set -euo pipefail
cd "$(dirname "$0")"

: "${PROJET:?Indiquer le projet Google Cloud : PROJET=... $0}"
REGION=europe-west1
COMPTE="maskme-coupure@$PROJET.iam.gserviceaccount.com"
export CLOUDSDK_CORE_PROJECT="$PROJET"

gcloud services enable pubsub.googleapis.com workflows.googleapis.com \
  workflowexecutions.googleapis.com eventarc.googleapis.com
gcloud pubsub topics create maskme-budget
gcloud iam service-accounts create maskme-coupure --display-name "Coupure automatique de Maskme"
sleep 10  # le temps que le compte soit connu partout

# Le strict nécessaire : lancer le workflow, et modifier ce service Cloud Run seulement
gcloud projects add-iam-policy-binding "$PROJET" --member "serviceAccount:$COMPTE" \
  --role roles/workflows.invoker --condition None --format none
gcloud run services add-iam-policy-binding maskme --region "$REGION" \
  --member "serviceAccount:$COMPTE" --role roles/run.developer --format none
gcloud iam service-accounts add-iam-policy-binding "maskme-app@$PROJET.iam.gserviceaccount.com" \
  --member "serviceAccount:$COMPTE" --role roles/iam.serviceAccountUser --format none

gcloud workflows deploy maskme-coupure --location "$REGION" --source coupure.yaml \
  --service-account "$COMPTE" --format none
gcloud eventarc triggers create maskme-coupure --location "$REGION" \
  --destination-workflow maskme-coupure --destination-workflow-location "$REGION" \
  --event-filters type=google.cloud.pubsub.topic.v1.messagePublished \
  --transport-topic "projects/$PROJET/topics/maskme-budget" --service-account "$COMPTE"
