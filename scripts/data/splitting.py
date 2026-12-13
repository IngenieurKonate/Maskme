"""Découpage en train / validation / test (tâche B3).

Règles (docs/PRD.md, section 12.2) :
- chaque source est découpée séparément en 80 / 10 / 10 avec la graine 42 ;
- les parties de même nom sont ensuite réunies, puis mélangées avec la même graine ;
- un texte reste entier dans un seul split : ses passages ne sont jamais séparés.
"""

import random

SPLITS = ("train", "validation", "test")


def split_source(examples: list[dict], ratios: tuple[float, float, float] = (0.8, 0.1, 0.1),
                 seed: int = 42) -> dict[str, list[dict]]:
    """Découpe les exemples d'une seule source."""
    assert abs(sum(ratios) - 1) < 1e-9, "les proportions doivent faire 1"
    melanges = sorted(examples, key=lambda e: e["id"])  # ordre de départ fixe
    random.Random(seed).shuffle(melanges)
    n_train = round(len(melanges) * ratios[0])
    n_validation = round(len(melanges) * ratios[1])
    return {
        "train": melanges[:n_train],
        "validation": melanges[n_train:n_train + n_validation],
        "test": melanges[n_train + n_validation:],
    }


def make_splits(examples_by_source: dict[str, list[dict]],
                ratios: tuple[float, float, float] = (0.8, 0.1, 0.1),
                seed: int = 42) -> dict[str, list[dict]]:
    """Découpe chaque source séparément, puis réunit et mélange les parties de même nom."""
    splits = {name: [] for name in SPLITS}
    for source in sorted(examples_by_source):
        for name, part in split_source(examples_by_source[source], ratios, seed).items():
            splits[name].extend(part)
    for name in SPLITS:
        random.Random(seed).shuffle(splits[name])
    return splits
