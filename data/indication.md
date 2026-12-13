# Emplacement des données

Les données ne sont **pas stockées sur GitHub**. Elles se trouvent sur le Drive partagé, dans le dossier `Maskme/data/` :

| Dossier | Contenu |
|---|---|
| `data/raw/` | Datasets bruts téléchargés : `ai4privacy_pii_masking_200k/`, `gretel_synthetic_pii_finance/` |
| `data/clean/` | `ai4privacy.jsonl`, `gretel.jsonl` : données nettoyées au format commun, avant découpage |
| `data/splits/` | `train.jsonl`, `validation.jsonl`, `test.jsonl` (communs aux deux modèles) et `test_manuel.jsonl` |

**Pour entraîner un modèle, on utilise uniquement `data/splits/`.** Les fichiers sont produits par `notebooks/01_data_preparation.ipynb` ; leur format est décrit dans `docs/PRD.md`, section 12.2.

Le code accède à ces données via la variable `RACINE_DRIVE` définie dans le fichier `.env` (voir `.env.example`) et la fonction `get_data_dir()` de `src/config.py`.

Les sous-dossiers locaux `raw/`, `clean/` et `splits/` existent uniquement pour garder la même structure que le Drive. Leur contenu est ignoré par Git.
