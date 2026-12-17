# Maskme

**Filtre local de données personnelles avant transmission à un LLM.**

Maskme détecte et masque, directement sur votre ordinateur, les données personnelles d'un texte français avant de l'envoyer à un LLM externe (ChatGPT, Claude, Gemini...). Le texte original ne quitte jamais la machine.

```
Entrée  : Je soussigné Monsieur Koné Moussa, né le 03/07/2000.
Sortie  : Je soussigné Monsieur [NOM_1], né le [DATE_NAISSANCE_1].
```

**Catégories détectées** :

- par le modèle : `NOM`, `EMAIL`, `TELEPHONE`, `ADRESSE`, `DATE_NAISSANCE`, `MOT_DE_PASSE` ;
- par des règles : `IBAN`, `CARTE_BANCAIRE`, `IP`, `CLE_API`, `CRYPTO`, `PIN`, `PASSEPORT` ;
- **+ 2** renforcées par des règles : `MOT_DE_PASSE` et `EMAIL`, car le modèle manque la plupart des mots de passe réalistes et quelques e-mails.

---

## Fonctionnement

```
                ┌─▶ CamemBERT + tête de classification ─┐
Texte original ─┤                                       ├─▶ fusion (la règle l'emporte)
                └─▶ règles (IBAN, carte bancaire, IP...) ┘
   ─▶ masquage numéroté ([NOM_1], [EMAIL_1]...) ─▶ aperçu local
   ─▶ envoi du texte masqué au LLM ─▶ démasquage local de la réponse
```

Le modèle et les règles analysent le même texte original, en parallèle. Tout s'exécute sur l'ordinateur de l'utilisateur.

- **Modèle** : [CamemBERT-base](https://huggingface.co/almanach/camembert-base) fine-tuné en classification de tokens (étiquettes BIO).
- **Baseline** : le même modèle avec l'encodeur gelé, seule la tête de classification est entraînée.
- **Données** : parties françaises de [AI4Privacy pii-masking-200k](https://huggingface.co/datasets/ai4privacy/pii-masking-200k) (61 958 phrases) et [Gretel synthetic_pii_finance_multilingual](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual) (4 426 documents financiers), nettoyées et mélangées en train / validation / test (80 / 10 / 10), plus un jeu de test manuel de 105 textes réalistes.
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
│   ├── collaboration.md        # tâches, méthode de travail, propriété des fichiers
│   └── collaboration.pdf       # même contenu, version PDF (source : collaboration.tex)
├── notebooks/
│   ├── 00_data_exploration.ipynb
│   ├── 01_data_preparation.ipynb
│   ├── 02_baseline_model.ipynb
│   ├── 03_main_model.ipynb
│   └── 04_comparaison.ipynb
├── reports/                    # métriques (JSON) et figures (PNG)
├── scripts/
│   ├── data/                   # chargement, nettoyage, découpage, test manuel, alignement BIO
│   ├── evaluation/             # métriques, performances CPU et graphiques communs
│   ├── models/                 # entraînement de la baseline et du modèle principal
│   └── sync_reports.py         # copie des rapports du Drive vers reports/
├── src/
│   ├── app/                    # application Streamlit
│   ├── models/                 # étiquettes, interface Detector, détecteurs CamemBERT, à règles et combiné
│   ├── services/               # anonymisation, lecture de fichiers, chat
│   └── config.py               # chemins vers le Drive partagé
└── tests/
```

Les données et les modèles entraînés sont stockés sur un **Google Drive partagé**, jamais sur GitHub. Le code y accède via la variable `RACINE_DRIVE` du fichier `.env`.

---

## Installation

Prérequis : Python 3.10 ou plus récent, accès au Drive partagé `Maskme` et [Google Drive pour ordinateur](https://www.google.com/drive/download/) (le Drive apparaît comme un disque, par exemple `G:`).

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

Chaque membre travaille ensuite sur ses propres branches, jamais directement sur `main` (voir [docs/collaboration.md](docs/collaboration.md#33-github--branches-et-pull-requests)) :

```powershell
git switch feature/baseline_model   # ou feature/app, feature/main-model...
git merge origin/main               # récupérer ce qui a été fusionné dans main
git push
```

## Utilisation

**Lancer l'application**

```powershell
streamlit run src/app/app.py
```

**Lancer les tests**

```powershell
pytest
```

**Évaluer un modèle entraîné** (scores, vitesse et matrices de confusion, écrits sur le Drive) :

```powershell
python -m scripts.evaluation.run main_model   # ou baseline
```

**Entraîner un modèle** : ouvrir `notebooks/02_baseline_model.ipynb` ou `notebooks/03_main_model.ipynb` dans VS Code avec un kernel Colab GPU. La procédure est détaillée dans [docs/collaboration.md](docs/collaboration.md#35-google-colab--entraîner-sur-gpu).

---

## État d'avancement

| Élément | État |
|---|---|
| Structure du dépôt et du Drive | ✅ En place |
| Contrat d'interfaces (`labels.py`, `detector.py`, `config.py`) | ✅ En place |
| Exploration des données | ✅ Terminée (`notebooks/00_data_exploration.ipynb`) |
| Préparation des données | ✅ Terminée : splits et test manuel sur le Drive (`notebooks/01_data_preparation.ipynb`) |
| Alignement BIO pour l'entraînement | ✅ En place (`scripts/data/alignment.py`) |
| Détecteur à règles et détecteur combiné | ⏳ À faire |
| Modèle baseline | ⏳ À faire |
| Détecteur CamemBERT | ✅ En place (`src/models/camembert_detector.py`) |
| Code d'évaluation | ✅ En place (`scripts/evaluation/`) |
| Modèle principal | ✅ Entraîné et évalué (`notebooks/03_main_model.ipynb`) |
| Comparaison des deux modèles | ⏳ À faire |
| Application Streamlit | 🔧 Squelette en place |

### Résultats du modèle principal

| | Test (6 638 textes) | Test manuel (105 textes réalistes) |
|---|---|---|
| Précision | 0,963 | 0,849 |
| Rappel | 0,980 | 0,884 |
| F1 | **0,971** | **0,866** |
| Rappel de masquage (part des caractères personnels masqués) | 0,989 | 0,923 |

Vitesse sur CPU (Intel Core i5-8265U) : 148 ms par texte en moyenne, 1,6 s pour une page d'environ 500 mots.

Limite connue : le modèle manque la plupart des mots de passe choisis par un humain (`Abidjan2024!`), car ceux des données d'entraînement sont des suites aléatoires. Détail des scores dans [reports/main_model/](reports/main_model/).

Le planning et la répartition des tâches sont dans [docs/collaboration.md](docs/collaboration.md#2-répartition-des-tâches).

---

## Équipe

| Membre | Rôle |
|---|---|
| **Bachirou** | Préparation des données, modèle principal, évaluation |
| **Karamo** | Modèle baseline, détecteurs à règles et combiné, application web |

Projet de fin de module NLP, BDIA 3.

## Documentation

- [PRD](docs/PRD.md) : besoin, périmètre, exigences, critères de réussite, contrat d'interfaces.
- [Collaboration](docs/collaboration.md) ([PDF](docs/collaboration.pdf)) : répartition des tâches, état d'avancement, méthode de travail, propriété des fichiers.
- [Proposition initiale](docs/Proposition_projet_NLP_Filtre_local.pdf).

## Licence

Voir [LICENSE](LICENSE).
