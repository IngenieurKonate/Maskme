---
language:
- fr
license: other
license_name: ai4privacy-license
license_link: https://huggingface.co/datasets/ai4privacy/pii-masking-200k/blob/main/license.md
library_name: transformers
pipeline_tag: token-classification
base_model: almanach/camembert-base
datasets:
- ai4privacy/pii-masking-200k
- gretelai/synthetic_pii_finance_multilingual
metrics:
- precision
- recall
- f1
tags:
- camembert
- token-classification
- ner
- pii
- privacy
- anonymization
- french
widget:
- text: "Je soussigné Monsieur Koné Moussa, né le 03/07/2000, joignable au 07 08 09 10 11."
  example_title: Identité
- text: "La réunion du 03/07/2000 est confirmée. Écrivez à awa.traore@mail.ci ou passez au 12 rue des Lilas, 75011 Paris."
  example_title: E-mail et adresse
---

# Maskme : détection de données personnelles en français

Maskme repère les données personnelles dans un texte français, pour les masquer avant d'envoyer le texte à un LLM. Le projet repose sur **deux détecteurs complémentaires** :

| Détecteur | Ce qu'il fait | Où le trouver |
|:---|:---|:---|
| **Le modèle** | Un [CamemBERT-base](https://huggingface.co/almanach/camembert-base) entièrement ré-entraîné (fine-tuning), qui détecte **6 catégories** grâce au contexte | Sur cette page |
| **Le détecteur heuristique** | Des règles (expressions régulières et contrôles de validité) qui ajoutent **7 catégories** à format fixe et renforcent les mots de passe et les e-mails | [`rules_detector.py`](https://github.com/IngenieurKonate/Maskme/blob/main/src/models/rules_detector.py) sur GitHub |

Ensemble, ils couvrent **13 catégories** et masquent **99,3 %** des caractères personnels de notre test manuel. Le modèle s'utilise seul, mais pour la meilleure protection, utilisez le [système complet](#système-complet--modèle-et-détecteur-heuristique).

```
             ┌─> Modèle CamemBERT (6 catégories) ───────────┐
Texte ───────┤                                              ├─> Fusion ─> 13 catégories
             └─> Détecteur heuristique (7 + 2 en renfort) ──┘
```

Les deux détecteurs lisent le même texte. S'ils se chevauchent, la règle l'emporte.

## Catégories détectées

| Catégorie | Modèle | Détecteur heuristique | Comment |
|:---|:---:|:---:|:---|
| `NOM` | ✅ | | Contexte |
| `TELEPHONE` | ✅ | | Contexte |
| `ADRESSE` | ✅ | | Contexte |
| `DATE_NAISSANCE` | ✅ | | Contexte : une date de réunion n'est pas détectée |
| `EMAIL` | ✅ | ✅ | Contexte et format |
| `MOT_DE_PASSE` | ✅ | ✅ | Contexte et règle dédiée |
| `IBAN` | | ✅ | Format et contrôle modulo 97 |
| `CARTE_BANCAIRE` | | ✅ | Format et clé de Luhn |
| `IP` | | ✅ | Format et validité de l'adresse |
| `CLE_API` | | ✅ | Format |
| `CRYPTO` | | ✅ | Format et somme de contrôle |
| `PIN` | | ✅ | Mot-clé à proximité |
| `PASSEPORT` | | ✅ | Mot-clé à proximité |

Les étiquettes du modèle suivent le schéma BIO : `B-NOM` pour le début d'une entité, `I-NOM` pour la suite, `O` pour le reste.

## Utilisation

### Modèle seul (6 catégories)

```bash
pip install transformers torch
```

```python
from transformers import pipeline

detecteur = pipeline(
    "token-classification",
    model="bachirou14/maskme-camembert-pii-fr",
    aggregation_strategy="simple",
    stride=128,  # découpe les textes de plus de 512 tokens en passages qui se chevauchent
)

texte = "Je soussigné Monsieur Koné Moussa, né le 03/07/2000, joignable au 07 08 09 10 11."
entites = detecteur(texte)

# On remplace en partant de la fin, pour ne pas décaler les positions
masque = texte
for e in sorted(entites, key=lambda e: e["start"], reverse=True):
    masque = masque[:e["start"]] + f"[{e['entity_group']}]" + masque[e["end"]:]

print(masque)
# Je soussigné Monsieur [NOM], né le [DATE_NAISSANCE], joignable au [TELEPHONE].
```

### Système complet : modèle et détecteur heuristique

Le détecteur heuristique est dans le dépôt GitHub de Maskme :

- [`rules_detector.py`](https://github.com/IngenieurKonate/Maskme/blob/main/src/models/rules_detector.py) : le détecteur heuristique ;
- [`camembert_detector.py`](https://github.com/IngenieurKonate/Maskme/blob/main/src/models/camembert_detector.py) : le modèle, avec ajustement des bords des entités ;
- [`combined_detector.py`](https://github.com/IngenieurKonate/Maskme/blob/main/src/models/combined_detector.py) : la fusion des deux.

```bash
git clone https://github.com/IngenieurKonate/Maskme.git
cd Maskme
pip install -r requirements.txt
```

Puis, depuis le dossier `Maskme` :

```python
from huggingface_hub import snapshot_download

from src.models.camembert_detector import CamembertDetector
from src.models.combined_detector import CombinedDetector
from src.models.rules_detector import RulesDetector

dossier = snapshot_download("bachirou14/maskme-camembert-pii-fr")
detecteur = CombinedDetector(model=CamembertDetector(dossier), rules=RulesDetector())

texte = "Koné Moussa, IBAN FR76 3000 6000 0112 3456 7890 189, mot de passe : Abidjan2024!"
for e in detecteur.detect(texte):
    print(e.label, ":", e.text)
# NOM : Koné Moussa
# IBAN : FR76 3000 6000 0112 3456 7890 189
# MOT_DE_PASSE : Abidjan2024!
```

## Résultats

Une détection est juste si ses bornes et sa catégorie sont exactes. Le **rappel de masquage** est la part des caractères personnels couverts par une détection, quelle que soit la catégorie.

### Modèle seul et système complet

| Jeu de test | Détecteur | Précision | Rappel | F1 | Rappel de masquage |
|:---|:---|:---:|:---:|:---:|:---:|
| Test manuel, **13 catégories** | **Système complet** | 0,948 | 0,982 | **0,965** | **0,993** |
| Test manuel, 6 catégories | Modèle seul | 0,849 | 0,884 | 0,866 | 0,923 |
| Test manuel, 6 catégories | Système complet | 0,920 | 0,968 | 0,944 | 0,985 |
| Test, 6 catégories | Modèle seul | 0,963 | 0,980 | 0,971 | 0,989 |
| Test, 6 catégories | Système complet | 0,949 | 0,979 | 0,964 | 0,990 |
| Mots de passe et e-mails | Modèle seul | 0,778 | 0,259 | 0,389 | 0,344 |
| Mots de passe et e-mails | Système complet | 1,000 | 0,963 | 0,981 | 0,978 |

- **Test** : 6 638 textes synthétiques, qui ressemblent aux données d'entraînement. Les 7 catégories des règles n'y sont pas évaluées. Le système complet y perd un peu de F1, car une des sources n'annote qu'une des deux copies des e-mails écrits dans un lien `mailto:`, alors que les règles masquent les deux.
- **Test manuel** : 105 textes écrits à la main, plus proches d'un usage réel.
- **Mots de passe et e-mails** : 29 textes écrits après les règles, pour les mesurer sur des exemples nouveaux.

### F1 par catégorie

| Catégorie | Modèle seul, test | Modèle seul, test manuel | Système complet, test manuel | Entités du test manuel |
|:---|:---:|:---:|:---:|:---:|
| `NOM` | 0,973 | 0,978 | 0,978 | 45 |
| `EMAIL` | 0,987 | 0,762 | 1,000 | 10 |
| `TELEPHONE` | 0,984 | 0,909 | 0,947 | 10 |
| `ADRESSE` | 0,954 | 0,640 | 0,667 | 10 |
| `DATE_NAISSANCE` | 0,944 | 1,000 | 1,000 | 10 |
| `MOT_DE_PASSE` | 0,995 | 0,429 | 1,000 | 10 |
| `IBAN` | | | 1,000 | 11 |
| `CARTE_BANCAIRE` | | | 0,952 | 10 |
| `IP` | | | 1,000 | 10 |
| `CLE_API` | | | 1,000 | 10 |
| `CRYPTO` | | | 1,000 | 10 |
| `PIN` | | | 1,000 | 10 |
| `PASSEPORT` | | | 1,000 | 10 |

Avec une dizaine d'entités par catégorie, une seule erreur change beaucoup le score : un F1 de 1,000 veut dire « aucune erreur sur ces exemples », pas « aucune erreur possible ».

Ces mesures utilisent les détecteurs du dépôt GitHub. Avec le `pipeline` seul, les bornes des entités peuvent être un peu différentes.

## Limites

- **Le modèle seul ne suffit pas pour tout masquer.** Il ne cherche pas les 7 catégories des règles et manque la plupart des mots de passe choisis par un humain (`Abidjan2024!`), car ceux des données d'entraînement sont des suites aléatoires. Le détecteur heuristique comble ces deux manques.
- **Adresses.** C'est la catégorie la plus faible sur le test manuel : les bornes sont souvent inexactes, même si 93,8 % des caractères sont masqués.
- **Villes et régions seules.** Elles ne sont pas considérées comme des adresses.
- **Français uniquement.** Le système n'a pas été évalué sur d'autres langues.
- **Aucune garantie d'anonymisation.** Des données peuvent être oubliées : relisez le texte masqué avant de le partager.

## Entraînement du modèle

Le détecteur heuristique n'a pas besoin d'entraînement : cette partie ne concerne que le modèle.

**Données**, toutes synthétiques, parties françaises seulement :

- [AI4Privacy pii-masking-200k](https://huggingface.co/datasets/ai4privacy/pii-masking-200k) : 61 958 phrases courtes, de domaines variés.
- [Gretel synthetic_pii_finance_multilingual](https://huggingface.co/datasets/gretelai/synthetic_pii_finance_multilingual) : 4 426 documents financiers.

Les étiquettes ont été ramenées aux 6 catégories, puis nettoyées. Chaque source est découpée en 80 % entraînement, 10 % validation et 10 % test.

| Réglage | Valeur |
|:---|:---|
| Taux d'apprentissage | 3e-5 |
| Taille des lots | 16 |
| Époques | 3 |
| Weight decay | 0,01 |
| Échauffement | 10 % des pas |
| Longueur maximale | 512 tokens, chevauchement de 128 |
| Graine | 42 |

Le code complet est sur [GitHub](https://github.com/IngenieurKonate/Maskme).

## Licence

Le modèle dépend de trois sources, chacune avec sa licence :

- CamemBERT-base : MIT.
- Gretel synthetic_pii_finance_multilingual : Apache 2.0.
- AI4Privacy pii-masking-200k : [licence propre à AI4Privacy](https://huggingface.co/datasets/ai4privacy/pii-masking-200k/blob/main/license.md). Elle est gratuite pour les particuliers, les organisations à but non lucratif et les entreprises de 3 personnes au plus. Les autres organisations doivent demander une licence, et la distribution de travaux dérivés est restreinte.

Lisez cette dernière licence avant d'utiliser ou de redistribuer le modèle. Le code de Maskme, y compris le détecteur heuristique, est sous licence MIT.

## Auteurs

**Sylla Karamo** et **Konate Bachirou**, projet de fin de module NLP, BDIA 3.
