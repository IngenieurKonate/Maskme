<div align="center">

<img src="https://capsule-render.vercel.app/api?type=rect&color=0C0D12&height=170&section=header&text=Demandez%20tout%20%C3%A0%20l%27IA.&fontSize=46&fontColor=F2F1EC&fontAlignY=40&desc=Ne%20lui%20confiez%20rien%20de%20vous.&descSize=22&descAlignY=68" width="100%" alt="Demandez tout à l'IA. Ne lui confiez rien de vous." />

<br/>
<br/>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/maskme_logotype_couleur-sur-encre.svg" />
  <img src="docs/assets/maskme_logotype_couleur-sur-papier.svg" width="360" alt="Maskme" />
</picture>

### Filtre local de données personnelles avant transmission à un LLM

<img src="https://readme-typing-svg.demolab.com?font=Martian+Mono&weight=500&size=20&pause=1400&color=6A5CFF&center=true&vCenter=true&width=720&lines=Kon%C3%A9+Moussa+%E2%86%92+%5BNOM_1%5D;moussa.kone%40mail.ci+%E2%86%92+%5BEMAIL_1%5D;%2B225+07+08+09+10+11+%E2%86%92+%5BTELEPHONE_1%5D;Le+texte+original+ne+quitte+jamais+votre+machine." alt="Exemples de masquage" />

<br/>

![Python](https://img.shields.io/badge/Python-3.10+-0C0D12?style=for-the-badge&logo=python&logoColor=F2F1EC)
![PyTorch](https://img.shields.io/badge/PyTorch-0C0D12?style=for-the-badge&logo=pytorch&logoColor=F2F1EC)
![Hugging Face](https://img.shields.io/badge/CamemBERT-Transformers-0C0D12?style=for-the-badge&logo=huggingface&logoColor=F2F1EC)
![FastAPI](https://img.shields.io/badge/FastAPI-0C0D12?style=for-the-badge&logo=fastapi&logoColor=F2F1EC)
![Google Colab](https://img.shields.io/badge/Colab-GPU-0C0D12?style=for-the-badge&logo=googlecolab&logoColor=F2F1EC)

<br/>

<a href="https://youtu.be/kdPAKauuWBc" title="Voir la vidéo de présentation de Maskme sur YouTube">
  <img src="docs/assets/maskme_video_miniature.png" width="720" alt="Vidéo de présentation de Maskme" />
</a>

<sub>▶ <a href="https://youtu.be/kdPAKauuWBc"><b>Voir la vidéo de présentation</b></a> · 1 min 52</sub>

<sub>🌐 <a href="https://maskme-452916329582.europe-west1.run.app/"><b>Essayer Maskme en ligne</b></a> · 🤗 <a href="https://huggingface.co/bachirou14/maskme-camembert-pii-fr"><b>Le modèle sur Hugging Face</b></a></sub>

</div>

---

## Le problème

On colle chaque jour dans ChatGPT, Claude ou Gemini des contrats, des courriels, des CV et des relevés bancaires. Ces textes contiennent des noms, des adresses, des numéros de téléphone, des IBAN et parfois des mots de passe. Une fois envoyés, ils quittent la machine de l'utilisateur et sont traités par un service externe sur lequel il n'a aucun contrôle.

Masquer ces données à la main est lent et on en oublie toujours. Les outils d'anonymisation existants sont surtout conçus pour l'anglais, ou fonctionnent dans le cloud, ce qui revient à confier les données à un autre service pour les protéger.

## La solution

**Maskme** analyse le texte **sur l'ordinateur de l'utilisateur**, repère les données personnelles et les remplace par des étiquettes numérotées avant tout envoi. Le LLM reçoit un texte qu'il comprend toujours, mais qui ne dit plus rien de la personne. Sa réponse est ensuite démasquée localement.

```diff
- Je soussigné Monsieur Koné Moussa, né le 03/07/2000, joignable au 07 08 09 10 11.
+ Je soussigné Monsieur [NOM_1], né le [DATE_NAISSANCE_1], joignable au [TELEPHONE_1].
```

La numérotation (`[NOM_1]`, `[NOM_2]`…) garde la cohérence du texte : une même valeur reçoit toujours la même étiquette, dans tout le texte et dans toute la conversation. C'est ce qui permet de rétablir les vraies valeurs dans la réponse du LLM.

---

## Comment ça marche

```mermaid
flowchart TB
    subgraph LOCAL["Sur votre ordinateur"]
        direction TB
        A([Texte original]) --> M[Modèle CamemBERT<br/>noms, adresses, dates…]
        A --> R[Règles<br/>IBAN, cartes, IP…]
        M --> F[Fusion<br/>la règle l'emporte]
        R --> F
        F --> K[Texte masqué<br/>NOM_1, EMAIL_1…]
        K --> P[Relecture<br/>par l'utilisateur]
        D[Démasquage<br/>de la réponse] --> Z([Réponse lisible])
    end

    P -- seul le texte masqué sort --> L[(LLM externe)]
    L -- réponse avec étiquettes --> D

    style LOCAL fill:none,stroke:#6A5CFF,stroke-width:2px,stroke-dasharray:6 4
    style A fill:#FFB21E,color:#0C0D12,stroke:#0C0D12
    style K fill:#6A5CFF,color:#F2F1EC,stroke:#0C0D12
    style L fill:#1B1D26,color:#F2F1EC,stroke:#5B6072
    style Z fill:#4A3CE0,color:#F2F1EC,stroke:#0C0D12
```

Deux détecteurs lisent le même texte original, en parallèle :

- **Le modèle** reconnaît ce qui dépend du contexte. Une date n'est une date de naissance que si la phrase le dit : « né le 03/07/2000 » oui, « réunion le 03/07/2000 » non. Aucune règle de format ne sait faire cette différence. Les données d'entraînement ont été nettoyées dans ce sens, pour que le modèle l'apprenne.
- **Les règles** reconnaissent ce qui suit un format fixe et vérifiable (IBAN, numéro de carte, adresse IP…). Une expression régulière y est plus fiable qu'un modèle, et ne coûte rien.

En cas de chevauchement, la règle l'emporte, car un format validé est plus sûr qu'une prédiction.

<details>
<summary><b>Les 13 catégories détectées</b></summary>

<br/>

| Détecteur | Catégories | Pourquoi ce détecteur |
|:---|:---|:---|
| **Modèle CamemBERT** | `NOM`, `EMAIL`, `TELEPHONE`, `ADRESSE`, `DATE_NAISSANCE`, `MOT_DE_PASSE` | Leur forme varie et le contexte décide (une date n'est une date de naissance que si la phrase le dit) |
| **Règles** | `IBAN`, `CARTE_BANCAIRE`, `IP`, `CLE_API`, `CRYPTO`, `PIN`, `PASSEPORT` | Format fixe, souvent avec un contrôle (modulo 97 pour l'IBAN, Luhn pour les cartes, mot-clé pour le PIN et le passeport) |
| **Renfort par règles** | `MOT_DE_PASSE`, `EMAIL` | Le modèle manque la plupart des mots de passe choisis par un humain et quelques e-mails |

Les étiquettes du modèle suivent le schéma **BIO** (`B-NOM` début d'entité, `I-NOM` suite, `O` hors entité), défini dans [`src/models/labels.py`](src/models/labels.py).

</details>

<details>
<summary><b>Le modèle : CamemBERT, baseline et modèle principal</b></summary>

<br/>

Le modèle repose sur [CamemBERT-base](https://huggingface.co/almanach/camembert-base), un encodeur de type RoBERTa pré-entraîné sur du français, auquel on ajoute une tête de classification de tokens. Deux variantes sont entraînées sur les mêmes données et évaluées avec le même code :

| Variante | Ce qui est entraîné | Rôle |
|:---|:---|:---|
| **Baseline** | La tête seule, l'encodeur est gelé | Mesurer ce que CamemBERT sait déjà sans adaptation |
| **Modèle principal** | L'encodeur et la tête (fine-tuning complet) | Le modèle livré dans l'application |

Hyperparamètres du modèle principal ([`configs/main_model.yaml`](configs/main_model.yaml)) : taux d'apprentissage 3e-5, lots de 16, 3 époques, échauffement sur 10 % des pas, graine 42. Les textes longs sont découpés en passages de 512 tokens qui se chevauchent de 128 tokens, pour qu'aucune entité ne soit coupée sans être vue entière dans un autre passage.

</details>

<details>
<summary><b>Les données</b></summary>

<br/>

- **[AI4Privacy pii-masking-200k](https://huggingface.co/datasets/ai4privacy/pii-masking-200k)**, partie française : 61 958 phrases synthétiques annotées.
- **[Gretel synthetic_pii_finance_multilingual](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual)**, partie française : 4 426 documents financiers.

Chaque source est nettoyée (étiquettes ramenées aux 6 catégories du modèle, entités adjacentes fusionnées, chevauchements résolus, doublons supprimés, dates de naissance sans contexte de naissance passées en `O`), découpée en train / validation / test (80 / 10 / 10), puis les deux sources sont réunies et mélangées.

Un **jeu de test manuel** de 105 textes réalistes, écrits à la main, complète l'évaluation. Les données synthétiques sont régulières ; ce jeu mesure ce que le modèle vaut sur des textes qui leur ressemblent moins. Vingt-neuf textes de plus, écrits après les règles des mots de passe et des e-mails, servent à mesurer ces deux règles.

Les données et les modèles entraînés restent sur un Google Drive partagé, jamais sur GitHub (voir [`data/indication.md`](data/indication.md)).

</details>

---

## Résultats

### Modèle principal

Mesures au niveau de l'**entité** : une détection n'est juste que si ses bornes et sa catégorie sont exactes.

<div align="center">

| | Test (6 638 textes) | Test manuel (105 textes réalistes) |
|:---|:---:|:---:|
| Précision | 0,963 | 0,849 |
| Rappel | 0,980 | 0,884 |
| **F1** | **0,971** | **0,866** |
| Rappel de masquage | 0,989 | 0,923 |

</div>

Le **rappel de masquage** est la part des caractères personnels effectivement masqués. C'est la mesure qui compte pour la confidentialité : une entité dont les bornes sont décalées d'un caractère compte comme une erreur pour le F1, mais la donnée est quand même cachée.

<details>
<summary><b>Détail par catégorie (test)</b></summary>

<br/>

| Catégorie | Précision | Rappel | F1 | Entités |
|:---|:---:|:---:|:---:|:---:|
| `NOM` | 0,964 | 0,983 | 0,973 | 3 049 |
| `EMAIL` | 0,986 | 0,988 | 0,987 | 574 |
| `TELEPHONE` | 0,978 | 0,990 | 0,984 | 411 |
| `ADRESSE` | 0,941 | 0,967 | 0,954 | 1 466 |
| `DATE_NAISSANCE` | 0,929 | 0,959 | 0,944 | 122 |
| `MOT_DE_PASSE` | 0,997 | 0,992 | 0,995 | 377 |

<img src="reports/figures/main_model_confusion_test.png" width="100%" alt="Matrice de confusion du modèle principal sur le test" />

Toutes les métriques sont dans [`reports/main_model/`](reports/main_model/), les figures dans [`reports/figures/`](reports/figures/).

</details>

### Baseline, modèle principal et système complet

F1 par entité. Le système complet (modèle principal + règles) est celui de l'application.

<div align="center">

| | Baseline | Modèle principal | Système complet |
|:---|:---:|:---:|:---:|
| Test, 6 catégories | 0,638 | 0,971 | 0,964 |
| Test manuel, 6 catégories | 0,322 | 0,866 | 0,944 |
| **Test manuel, 13 catégories** | | | **0,965** |
| Mots de passe et e-mails, textes écrits après les règles | | 0,389 | 0,981 |

</div>

Sur les 13 catégories du test manuel, le système complet masque **99,3 %** des caractères personnels. Le modèle seul manque la plupart des mots de passe choisis par un humain (`Abidjan2024!`), car ceux des données d'entraînement sont des suites aléatoires : avec les règles, le F1 des mots de passe passe de 0,429 à 1,000 sur le test manuel. Sur le test, le système perd un peu de F1 : Gretel n'annote qu'une des deux copies des e-mails écrits dans un lien `mailto:`, alors que les règles masquent les deux.

**Sur CPU**, sur une même machine (Intel Core i5-8265U, 4 threads), les deux modèles ont la même taille (440 Mo) et la même vitesse : environ 170 ms par texte, et 1,9 à 2,1 s pour une page d'environ 500 mots. Le détail est dans [`notebooks/04_comparaison.ipynb`](notebooks/04_comparaison.ipynb) et [`reports/comparaison/`](reports/comparaison/).

---

## L'application

Une application web qui tourne entièrement en local : un petit serveur **FastAPI**, qui n'écoute que `127.0.0.1`, et une page HTML, CSS et JavaScript ouverte dans le navigateur :

| Mode | Ce qu'il fait |
|:---|:---|
| **Document** | Coller un texte ou charger un `.txt` ou un `.pdf`, relire le texte masqué, l'exporter |
| **Conversation** | Discuter avec un LLM : chaque message est masqué avant l'envoi, chaque réponse est démasquée à l'arrivée |

Une **version en ligne** permet d'essayer Maskme sans rien installer : [maskme-452916329582.europe-west1.run.app](https://maskme-452916329582.europe-west1.run.app/). Elle tourne sur un serveur Google Cloud Run, donc le texte quitte la machine : elle sert à découvrir l'outil. Pour de vraies données personnelles, il faut utiliser la version locale.

Le modèle principal est aussi publié sur **Hugging Face** : [huggingface.co/bachirou14/maskme-camembert-pii-fr](https://huggingface.co/bachirou14/maskme-camembert-pii-fr).

---

## Installation

Prérequis : Python 3.10 ou plus récent. Pour utiliser les modèles entraînés, il faut aussi un accès au Drive partagé `Maskme` et [Google Drive pour ordinateur](https://www.google.com/drive/download/), qui monte le Drive comme un disque local.

```bash
git clone https://github.com/IngenieurKonate/Maskme.git
cd Maskme
python -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\Activate.ps1
pip install -r requirements_dev.txt
cp .env.example .env               # Windows : copy .env.example .env
```

Puis remplir `.env` :

| Variable | Rôle |
|:---|:---|
| `RACINE_DRIVE` | Chemin local du dossier `Maskme` sur le Drive, par exemple `G:/Mon Drive/Colab_projects/projet_nlp_bdia3/Maskme` |
| `LLM_API_KEY` | Clé API du LLM utilisé par le mode Conversation |
| `LLM_MODEL` | Nom du modèle LLM |
| `LLM_BASE_URL` | Adresse de l'API du LLM, au format OpenAI (par défaut Mistral : `https://api.mistral.ai/v1`) |

Le fichier `.env` est ignoré par Git : les clés ne quittent pas la machine.

## Utilisation

```bash
python -m src.app                             # lancer l'application (http://127.0.0.1:8000)
pytest                                        # lancer les tests (148)
python -m scripts.evaluation.run main_model   # évaluer un modèle : scores, vitesse, matrices de confusion (ou : baseline)
python -m scripts.models.rules.evaluate       # évaluer les règles et le système complet sur le test manuel
python scripts/sync_reports.py                # recopier les rapports du Drive dans reports/
```

Au démarrage, l'application charge le modèle principal depuis le Drive : comptez environ 25 secondes quand Google Drive a déjà le fichier sur le disque, plusieurs minutes sinon.

Les **données** se préparent avec [`notebooks/01_data_preparation.ipynb`](notebooks/01_data_preparation.ipynb), et la **comparaison** des modèles se refait avec [`notebooks/04_comparaison.ipynb`](notebooks/04_comparaison.ipynb), en local.

Pour **entraîner** un modèle, ouvrir [`notebooks/02_baseline_model.ipynb`](notebooks/02_baseline_model.ipynb) ou [`notebooks/03_main_model.ipynb`](notebooks/03_main_model.ipynb) avec un kernel Google Colab sur GPU. La procédure est détaillée dans [`docs/collaboration.md`](docs/collaboration.md#35-google-colab--entraîner-sur-gpu).

---

<details>
<summary><b>Structure du dépôt</b></summary>

<br/>

```
Maskme/
├── configs/              # hyperparamètres : baseline, modèle principal, évaluation
├── data/                 # vide sur GitHub : les données sont sur le Drive (voir data/indication.md)
├── deploiement/          # mise en ligne sur Cloud Run : image Docker, déploiement, réveil, coupure au budget
├── docs/
│   ├── PRD.md            # besoin, périmètre, exigences, contrat d'interfaces
│   ├── collaboration.*   # répartition des tâches et méthode de travail (md, tex, pdf)
│   ├── rapport/          # rapport final (PDF et sources LaTeX) et présentation de soutenance (PDF)
│   ├── assets/           # logos et miniature de la vidéo
│   ├── description-maskme.md  # présentation courte et non technique du projet, avec les liens
│   ├── huggingface/      # fiche du modèle publiée sur Hugging Face
│   └── Proposition_projet_NLP_Filtre_local.pdf
├── notebooks/            # 00 exploration → 01 préparation → 02 baseline → 03 modèle principal → 04 comparaison
├── reports/
│   ├── baseline_model/   # métriques et vitesse de la baseline
│   ├── main_model/       # métriques et vitesse du modèle principal
│   ├── comparaison/      # baseline / modèle principal, règles et système complet
│   └── figures/          # graphiques (PNG)
├── scripts/
│   ├── data/             # chargement, nettoyage, découpage, test manuel, exemples des règles, alignement BIO
│   ├── evaluation/       # métriques par entité, vitesse sur CPU, graphiques, évaluation complète (run.py)
│   ├── models/           # entraînement de la baseline et du modèle principal, évaluation des règles
│   └── sync_reports.py   # copie des rapports du Drive vers reports/
├── src/
│   ├── app/              # application web : serveur FastAPI et page HTML/CSS/JS
│   ├── models/           # étiquettes, interface Detector, détecteurs CamemBERT, à règles et combiné
│   ├── services/         # anonymisation, lecture de fichiers, chat avec le LLM
│   └── config.py         # chemins vers le Drive partagé
└── tests/                # tests automatiques (pytest)
```

Le code est séparé en deux mondes qui ne se mélangent pas : `scripts/` produit les données et les modèles, `src/` les utilise. Toute la logique de détection passe par une interface commune `Detector` ([`src/models/detector.py`](src/models/detector.py)), si bien que l'application ne sait pas si elle parle au modèle, aux règles ou aux deux.

</details>

<details>
<summary><b>État d'avancement</b></summary>

<br/>

| Élément | État |
|:---|:---|
| Exploration et préparation des données | ✅ Terminées |
| Alignement BIO, détecteur CamemBERT, code d'évaluation | ✅ Terminés |
| Modèle principal | ✅ Entraîné et évalué |
| Modèle baseline | ✅ Entraîné et évalué |
| Détecteur à règles et détecteur combiné | ✅ Terminés et évalués |
| Comparaison des modèles et du système complet | ✅ Terminée |
| Application web (FastAPI) | ✅ Fonctionnelle |
| Version en ligne (Cloud Run) | ✅ Déployée |
| Rapport final | ✅ Terminé |

</details>

## Documentation

- [**PRD**](docs/PRD.md) : besoin, périmètre, exigences, critères de réussite, contrat d'interfaces.
- [**Collaboration**](docs/collaboration.md) ([PDF](docs/collaboration.pdf)) : répartition des tâches, planning, méthode de travail.
- [**Rapport final**](docs/rapport/Rapport-Maskme.pdf) : le projet complet, de l'exploration des données à l'application.
- [**Présentation**](docs/rapport/Presentation-Maskme.pdf) : les slides de la soutenance.
- [**Description du projet**](docs/description-maskme.md) : le projet expliqué simplement, avec tous les liens.
- [**Proposition initiale**](docs/Proposition_projet_NLP_Filtre_local.pdf).

## Équipe

<div align="center">

**Sylla Karamo** · **Konate Bachirou**

Projet de fin de module NLP · BDIA 3 · Licence [MIT](LICENSE)

</div>

<img src="https://capsule-render.vercel.app/api?type=rect&color=0C0D12&height=60&section=footer" width="100%" alt="" />
