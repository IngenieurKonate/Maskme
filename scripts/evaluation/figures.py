"""Graphiques communs aux deux modèles : courbes d'entraînement et matrice de confusion.

Les fonctions retournent une figure matplotlib, à enregistrer avec save_figure().
Utilisées par les notebooks 02 et 03, pour que les deux modèles aient les mêmes graphiques.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter
from tqdm.auto import tqdm

from src.models.detector import Detector
from src.models.labels import CATEGORIES

BLEU, ORANGE, VERT = "#257de0", "#f47230", "#00b894"  # lisibles aussi pour les daltoniens
ENCRE, ENCRE_CLAIRE, GRILLE = "#191919", "#666666", "#e6e6e6"
BLEUS = LinearSegmentedColormap.from_list("bleus", ["#ffffff", "#cce3fd", "#519ced", "#0e3d7e"])

OUBLIEE = "Oubliée"
RIEN = "Rien à masquer"


def _style(ax, titre: str, epoques: list[float]) -> None:
    ax.set_title(titre, loc="left", color=ENCRE, fontsize=11)
    ax.set_xticks(epoques)
    ax.set_xticklabels([f"{e:g}" for e in epoques])
    ax.grid(axis="y", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRILLE)
    ax.tick_params(colors=ENCRE_CLAIRE, length=0)


def plot_training(history: dict) -> Figure:
    """Perte (échelle logarithmique) et scores de validation, époque par époque."""
    suivi = pd.DataFrame(history["validation"])
    perte = pd.DataFrame(history["loss"])
    epoques = suivi["epoch"].tolist()
    fig, (gauche, droite) = plt.subplots(1, 2, figsize=(13, 4.5))

    gauche.plot(perte["epoch"], perte["loss"], color=BLEU, linewidth=2, label="Entraînement")
    gauche.plot(epoques, suivi["eval_loss"], color=ORANGE, linewidth=2, marker="o", markersize=8,
                label="Validation")
    gauche.set_yscale("log")
    _style(gauche, "Perte (échelle logarithmique)", epoques)
    gauche.set_xlabel("Époque", color=ENCRE_CLAIRE)
    gauche.legend(frameon=False)

    for nom, colonne, couleur in [("Rappel", "eval_recall", ORANGE), ("F1", "eval_f1", BLEU),
                                  ("Précision", "eval_precision", VERT)]:
        valeurs = suivi[colonne]
        droite.plot(epoques, valeurs, color=couleur, linewidth=2, marker="o", markersize=8,
                    label=f"{nom} (dernière époque : {valeurs.iloc[-1]:.3f})")
    _style(droite, "Scores sur la validation (seqeval)", epoques)
    droite.set_xlabel("Époque", color=ENCRE_CLAIRE)
    droite.legend(frameon=False)
    fig.tight_layout()
    return fig


def plot_f1_per_category(history: dict) -> Figure:
    """Un petit graphique par catégorie, tous à la même échelle."""
    suivi = pd.DataFrame(history["validation"])
    epoques = suivi["epoch"].tolist()
    scores = {c: suivi[f"eval_f1_{c}"] for c in CATEGORIES if f"eval_f1_{c}" in suivi}
    bas = max(0.0, min(v.min() for v in scores.values()) - 0.08)
    fig, axes = plt.subplots(2, 3, figsize=(13, 6), sharex=True, sharey=True)
    for ax in axes.flat[len(scores):]:
        ax.set_visible(False)
    for ax, (categorie, valeurs) in zip(axes.flat, scores.items(), strict=False):
        ax.plot(epoques, valeurs, color=BLEU, linewidth=2, marker="o", markersize=8)
        for epoque, valeur in zip(epoques, valeurs, strict=True):
            ax.annotate(f"{valeur:.3f}", (epoque, valeur), xytext=(0, -17), ha="center",
                        textcoords="offset points", color=ENCRE, fontsize=9)
        _style(ax, categorie, epoques)
        ax.set_ylim(bas, 1.02)
        ax.margins(x=0.12)
    for ax in axes[-1]:
        ax.set_xlabel("Époque", color=ENCRE_CLAIRE)
    fig.suptitle("F1 par catégorie sur la validation (seqeval)", x=0.01, ha="left", color=ENCRE)
    fig.tight_layout()
    return fig


def confusion_counts(detector: Detector, examples: list[dict], progress: bool = False) -> pd.DataFrame:
    """Compte ce que devient chaque entité annotée (lignes) dans les prédictions (colonnes).

    Une entité annotée est associée à la détection qui la recouvre le plus, même si la limite
    n'est pas exacte : la matrice montre les erreurs de catégorie, pas celles de limite.
    Colonne « Oubliée » : aucune détection. Ligne « Rien à masquer » : détection sans annotation.
    """
    compte = pd.DataFrame(0, index=[*CATEGORIES, RIEN], columns=[*CATEGORIES, OUBLIEE])
    for example in tqdm(examples, desc="Confusion", disable=not progress):
        detections = [d for d in detector.detect(example["text"]) if d.label in CATEGORIES]
        annotees = [e for e in example["entities"] if e["label"] in CATEGORIES]
        for e in annotees:
            communs = [(min(d.end, e["end"]) - max(d.start, e["start"]), d.label) for d in detections]
            taille, label = max(communs, default=(0, OUBLIEE))
            compte.loc[e["label"], label if taille > 0 else OUBLIEE] += 1
        for d in detections:
            if not any(d.start < e["end"] and e["start"] < d.end for e in annotees):
                compte.loc[RIEN, d.label] += 1
    return compte


def plot_confusion(counts: pd.DataFrame) -> Figure:
    """Matrice de confusion : pourcentage par ligne (couleur) et nombre d'entités."""
    parts = counts.div(counts.sum(axis=1).replace(0, 1), axis=0)
    parts.loc[RIEN] = 0.0  # ces détections n'ont pas de total de référence : nombre seul
    fig, ax = plt.subplots(figsize=(11, 6.5))
    image = ax.imshow(parts, cmap=BLEUS, vmin=0, vmax=1, aspect="auto")
    for i, ligne in enumerate(counts.index):
        for j, colonne in enumerate(counts.columns):
            if (ligne, colonne) == (RIEN, OUBLIEE):
                continue  # case sans signification
            nombre, part = counts.iloc[i, j], parts.iloc[i, j]
            if ligne == RIEN:
                texte = f"{nombre} en trop" if nombre else "0"
            else:
                texte = f"{part:.1%}\n({nombre})" if nombre else "0"
            ax.text(j, i, texte, ha="center", va="center", fontsize=9,
                    color="white" if part > 0.75 else ENCRE if nombre else ENCRE_CLAIRE)
    ax.set_xticks(range(len(counts.columns)), counts.columns, rotation=25, ha="right")
    ax.set_yticks(range(len(counts.index)), counts.index)
    ax.set_xticks([x - 0.5 for x in range(1, len(counts.columns))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(counts.index))], minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0, colors=ENCRE)
    ax.spines[:].set_visible(False)
    ax.set_xlabel("Catégorie trouvée par le modèle", color=ENCRE_CLAIRE)
    ax.set_ylabel("Catégorie annotée", color=ENCRE_CLAIRE)
    ax.set_title("Matrice de confusion des entités (pourcentage par ligne)", loc="left", color=ENCRE)
    fig.colorbar(image, ax=ax, format=PercentFormatter(1), pad=0.02).outline.set_visible(False)
    fig.tight_layout()
    return fig


def save_figure(fig: Figure, path: str | Path) -> None:
    """Enregistre la figure en PNG et crée le dossier si besoin."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, facecolor="white", bbox_inches="tight")
    print("Figure enregistrée :", path)
