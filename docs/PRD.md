# PRD : Maskme

**Filtre local de données personnelles avant transmission à un LLM**

| | |
|---|---|
| Équipe | Bachirou, Karamo |
| Durée | 2 semaines |
| Dépôt | https://github.com/IngenieurKonate/Maskme |
| Documents liés | [collaboration.md](collaboration.md), [Proposition_projet_NLP_Filtre_local.pdf](Proposition_projet_NLP_Filtre_local.pdf) |

---

## 1. Problème

Quand on envoie un document à un LLM externe (ChatGPT, Claude, Gemini...) pour le résumer ou le reformuler, on lui transmet souvent des données personnelles sans y faire attention : noms, e-mails, téléphones, adresses, dates de naissance. Ces données quittent l'ordinateur et peuvent être stockées chez le fournisseur. C'est un risque pour la confidentialité, et il est critique pour les banques, les centres de santé et les assurances.

Masquer ces données à la main prend du temps et entraîne des oublis.

## 2. Objectif

Masquer automatiquement et **localement** les données personnelles d'un texte français avant son envoi à un LLM externe, tout en conservant le contenu utile à la tâche.

```
Entrée  : Je soussigné Monsieur Koné Moussa, né le 03/07/2000.
Sortie  : Je soussigné Monsieur [NOM_1], né le [DATE_NAISSANCE_1].
```

Le texte original ne quitte jamais l'ordinateur. Seule la version masquée est envoyée au LLM.

## 3. Utilisateurs cibles

- Particuliers qui utilisent un assistant LLM avec des documents personnels.
- Organisations qui manipulent des données sensibles (banques, santé, assurances).

## 4. Périmètre

### Inclus

- Texte en **français**.
- **5 catégories** de données personnelles :

| Catégorie | Exemples |
|---|---|
| `NOM` | Koné Moussa, Marie-Claire Dupont |
| `EMAIL` | moussa.kone@gmail.com |
| `TELEPHONE` | 06 12 34 56 78, +225 07 08 09 10 11 |
| `ADRESSE` | 12 rue des Lilas, 75011 Paris |
| `DATE_NAISSANCE` | né le 03/07/2000 |

- Entrée : texte collé, fichier `.txt` ou fichier `.pdf` (PDF avec texte sélectionnable).
- Exécution du modèle en local, sur CPU.
- Application web Streamlit avec deux pages : **Masquage** et **Chat**.

### Exclu

- Autres langues que le français.
- Autres catégories (IBAN, numéro de sécurité sociale, plaque d'immatriculation...).
- Fichiers `.docx`, images et PDF scannés (pas d'OCR).
- Déploiement sur un serveur : l'application tourne sur l'ordinateur de l'utilisateur.

## 5. Exigences fonctionnelles

| ID | Exigence |
|---|---|
| F1 | Détecter les entités des 5 catégories et renvoyer leurs positions exactes dans le texte original. |
| F2 | Remplacer chaque entité par une étiquette numérotée : `[NOM_1]`, `[NOM_2]`, `[EMAIL_1]`... Une même valeur garde le même numéro dans tout le texte. |
| F3 | Conserver localement la table de correspondance étiquette ↔ valeur originale. |
| F4 | Traiter les textes longs avec un découpage en passages qui se chevauchent, sans perte ni doublon d'entités. |
| F5 | **Page Masquage** : coller un texte ou charger un `.txt` / `.pdf`, afficher le texte masqué et les entités détectées, puis copier ou télécharger le résultat. |
| F6 | **Page Chat** : chaque message est masqué localement avant l'envoi au LLM. La numérotation reste cohérente sur toute la conversation. |
| F7 | **Démasquage** : la réponse du LLM est affichée avec les vraies valeurs, remplacées localement à partir de la table de correspondance. |
| F8 | Le LLM utilisé par le chat est configurable via `.env` (`LLM_API_KEY`, `LLM_MODEL`). |

## 6. Exigences non fonctionnelles

| ID | Exigence |
|---|---|
| NF1 | **Confidentialité** : le texte original et la table de correspondance ne sont jamais envoyés à l'extérieur. |
| NF2 | **Exécution locale sur CPU** : aucun GPU nécessaire pour utiliser l'application. |
| NF3 | **Latence** : mesurée et documentée sur la machine locale. Objectif : moins de 2 secondes pour un texte d'une page. |
| NF4 | **Rappel en priorité** : une donnée personnelle oubliée coûte plus cher qu'un masquage en trop. |
| NF5 | **Reproductibilité** : hyperparamètres dans `configs/`, graine aléatoire fixée, splits identiques pour les deux modèles. |

## 7. Solution technique

### 7.1 Pipeline

```
Texte original (local)
   │
   ▼
Tokenizer CamemBERT (positions conservées, découpage en passages de 512 tokens avec chevauchement)
   │
   ▼
Encodeur CamemBERT + tête de classification (étiquettes BIO par token)
   │
   ▼
Regroupement des tokens en entités, fusion des doublons entre passages
   │
   ▼
Remplacement par les étiquettes numérotées + aperçu local
   │
   ▼
Export du texte masqué ou envoi au LLM externe, puis démasquage de la réponse
```

### 7.2 Deux modèles comparés

Les deux modèles partent de **CamemBERT-base** (`almanach/camembert-base`, environ 110 millions de paramètres) avec une tête de classification de tokens. Ils utilisent les mêmes données, les mêmes étiquettes et les mêmes splits. Seule change la partie qui apprend :

| | Baseline | Modèle principal |
|---|---|---|
| Encodeur CamemBERT | **gelé** (non entraîné) | **entraîné** |
| Tête de classification | entraînée | entraînée |
| Responsable | Karamo | Bachirou |

La comparaison mesure ce qu'apporte le fine-tuning complet de l'encodeur.

### 7.3 Données

| Dataset | Contenu utilisé |
|---|---|
| [AI4Privacy pii-masking-200k](https://huggingface.co/datasets/ai4privacy/pii-masking-200k) | Exemples en français, catégories utiles au projet |
| [Gretel synthetic_pii_finance_multilingual](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual) | Environ 4 400 documents financiers en français |

Les étiquettes des deux datasets sont ramenées aux 5 catégories du projet. Les autres types de données deviennent `O` (aucune entité). La table de correspondance est détaillée dans la [section 12.1](#121-étiquettes).

Un petit **jeu de test manuel** de textes réalistes (noms africains et français, formats de téléphone variés) complète l'évaluation, car les deux datasets sont synthétiques.

### 7.4 Environnement

- **Entraînement** : Google Colab avec GPU T4, notebooks lancés depuis VS Code avec un kernel Colab.
- **Stockage** des données et des modèles : Google Drive partagé.
- **Code** : GitHub.
- **Inférence et application** : ordinateur local, CPU.

## 8. Critères de réussite

| Critère | Mesure |
|---|---|
| Qualité de détection | Précision, rappel et F1 par entité (correspondance exacte), globaux et par catégorie, sur le split de test et le test manuel |
| Apport du fine-tuning | F1 et rappel du modèle principal supérieurs à ceux de la baseline |
| Rappel du modèle principal | Objectif : au moins 0,90 en global sur le split de test |
| Performance CPU | Latence moyenne et p95, débit, mémoire et taille du modèle, mesurés sur la même machine pour les deux modèles |
| Application | Les deux pages fonctionnent de bout en bout, et le LLM ne reçoit jamais de donnée personnelle détectée |

## 9. Livrables

1. Datasets préparés et splits sur le Drive.
2. Deux modèles entraînés sur le Drive (`models/baseline/`, `models/main_model/`).
3. Notebooks `00` à `04` exécutés : exploration, préparation, baseline, modèle principal, comparaison.
4. Rapports de métriques et figures dans `reports/`.
5. Application Streamlit fonctionnelle (Masquage + Chat).
6. Tests unitaires dans `tests/`.
7. Documentation : `README.md`, `docs/PRD.md`, `docs/collaboration.md`.
8. Rapport complet du projet
9. Présentation Canva

## 10. État d'avancement

### Fait

- Proposition du projet validée.
- Structure du dépôt en place : `src/`, `scripts/`, `notebooks/`, `configs/`, `tests/`, `reports/`.
- Drive partagé organisé : `data/raw`, `data/clean`, `data/splits`, `models/pretrained/camembert-base`, `models/baseline`, `models/main_model`, `reports/baseline_model`, `reports/comparaison`, `reports/figures`, `reports/main_model`.
- Méthode de travail VS Code + Colab + Drive + GitHub définie.

### En place dans le code

- `src/models/labels.py` : les 5 catégories et les étiquettes BIO.
- `src/models/detector.py` : l'interface commune `Detector.detect(text)` et la classe `Entity`.
- `src/config.py` : accès aux dossiers du Drive via `RACINE_DRIVE`.
- Notebooks `00` à `04` avec la cellule de configuration local / Colab.
- Squelette de l'application Streamlit (`src/app/`).
- Dépendances (`requirements.txt`, `requirements_dev.txt`) et `pyproject.toml`.

### À faire

Le détail des tâches, des responsables et du planning se trouve dans [collaboration.md](collaboration.md#2-répartition-des-tâches).

## 11. Risques

| Risque | Impact | Réponse |
|---|---|---|
| Données synthétiques éloignées des vrais documents | Mauvaise détection en conditions réelles | Jeu de test manuel réaliste |
| Confusion entre date de naissance et autres dates | Faux positifs ou oublis sur `DATE_NAISSANCE` | Garder les autres dates en `O` pour apprendre la distinction par le contexte |
| Lenteur sur CPU | Application peu utilisable | Mesure de latence, découpage en passages, réglage du nombre de threads |
| Quotas Colab (GPU limité) | Entraînement interrompu | Sauvegarde de checkpoints sur le Drive, entraînements courts |
| Délai de 2 semaines | Fonctionnalités incomplètes | Travail en parallèle grâce au contrat d'interfaces, application développée avec un détecteur provisoire |

---

## 12. Contrat d'interfaces

Ce contrat fixe tout ce qui est partagé entre les deux membres. Le code de chacun doit le respecter exactement.

**Fichiers du contrat** : `src/models/labels.py`, `src/models/detector.py`, `src/config.py`, `scripts/data/alignment.py`, `src/models/camembert_detector.py`, `scripts/evaluation/`. Ils ne sont modifiés qu'après accord des deux membres, via une Pull Request relue par l'autre.

### 12.1 Étiquettes

Défini dans [`src/models/labels.py`](../src/models/labels.py) :

```python
CATEGORIES = ["NOM", "EMAIL", "TELEPHONE", "ADRESSE", "DATE_NAISSANCE"]
LABELS = ["O", "B-NOM", "I-NOM", "B-EMAIL", "I-EMAIL", ...]   # 11 étiquettes BIO
LABEL2ID, ID2LABEL                                            # correspondances étiquette <-> indice
```

Les deux modèles utilisent **exactement** ces listes, dans cet ordre.

**Conversion des datasets sources** (provisoire : confirmée par Bachirou dans `notebooks/00_data_exploration.ipynb`, puis reportée ici) :

| Catégorie | AI4Privacy | Gretel |
|---|---|---|
| `NOM` | `FIRSTNAME`, `MIDDLENAME`, `LASTNAME` | `name`, `first_name`, `last_name` |
| `EMAIL` | `EMAIL` | `email` |
| `TELEPHONE` | `PHONENUMBER` | `phone_number` |
| `ADRESSE` | `STREET`, `BUILDINGNUMBER`, `SECONDARYADDRESS`, `ZIPCODE`, `CITY`, `STATE`, `COUNTY` | `street_address`, `address` |
| `DATE_NAISSANCE` | `DOB` | `date_of_birth` |
| `O` | toutes les autres étiquettes, y compris `DATE` | toutes les autres étiquettes, y compris `date` |

**Règles de conversion**

- Des entités de même catégorie séparées uniquement par des espaces ou une virgule sont fusionnées en une seule : `Moussa` + `Koné` donnent un seul `NOM`, `12 rue des Lilas` + `75011` + `Paris` donnent une seule `ADRESSE`.
- Une ville, une région ou un département isolé (pas collé à d'autres éléments d'adresse) devient `O`.
- Les dates qui ne sont pas des dates de naissance restent `O` : le modèle doit apprendre la différence grâce au contexte.

### 12.2 Format des données

Tous les fichiers de `data/clean/` et `data/splits/` utilisent le même format **JSONL**, avec un exemple par ligne :

```json
{
  "id": "ai4privacy_000123",
  "source": "ai4privacy",
  "text": "Je soussigné Monsieur Koné Moussa, né le 03/07/2000.",
  "entities": [
    {"start": 22, "end": 33, "label": "NOM"},
    {"start": 41, "end": 51, "label": "DATE_NAISSANCE"}
  ]
}
```

| Champ | Règle |
|---|---|
| `id` | Unique, préfixé par la source |
| `source` | `ai4privacy`, `gretel` ou `manuel` |
| `entities` | Triées par `start`, sans chevauchement, `label` pris dans `CATEGORIES` |
| `start`, `end` | Positions en caractères : `text[start:end]` est exactement la valeur de l'entité |

**Splits** : `train.jsonl`, `validation.jsonl` et `test.jsonl` (80 / 10 / 10, graine 42, stratifiés par source), plus `test_manuel.jsonl`. Le split `test` et le test manuel ne servent **qu'à l'évaluation finale**, jamais au réglage.

(explication: Graine 42 : le découpage est aléatoire, mais avec une graine fixe. Relancer le script donne exactement le même découpage.
Stratifiés par source : chaque fichier garde la même proportion d'AI4Privacy et de Gretel.)

**Alignement pour l'entraînement** (`scripts/data/alignment.py`) :

```python
def encode_example(example: dict, tokenizer, max_length: int = 512, stride: int = 128) -> list[dict]:
    """Retourne un ou plusieurs passages {input_ids, attention_mask, labels}."""
```

- Le premier sous-token d'une entité reçoit `B-`, les suivants `I-`.
- Les tokens spéciaux (`<s>`, `</s>`, padding) reçoivent `-100` et sont ignorés par la perte.
- Les textes plus longs que `max_length` sont découpés en passages qui se chevauchent de `stride` tokens.

Baseline et modèle principal utilisent tous les deux cette fonction.

### 12.3 Format des modèles

Les deux modèles sont des `AutoModelForTokenClassification` construits sur `almanach/camembert-base`, avec `num_labels=len(LABELS)`, `id2label=ID2LABEL` et `label2id=LABEL2ID`.

Le code charge CamemBERT-base directement depuis Hugging Face avec le nom `almanach/camembert-base`, pour rester utilisable sans accès à notre Drive. Une copie de sauvegarde se trouve sur le Drive dans `models/pretrained/camembert-base/`, mais le code ne l'utilise pas.

| | Baseline | Modèle principal |
|---|---|---|
| Paramètres entraînés | Tête uniquement (`requires_grad=False` sur `model.roberta`) | Tous |
| Sauvegarde | `models/baseline/final/` | `models/main_model/final/` |

La sauvegarde se fait avec `model.save_pretrained(...)` **et** `tokenizer.save_pretrained(...)` dans le même dossier. Les deux modèles ont donc le même format, et le même code peut les charger.

### 12.4 Interface de détection

Défini dans [`src/models/detector.py`](../src/models/detector.py) :

```python
@dataclass(frozen=True)
class Entity:
    start: int      # position du premier caractère
    end: int        # position qui suit le dernier caractère
    label: str      # une catégorie de CATEGORIES
    text: str       # text[start:end]
    score: float    # confiance entre 0 et 1

class Detector(ABC):
    def detect(self, text: str) -> list[Entity]:
        """Entités triées par position, sans chevauchement."""
```

**Implémentation commune** (`src/models/camembert_detector.py`, B8) :

```python
detector = CamembertDetector(model_dir=get_models_dir() / "main_model" / "final")
entities = detector.detect("Je soussigné Monsieur Koné Moussa, né le 03/07/2000.")
```

Elle charge n'importe lequel des deux modèles et s'exécute sur CPU. Elle prend en charge :

- le découpage en passages de 512 tokens avec un chevauchement de 128 ;
- le regroupement des tokens `B-` / `I-` en entités, avec leurs positions grâce aux offsets du tokenizer ;
- l'extension de chaque entité aux limites du mot ;
- la fusion des entités en double venant des passages qui se chevauchent ;
- un `score` égal à la probabilité moyenne des tokens de l'entité.

L'application et l'évaluation n'utilisent **que** `detect()`. Elles ne dépendent jamais du modèle utilisé.

### 12.5 Évaluation

**Métriques** (`scripts/evaluation/metrics.py`) :

```python
def evaluate_detector(detector: Detector, examples: list[dict]) -> dict:
    """Précision, rappel et F1 par entité, globaux et par catégorie."""
```

Une entité est correcte si `start`, `end` et `label` correspondent exactement à l'annotation. Résultat sauvegardé en JSON :

```json
{
  "model": "main_model",
  "split": "test",
  "global": {"precision": 0.0, "recall": 0.0, "f1": 0.0},
  "per_category": {
    "NOM": {"precision": 0.0, "recall": 0.0, "f1": 0.0, "support": 0}
  }
}
```

**Performances CPU** (`scripts/evaluation/cpu_performance.py`) :

```python
def measure_cpu_performance(detector: Detector, texts: list[str]) -> dict:
    """Latence moyenne et p95 (ms), débit (textes/s), mémoire max (Mo), taille du modèle (Mo)."""
```

Les paramètres de mesure (nombre de textes, échauffement, nombre de threads) sont dans `configs/evaluation.yaml`.

**Fichiers produits** (versionnés sur GitHub) :

```
reports/baseline_model/   metrics_test.json, metrics_test_manuel.json, cpu_performance.json
reports/main_model/       metrics_test.json, metrics_test_manuel.json, cpu_performance.json
reports/comparaison/      tableaux de comparaison
reports/figures/          graphiques (PNG)
```

Chacun peut mesurer les performances CPU sur sa machine pendant le développement. Les chiffres **finaux** de la comparaison sont mesurés sur une seule et même machine dans `notebooks/04_comparaison.ipynb`.

### 12.6 Services de l'application

**Anonymisation** (`src/services/anonymisation_service.py`) :

```python
@dataclass
class AnonymisationSession:
    mapping: dict[str, str]     # "[NOM_1]" -> "Koné Moussa"
    counters: dict[str, int]    # "NOM" -> 1

def anonymise(text: str, entities: list[Entity],
              session: AnonymisationSession | None = None) -> tuple[str, AnonymisationSession]:
    """Remplace chaque entité par son étiquette numérotée."""

def deanonymise(text: str, session: AnonymisationSession) -> str:
    """Remet les valeurs originales à la place des étiquettes."""
```

- Une même valeur (sans tenir compte des majuscules ni des espaces en trop) reçoit toujours la même étiquette.
- Dans la page Chat, une seule session est conservée pendant toute la conversation (`st.session_state`), ce qui garde la numérotation cohérente d'un message à l'autre.
- La session reste en mémoire locale et n'est jamais envoyée au LLM.

**Lecture de fichiers** (`src/services/file_reader_service.py`) :

```python
def read_file(filename: str, content: bytes) -> str:
    """Texte d'un fichier .txt (UTF-8, sinon latin-1) ou .pdf (pypdf)."""
```

Elle lève une erreur explicite si l'extension n'est pas prise en charge, ou si le PDF ne contient pas de texte (PDF scanné).

**Chat** (`src/services/chat_service.py`) :

```python
def send_message(messages: list[dict[str, str]]) -> str:
    """Envoie l'historique masqué au LLM et retourne sa réponse.
    messages : [{"role": "user" | "assistant", "content": "..."}]"""
```

- La configuration est lue dans `.env` : `LLM_API_KEY`, `LLM_MODEL`.
- Le service ne reçoit **que des textes déjà masqués**. L'historique envoyé au LLM contient les versions masquées des messages et des réponses.

**Flux de la page Chat**

```
message utilisateur ─▶ detect() ─▶ anonymise() ─▶ send_message() ─▶ réponse masquée ─▶ deanonymise() ─▶ affichage
                                                    (seul échange
                                                     avec l'extérieur)
```

### 12.7 Configurations

| Fichier | Responsable | Contenu |
|---|---|---|
| `configs/main_model.yaml` | Bachirou | `model_name`, `max_length`, `stride`, `learning_rate`, `batch_size`, `epochs`, `weight_decay`, `warmup_ratio`, `seed` |
| `configs/baseline_model.yaml` | Karamo | Mêmes clés, plus `freeze_encoder: true` (taux d'apprentissage plus élevé, car seule la tête apprend) |
| `configs/evaluation.yaml` | Bachirou | Splits évalués, paramètres de mesure CPU |

`max_length`, `stride` et `seed` doivent avoir la même valeur dans les deux configs de modèle.
