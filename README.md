# Maskme

**Filtre local de données personnelles avant transmission à un LLM.**

Maskme détecte et masque, directement sur votre ordinateur, les données personnelles d'un texte français avant de l'envoyer à un LLM externe (ChatGPT, Claude, Gemini...). Le texte original ne quitte jamais la machine.

```
Entrée  : Je soussigné Monsieur Koné Moussa, né le 03/07/2000.
Sortie  : Je soussigné Monsieur [NOM_1], né le [DATE_NAISSANCE_1].
```

**Catégories détectées** : `NOM`, `EMAIL`, `TELEPHONE`, `ADRESSE`, `DATE_NAISSANCE`.

---

## Fonctionnement

```
Texte original ─▶ CamemBERT + tête de classification ─▶ entités détectées
              ─▶ masquage numéroté ([NOM_1], [EMAIL_1]...) ─▶ aperçu local
              ─▶ envoi du texte masqué au LLM ─▶ démasquage local de la réponse
```

- **Modèle** : [CamemBERT-base](https://huggingface.co/almanach/camembert-base) fine-tuné en classification de tokens (étiquettes BIO).
- **Baseline** : le même modèle avec l'encodeur gelé, seule la tête de classification est entraînée.
- **Données** : parties françaises de [AI4Privacy pii-masking-200k](https://huggingface.co/datasets/ai4privacy/pii-masking-200k) et [Gretel synthetic_pii_finance_multilingual](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual).
- **Exécution** : entraînement sur GPU (Google Colab), inférence locale sur CPU.

**Application Streamlit** :

| Page | Fonction |
|---|---|
| **Masquage** | Coller un texte ou charger un `.txt` / `.pdf`, puis obtenir le texte masqué |
| **Chat** | Discuter avec un LLM : chaque message est masqué avant l'envoi, et la réponse est démasquée localement |

---

## Structure du dépôt

```
Maskme/
├── configs/                    # hyperparamètres (baseline, modèle principal, évaluation)
├── data/                       # vide sur GitHub : les données sont sur le Drive (voir data/indication.md)
├── docs/
│   ├── PRD.md                  # besoin, périmètre, exigences, critères de réussite, contrat d'interfaces
│   └── collaboration.md        # tâches, méthode de travail, propriété des fichiers
├── notebooks/
│   ├── 00_data_exploration.ipynb
│   ├── 01_data_preparation.ipynb
│   ├── 02_baseline_model.ipynb
│   ├── 03_main_model.ipynb
│   └── 04_comparaison.ipynb
├── reports/                    # métriques (JSON) et figures (PNG)
├── scripts/
│   ├── data/                   # chargement, nettoyage, découpage, alignement
│   ├── evaluation/             # métriques et performances CPU communes
│   ├── models/                 # entraînement de la baseline et du modèle principal
│   └── sync_reports.py         # copie des rapports du Drive vers reports/
├── src/
│   ├── app/                    # application Streamlit
│   ├── models/                 # étiquettes, interface Detector, détecteur CamemBERT
│   ├── services/               # anonymisation, lecture de fichiers, chat
│   └── config.py               # chemins vers le Drive partagé
└── tests/
```

Les données et les modèles entraînés sont stockés sur un **Google Drive partagé**, jamais sur GitHub. Le code y accède via la variable `RACINE_DRIVE` du fichier `.env`.

---

## Installation

Prérequis : Python 3.10 ou plus récent, accès au Drive partagé `Maskme`.

```powershell
git clone https://github.com/IngenieurKonate/Maskme.git
cd Maskme
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements_dev.txt
copy .env.example .env
```

Remplir ensuite `.env` :

| Variable | Description |
|---|---|
| `RACINE_DRIVE` | Chemin local du dossier `Maskme` sur le Drive, par exemple `G:/Mon Drive/Colab_projects/projet_nlp_bdia3/Maskme` |
| `LLM_API_KEY` | Clé API du LLM utilisé par la page Chat |
| `LLM_MODEL` | Nom du modèle LLM |

## Utilisation

**Lancer l'application**

```powershell
streamlit run src/app/app.py
```

**Lancer les tests**

```powershell
pytest
```

**Entraîner un modèle** : ouvrir `notebooks/02_baseline_model.ipynb` ou `notebooks/03_main_model.ipynb` dans VS Code avec un kernel Colab GPU. La procédure est détaillée dans [docs/collaboration.md](docs/collaboration.md#35-google-colab--entraîner-sur-gpu).

---

## État d'avancement

| Élément | État |
|---|---|
| Structure du dépôt et du Drive | ✅ En place |
| Contrat d'interfaces (`labels.py`, `detector.py`, `config.py`) | ✅ En place |
| Exploration des données | ⏳ À faire |
| Préparation des données | ⏳ À faire |
| Modèle baseline | ⏳ À faire |
| Modèle principal | ⏳ À faire |
| Évaluation et comparaison | ⏳ À faire |
| Application Streamlit | 🔧 Squelette en place |

Le planning et la répartition des tâches sont dans [docs/collaboration.md](docs/collaboration.md#2-répartition-des-tâches).

---

## Équipe

| Membre | Rôle |
|---|---|
| **Bachirou** | Préparation des données, modèle principal, évaluation |
| **Karamo** | Modèle baseline, application web |

Projet de fin de module NLP, BDIA 3.

## Documentation

- [PRD](docs/PRD.md) : besoin, périmètre, exigences, critères de réussite, contrat d'interfaces.
- [Collaboration](docs/collaboration.md) : répartition des tâches, méthode de travail, propriété des fichiers.
- [Proposition initiale](docs/Proposition_projet_NLP_Filtre_local.pdf).

## Licence

Voir [LICENSE](LICENSE).
