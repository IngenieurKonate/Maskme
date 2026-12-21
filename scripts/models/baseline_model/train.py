"""Entraînement de la baseline : CamemBERT gelé, seule la tête apprend (tâche K5).

Réglages dans configs/baseline_model.yaml, modèle écrit dans models/baseline/ sur le Drive.
On reprend les fonctions de main_model/train.py pour entraîner les deux modèles de la même
façon, à part le gel.

Lancé depuis notebooks/02_baseline_model.ipynb sur Colab, ou en ligne de commande :
    python -m scripts.models.baseline_model.train               # entraînement complet
    python -m scripts.models.baseline_model.train --limit 2000  # essai court, rien sur le Drive
"""

import argparse
import tempfile
from pathlib import Path

import numpy as np
from transformers import (
    AutoModelForTokenClassification,
    AutoTokenizer,
    DataCollatorForTokenClassification,
    Trainer,
    set_seed,
)
from transformers.trainer_utils import get_last_checkpoint

from scripts.data.loader import read_jsonl
from scripts.evaluation.metrics import save_json
from scripts.models.main_model.train import (
    check_same_config,
    compute_metrics,
    data_fingerprint,
    keep_best_label,
    make_dataset,
    make_training_arguments,
)
from scripts.models.main_model.train import load_config as _load_yaml
from src.config import get_data_dir, get_models_dir, get_reports_dir
from src.models.labels import ID2LABEL, LABEL2ID, LABELS

CONFIG = Path(__file__).resolve().parents[3] / "configs" / "baseline_model.yaml"


def load_config(path: str | Path = CONFIG) -> dict:
    """Lit les réglages de la baseline."""
    return _load_yaml(path)


def freeze_encoder(model) -> None:
    """Bloque les poids de l'encodeur (model.roberta). Seule la tête (model.classifier) reste à entraîner."""
    for parametre in model.roberta.parameters():
        parametre.requires_grad = False


def count_parameters(model) -> dict:
    """Nombre de poids entraînés et nombre total."""
    return {
        "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "total": sum(p.numel() for p in model.parameters()),
    }


def train(config: dict, splits_dir: Path, output_dir: Path, limit: int | None = None) -> dict:
    """Entraîne la tête, garde la meilleure époque dans output_dir/final et retourne l'historique.

    Reprend depuis output_dir/checkpoints si la config et les données n'ont pas changé.
    limit ne garde que les premiers textes, pour un essai.
    """
    output_dir = Path(output_dir)
    checkpoints_dir = output_dir / "checkpoints"
    config = {**config, "data_fingerprint": data_fingerprint(splits_dir)}
    if limit:
        config["limit"] = limit
    check_same_config(config, checkpoints_dir)
    set_seed(config["seed"])

    tokenizer = AutoTokenizer.from_pretrained(config["model_name"])
    textes_train = read_jsonl(Path(splits_dir) / "train.jsonl")
    textes_validation = read_jsonl(Path(splits_dir) / "validation.jsonl")
    if limit:
        textes_train, textes_validation = textes_train[:limit], textes_validation[:max(1, limit // 5)]
    train_dataset = make_dataset(textes_train, tokenizer, config)
    validation_dataset = make_dataset(textes_validation, tokenizer, config)
    print(f"Passages : {len(train_dataset)} train, {len(validation_dataset)} validation")

    model = AutoModelForTokenClassification.from_pretrained(
        config["model_name"], num_labels=len(LABELS), id2label=ID2LABEL, label2id=LABEL2ID,
    )
    # On gèle avant de créer le Trainer, comme ça l'optimiseur ne voit que la tête
    if config["freeze_encoder"]:
        freeze_encoder(model)
    parametres = count_parameters(model)
    print(f"Poids entraînés : {parametres['trainable']:,} sur {parametres['total']:,}")

    trainer = Trainer(
        model=model,
        args=make_training_arguments(config, checkpoints_dir, len(train_dataset)),
        train_dataset=train_dataset,
        eval_dataset=validation_dataset,
        data_collator=DataCollatorForTokenClassification(tokenizer),
        compute_metrics=compute_metrics,
        preprocess_logits_for_metrics=keep_best_label,
    )
    dernier = get_last_checkpoint(str(checkpoints_dir))
    if dernier:
        print("Reprise depuis", dernier)
    resultat = trainer.train(resume_from_checkpoint=dernier)

    # Modèle complet (encodeur + tête), même format que le modèle principal
    trainer.save_model(str(output_dir / "final"))
    tokenizer.save_pretrained(str(output_dir / "final"))

    historique = trainer.state.log_history
    epoques = [ligne for ligne in historique if "eval_f1" in ligne]
    return {
        "config": config,
        "parameters": parametres,
        "num_passages": {"train": len(train_dataset), "validation": len(validation_dataset)},
        "duration_s": round(resultat.metrics["train_runtime"], 1),
        "resumed": dernier is not None,  # la durée ne couvre alors que la dernière reprise
        "best_epoch": round(max(epoques, key=lambda ligne: ligne["eval_f1"])["epoch"]),
        "best_f1": round(float(np.max([ligne["eval_f1"] for ligne in epoques])), 4),
        "validation": epoques,
        "loss": [
            {"epoch": ligne["epoch"], "loss": ligne["loss"]} for ligne in historique if "loss" in ligne
        ],
    }


def run(limit: int | None = None) -> dict:
    """Entraîne avec la config du projet. Un essai (limit) écrit dans un dossier temporaire."""
    config = load_config()
    splits_dir = get_data_dir() / "splits"
    if limit:
        with tempfile.TemporaryDirectory() as dossier:
            return train({**config, "epochs": 1}, splits_dir, Path(dossier), limit=limit)
    historique = train(config, splits_dir, get_models_dir() / "baseline")
    save_json(historique, get_reports_dir() / "baseline_model" / "training_history.json")
    return historique


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Entraîne la baseline (encodeur gelé).")
    parser.add_argument("--limit", type=int, help="nombre de textes pour un essai court")
    bilan = run(parser.parse_args().limit)
    print(f"Meilleure époque : {bilan['best_epoch']}, F1 validation : {bilan['best_f1']}")
