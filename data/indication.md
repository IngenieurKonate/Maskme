# Emplacement des données

Les données ne sont **pas stockées sur GitHub**. Elles se trouvent sur le Drive partagé, dans le dossier `Maskme/data/` :

| Dossier | Contenu |
|---|---|
| `data/raw/` | Datasets bruts téléchargés (AI4Privacy, Gretel) |
| `data/clean/` | Données filtrées en français, étiquettes unifiées |
| `data/splits/` | Découpage train / validation / test commun aux deux modèles |

Le code accède à ces données via la variable `RACINE_DRIVE` définie dans le fichier `.env` (voir `.env.example`) et la fonction `get_data_dir()` de `src/config.py`.

Les sous-dossiers locaux `raw/`, `clean/` et `splits/` existent uniquement pour garder la même structure que le Drive. Leur contenu est ignoré par Git.
