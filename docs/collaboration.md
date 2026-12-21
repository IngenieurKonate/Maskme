# Collaboration : Maskme

Ce document organise le travail entre Bachirou et Karamo : qui fait quoi, et comment on travaille ensemble.

Le besoin et le périmètre du projet sont décrits dans [PRD.md](PRD.md). Le contrat d'interfaces, que le code de chacun doit respecter, se trouve dans [PRD.md, section 12](PRD.md#12-contrat-dinterfaces).

**Sommaire**

1. [Équipe](#1-équipe)
2. [Répartition des tâches](#2-répartition-des-tâches)
3. [Méthode de travail](#3-méthode-de-travail)

---

## 1. Équipe

| Membre | Responsabilités | Branches |
|---|---|---|
| **Bachirou** | Préparation des données, modèle principal, métriques et performances CPU du modèle principal, code d'évaluation commun, détecteur CamemBERT | `feature/data-preparation`, `feature/main-model` |
| **Karamo** | Modèle baseline, métriques et performances CPU de la baseline, détecteur à règles et détecteur combiné, application web (services + interface FastAPI), choix du LLM | `feature/baseline_model`, `feature/app` |

---

## 2. Répartition des tâches

### 2.1 Bachirou

| ID | Tâche | Fichiers | Branche |
|---|---|---|---|
| B0 | Explorer les datasets (structure, étiquettes, longueur des textes, petites expériences) et fixer la conversion des étiquettes de la section [12.1 du PRD](PRD.md#121-étiquettes) | `notebooks/00_data_exploration.ipynb` | `feature/data-preparation` |
| B1 | Télécharger les datasets bruts vers `data/raw/` du Drive | `scripts/data/loader.py` | `feature/data-preparation` |
| B2 | Filtrer le français, convertir les étiquettes vers les 6 catégories du modèle, fusionner les entités adjacentes, résoudre les chevauchements, supprimer les doublons (voir [PRD 12.1](PRD.md#121-étiquettes)) | `scripts/data/cleaning.py` | `feature/data-preparation` |
| B3 | Découper chaque dataset en train / validation / test (80 / 10 / 10, graine 42), réunir et mélanger, puis écrire les splits sur le Drive | `scripts/data/splitting.py` | `feature/data-preparation` |
| B4 | Convertir les entités (positions en caractères) en étiquettes BIO par token pour l'entraînement | `scripts/data/alignment.py` | `feature/data-preparation` |
| B5 | Rédiger le jeu de test manuel (environ 100 textes réalistes, au moins 10 entités pour chacune des 13 catégories, y compris les 7 à règles) | `scripts/data/manual_test.py`, `data/splits/test_manuel.jsonl` (Drive) | `feature/data-preparation` |
| B6 | Notebook de préparation : exécution de B1 à B5, statistiques par catégorie sur les splits | `notebooks/01_data_preparation.ipynb` | `feature/data-preparation` |
| B7 | Code d'évaluation commun : métriques par entité et performances CPU | `scripts/evaluation/metrics.py`, `scripts/evaluation/cpu_performance.py`, `scripts/evaluation/figures.py`, `scripts/evaluation/run.py`, `configs/evaluation.yaml` | `feature/main-model` |
| B8 | Détecteur CamemBERT commun aux deux modèles (passages avec chevauchement, regroupement, fusion) | `src/models/camembert_detector.py` | `feature/main-model` |
| B9 | Entraînement du modèle principal (fine-tuning complet) | `scripts/models/main_model/train.py`, `configs/main_model.yaml`, `notebooks/03_main_model.ipynb` | `feature/main-model` |
| B10 | Métriques et performances CPU du modèle principal | `reports/main_model/` | `feature/main-model` |
| B11 | Tests unitaires de ses modules | `tests/test_data.py`, `tests/test_detector.py`, `tests/test_evaluation.py`, `tests/test_main_model.py` | branche concernée |

### 2.2 Karamo

| ID | Tâche | Fichiers | Branche |
|---|---|---|---|
| K1 | Service d'anonymisation : masquage numéroté et démasquage (voir [PRD 12.6](PRD.md#126-services-de-lapplication)) | `src/services/anonymisation_service.py` | `feature/app` |
| K2 | Lecture des fichiers `.txt` et `.pdf` | `src/services/file_reader_service.py` | `feature/app` |
| K3 | Choix du LLM, service d'envoi des messages, ajout du client dans `requirements.txt` | `src/services/chat_service.py` | `feature/app` |
| K4 | Détecteur à règles `RulesDetector` (7 catégories + 2 : mots de passe et e-mails, voir [PRD 12.4](PRD.md#124-interface-de-détection)), puis page Masquage et page Chat, d'abord avec ce seul détecteur | `src/models/rules_detector.py`, `src/app/server.py`, `src/app/static/` | `feature/app` |
| K5 | Entraînement de la baseline (encodeur gelé, tête entraînée) | `scripts/models/baseline_model/train.py`, `configs/baseline_model.yaml`, `notebooks/02_baseline_model.ipynb` | `feature/baseline_model` |
| K6 | Métriques et performances CPU de la baseline | `reports/baseline_model/` | `feature/baseline_model` |
| K7 | Détecteur combiné `CombinedDetector` (modèle + règles, la règle l'emporte en cas de chevauchement), branché dans l'application. Évaluation des règles sur le test manuel et de nouveaux exemples | `src/models/combined_detector.py`, `src/app/`, `reports/comparaison/metrics_rules_test_manuel.json` | `feature/app` |
| K8 | Tests unitaires de ses modules | `tests/test_anonymisation_service.py`, `tests/test_file_reader_service.py`, `tests/test_chat_service.py`, `tests/test_baseline_model.py`, `tests/test_rules_detector.py`, `tests/test_combined_detector.py` | branche concernée |

### 2.3 Tâches communes

| ID | Tâche | Fichiers |
|---|---|---|
| C1 | Comparaison des deux modèles : métriques par catégorie, erreurs typiques, performances CPU mesurées **sur la même machine** | `notebooks/04_comparaison.ipynb`, `reports/comparaison/`, `reports/figures/` |
| C2 | Relecture des Pull Requests de l'autre | GitHub |
| C3 | Finalisation du README, démonstration de bout en bout | `README.md` |

### 2.4 Planning et jalons

```
              Semaine 1                              Semaine 2
        J1   J2   J3   J4   J5   J6   J7   J8   J9   J10  J11  J12  J13  J14
Bach.   [ B0 à B6 : données ]
                       [ B7, B8 : éval + détecteur ]
                                 [ B9, B10 : modèle principal      ]
Kara.   [ K1 à K4 : services + application  ]
                       [ K5, K6 : baseline               ]
                                                    [ K7 ]
Tous                                                          [ C1, C3     ]
                  M1             M2             M3        M4             M5
```

| Jalon | Jour | Condition | Ce que ça débloque |
|---|---|---|---|
| **M1** | J3 | Splits sur le Drive, `feature/data-preparation` fusionnée dans `main` | Karamo peut entraîner la baseline |
| **M2** | J6 | `CamembertDetector` et le code d'évaluation fusionnés dans `main` | Évaluation des deux modèles, intégration dans l'application |
| **M3** | J9 | Deux modèles entraînés sur le Drive, métriques dans `reports/` | Comparaison |
| **M4** | J11 | Application fonctionnelle avec le vrai détecteur | Démonstration |
| **M5** | J14 | Comparaison terminée, toutes les branches fusionnées, README final | Rendu |

**Dépendances à surveiller** : la baseline attend M1, et l'intégration de l'application attend M2. En attendant, Karamo avance sur les services et l'application avec le détecteur à règles. Le contrat d'interfaces ([PRD, section 12](PRD.md#12-contrat-dinterfaces)) garantit que le passage au vrai détecteur ne change rien d'autre.

### 2.5 État d'avancement

| Tâche | État |
|---|---|
| B0 à B6 : données | **Terminé.** Splits sur le Drive : `train.jsonl` (53 107 textes), `validation.jsonl` (6 639), `test.jsonl` (6 638), `test_manuel.jsonl` (105) |
| B4 : alignement BIO | **Terminé** : `scripts/data/alignment.py`, utilisable pour l'entraînement |
| M1 | **Atteint** |
| B7, B8 : évaluation et détecteur CamemBERT | **Terminé** |
| M2 | **Atteint** |
| B9, B10 : modèle principal | **Terminé** : F1 de 0,971 sur le test et de 0,866 sur le test manuel, rapports dans `reports/main_model/` |
| B11 : tests de Bachirou | **Terminé** |
| K1 à K8, C1 à C3 | À faire |

**Pour démarrer la baseline (K5)** :

```python
from scripts.data.alignment import encode_examples
from scripts.data.loader import read_jsonl

train = read_jsonl(get_data_dir() / "splits" / "train.jsonl")
passages = encode_examples(train, tokenizer, max_length=512, stride=128)
# padding lot par lot : DataCollatorForTokenClassification
```

Le modèle se construit avec `num_labels=len(LABELS)`, `id2label=ID2LABEL` et `label2id=LABEL2ID` (`src/models/labels.py`, 13 étiquettes BIO). Le split `test` et le test manuel ne servent qu'à l'évaluation finale.

---

## 3. Méthode de travail

### 3.1 Vue d'ensemble

```
 ┌──────────────────┐                  ┌──────────────┐                  ┌──────────────────┐
 │   PC Bachirou    │ ◀──────────────▶ │    GitHub    │ ◀──────────────▶ │    PC Karamo     │
 │     VS Code      │   push / pull    │     code     │   push / pull    │     VS Code      │
 └────────┬─────────┘                  └──────────────┘                  └────────┬─────────┘
          │ kernel Colab                                                          │ kernel Colab
          ▼                                                                       ▼
 ┌──────────────────┐                                                    ┌──────────────────┐
 │   Colab GPU T4   │                                                    │   Colab GPU T4   │
 └────────┬─────────┘                                                    └────────┬─────────┘
          │ drive.mount                                                           │ drive.mount
          │                   ┌──────────────────────────────┐                    │
          └─────────────────▶ │     Google Drive partagé     │ ◀──────────────────┘
                              │   data/  models/  reports/   │
                              └──────────────────────────────┘
```

| Espace | Rôle | Contenu |
|---|---|---|
| **Ordinateur local** | Développement, application, mesures CPU | Le dépôt cloné, le fichier `.env` |
| **GitHub** | Code partagé et historique | Code, notebooks, configs, docs, petits rapports (JSON, PNG) |
| **Google Drive** | Stockage des fichiers lourds | Datasets, splits, modèles, checkpoints, prédictions |
| **Google Colab** | Calcul GPU | Rien n'y est stocké durablement |

**Règle d'or** : aucun fichier lourd sur GitHub, aucun code sur le Drive.

### 3.2 Installation (à faire une fois)

**Drive (Karamo uniquement)**

1. Dans Google Drive (web), créer les dossiers `Mon Drive/Colab_projects/projet_nlp_bdia3/`.
2. Sur le dossier partagé `Maskme`, choisir **Organiser > Ajouter un raccourci** et le placer dans `projet_nlp_bdia3/`.

Le chemin Colab est alors le même pour les deux membres : `/content/drive/MyDrive/Colab_projects/projet_nlp_bdia3/Maskme`. Les notebooks fonctionnent sans modification.

**Dépôt local**

```powershell
git clone https://github.com/IngenieurKonate/Maskme.git
cd Maskme
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements_dev.txt
copy .env.example .env
```

Puis remplir `.env` avec son propre chemin local vers le dossier Drive, par exemple :

```
RACINE_DRIVE=G:/Mon Drive/Colab_projects/projet_nlp_bdia3/Maskme
```

**Se placer sur sa branche** : juste après le clonage, on est sur `main`. Chacun passe sur sa branche et y récupère le contenu de `main` :

```powershell
git switch feature/baseline_model   # Karamo : puis la même chose pour feature/app
git merge origin/main
git push
```

Ce `git push` est indispensable : Colab clone la branche depuis GitHub, pas depuis l'ordinateur.

**VS Code** : installer les extensions **Python**, **Jupyter** et **Google Colab**.

### 3.3 GitHub : branches et Pull Requests

```
feature/data-preparation   ●──●──●──┐
                                    │ PR (M1)
main  ──────────────────────────────●───────────●──────────────●────▶
                                                ▲              ▲
feature/main-model                 ●──●──●──●───┘ PR (M2)      │
                                                               │ PR
feature/baseline_model, feature/app   ●──●──●──●──●──●──●──●───┘
```

- `main` contient uniquement du code relu et fonctionnel. **On ne pousse jamais directement sur `main`.**
- Chaque membre travaille sur ses deux branches :

| Branche | Responsable | Contenu |
|---|---|---|
| `feature/data-preparation` | Bachirou | B0 à B6 |
| `feature/main-model` | Bachirou | B7 à B10 |
| `feature/baseline_model` | Karamo | K5, K6 |
| `feature/app` | Karamo | K1 à K4, K7 |

**Cycle de travail**

```powershell
git switch feature/app             # se placer sur sa branche
git pull                           # récupérer son propre travail
git merge origin/main              # intégrer ce que l'autre a fusionné (après un git fetch)
# ... travailler ...
git add <fichiers>
git commit -m "feat(app): page de masquage avec aperçu des entités"
git push
```

Quand une tâche est terminée : ouvrir une **Pull Request vers `main`**, l'autre membre relit, puis on fusionne.

**Ordre de fusion** : `feature/data-preparation` (M1), puis `feature/main-model` pour le détecteur et l'évaluation (M2), puis `feature/baseline_model` et `feature/app`. Après chaque fusion, chacun fait `git fetch` puis `git merge origin/main` sur sa branche.


**Notebooks** : chaque notebook n'est modifié que par son responsable. Avant de committer, effacer les sorties lourdes (gros tableaux, logs d'entraînement). Les graphiques utiles sont sauvegardés dans `reports/figures/`.

### 3.4 Google Drive : organisation

**Accès en local** : installer [Google Drive pour ordinateur](https://www.google.com/drive/download/) et se connecter avec son compte Google. Le Drive apparaît alors comme un disque de l'ordinateur (par exemple `G:`), et les fichiers du projet sont accessibles directement depuis VS Code.

```
Maskme/
├── data/
│   ├── raw/            # datasets bruts (ai4privacy_pii_masking_200k/, gretel_synthetic_pii_finance/)
│   ├── clean/          # ai4privacy.jsonl, gretel.jsonl (format commun)
│   └── splits/         # train.jsonl, validation.jsonl, test.jsonl, test_manuel.jsonl
├── models/
│   ├── pretrained/
│   │   └── camembert-base/  # copie de sauvegarde (le code charge almanach/camembert-base depuis Hugging Face)
│   ├── baseline/
│   │   ├── checkpoints/
│   │   └── final/      # modèle retenu, chargé par l'application
│   └── main_model/
│       ├── checkpoints/
│       └── final/
└── reports/            # même structure que reports/ dans le dépôt local
    ├── baseline_model/ # métriques et performances CPU de la baseline
    ├── comparaison/    # tableaux de comparaison
    ├── figures/        # graphiques (PNG)
    └── main_model/     # métriques et performances CPU du modèle principal
```

**Règles**

- Le code accède au Drive **uniquement** via `src/config.py` (`get_data_dir()`, `get_models_dir()`, `get_reports_dir()`). Aucun chemin écrit en dur.
- `data/` est écrit par Bachirou uniquement. Karamo le lit.
- Chacun n'écrit que dans le dossier de son modèle : `models/baseline/` pour Karamo, `models/main_model/` pour Bachirou.
- Les rapports sont toujours écrits sur le Drive via `get_reports_dir()`, sur Colab comme en local. Personne n'écrit directement dans le `reports/` du dépôt.
- Quand des résultats sont finaux, on les recopie dans le dépôt avant de committer, en local (pas sur Colab) : `python scripts/sync_reports.py`. Le script copie les fichiers `.json`, `.png` et `.csv` des quatre sous-dossiers.
- Un split publié n'est plus modifié. S'il faut le refaire, on prévient l'autre et les deux modèles sont réentraînés.

### 3.5 Google Colab : entraîner sur GPU

Le notebook est ouvert dans VS Code mais s'exécute sur une machine Google. Cette machine ne voit pas les fichiers locaux : elle récupère le code depuis GitHub et les données depuis le Drive.

1. **Pousser le code** sur sa branche (`git push`). Colab exécute la version de GitHub, pas la version locale.
2. Ouvrir le notebook dans VS Code, puis **Select Kernel > Colab > New Colab Server > GPU (T4)**.
3. Exécuter la **cellule de configuration** : elle monte le Drive (autoriser l'accès), clone la branche indiquée dans `BRANCH` et installe les dépendances.
4. Vérifier la cellule GPU : `GPU disponible : True`.
5. Lancer l'entraînement. Les checkpoints et le modèle final sont écrits sur le Drive.
6. Après une modification du code : `git push`, puis réexécuter la cellule de configuration (elle fait un `git pull`).

**Bonnes pratiques Colab** : sauvegarder un checkpoint à chaque époque sur le Drive (une session peut être coupée), et arrêter le runtime après usage pour préserver le quota GPU.

### 3.6 Propriété des fichiers

Chaque fichier a un responsable. On ne modifie que ses propres fichiers. Pour un changement dans un fichier de l'autre, on lui demande.

**Bachirou**

| Dépôt GitHub | Drive |
|---|---|
| `scripts/data/` (`loader.py`, `cleaning.py`, `splitting.py`, `manual_test.py`) | `data/` (raw, clean, splits, test manuel) |
| `scripts/models/main_model/` | `models/main_model/` |
| `configs/main_model.yaml`, `configs/evaluation.yaml` | `reports/main_model/` |
| `notebooks/00_data_exploration.ipynb`, `01_data_preparation.ipynb`, `03_main_model.ipynb` | |
| `tests/test_data.py`, `test_detector.py`, `test_evaluation.py`, `test_main_model.py` | |
| `reports/main_model/` | |

**Karamo**

| Dépôt GitHub | Drive |
|---|---|
| `src/app/` (serveur FastAPI, page web) | `models/baseline/` |
| `src/models/rules_detector.py`, `src/models/combined_detector.py` | |
| `src/services/` (anonymisation, lecture de fichiers, chat) | `reports/baseline_model/` |
| `scripts/models/baseline_model/` | |
| `configs/baseline_model.yaml` | |
| `notebooks/02_baseline_model.ipynb` | |
| `tests/test_anonymisation_service.py`, `test_file_reader_service.py`, `test_chat_service.py`, `test_baseline_model.py`, `test_rules_detector.py`, `test_combined_detector.py` | |
| `reports/baseline_model/` | |

**Communs**

**Fichiers du contrat** : `src/models/labels.py`, `src/models/detector.py`, `src/config.py`, `scripts/data/alignment.py`, `src/models/camembert_detector.py`, `scripts/evaluation/`. Ils ne sont modifiés qu'après accord des deux membres, via une Pull Request relue par l'autre. `alignment.py`, `camembert_detector.py` et `scripts/evaluation/` sont rédigés une première fois par Bachirou (B4, B7, B8), puis suivent cette règle.

**Autres fichiers communs**, modifiables par les deux membres, chacun prévenant l'autre :

| Dépôt GitHub | Drive |
|---|---|
| `notebooks/04_comparaison.ipynb` | `reports/comparaison/` |
| `reports/comparaison/`, `reports/figures/` | `reports/figures/` |
| `README.md`, `docs/` (PRD, collaboration) | |
| `requirements.txt`, `requirements_dev.txt`, `pyproject.toml` | |
| `.env.example`, `.gitignore`, `scripts/sync_reports.py` | |

Le fichier `.env` est personnel : chacun a le sien, et il n'est jamais versionné.

---

## Note du 17/12/2026

**Détecteur à règles**

- Ajouter les **mots de passe** (mots-clés : « mot de passe », « mdp », « password »).
- Ajouter les **adresses e-mail**.
- Raison : le modèle manque la plupart des mots de passe réalistes et quelques e-mails.
- Total détecté par des règles : **7 catégories + 2, soit 9** : `IBAN`, `CARTE_BANCAIRE`, `IP`, `CLE_API`, `CRYPTO`, `PIN`, `PASSEPORT`, + `MOT_DE_PASSE` et `EMAIL`. Le modèle continue aussi à détecter ces deux dernières.
- Écrire de nouveaux exemples de test pour ces deux règles.

**Baseline**

- Garder `max_length` 512, `stride` 128 et `seed` 42.
- S'inspirer de `scripts/models/main_model/train.py` pour l'entraînement, en gelant l'encodeur.
- Évaluer avec `python -m scripts.evaluation.run baseline`.
- Utiliser `scripts/evaluation/figures.py` pour avoir les mêmes graphiques.

**Évaluation**

- Nouvelle métrique : le **rappel de masquage** (part des données personnelles vraiment masquées).
- Scores ajoutés par source (AI4Privacy et Gretel).
