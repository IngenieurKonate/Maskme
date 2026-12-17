"""Entraînement du modèle principal : fine-tuning complet de CamemBERT (tâche B9).

Hyperparamètres lus dans configs/main_model.yaml. Checkpoints et modèle final
écrits sur le Drive dans models/main_model/ (voir docs/PRD.md, section 12.3).

Lancé depuis notebooks/03_main_model.ipynb sur Colab (GPU), ou en ligne de commande :
    python -m scripts.models.main_model.train               # entraînement complet
    python -m scripts.models.main_model.train --limit 2000  # essai court, rien sur le Drive
"""

import argparse
import hashlib
import math
import tempfile
from pathlib import Path

import numpy as np
import torch
import yaml
from datasets import Dataset
from seqeval.metrics import classification_report
from transformers import (
    AutoModelForTokenClassification,
    AutoTokenizer,
    DataCollatorForTokenClassification,
    Trainer,
    TrainingArguments,
    set_seed,
)
from transformers.trainer_utils import get_last_checkpoint

from scripts.data.alignment import IGNORE, encode_examples
from scripts.data.loader import read_jsonl
from scripts.evaluation.metrics import save_json
from src.config import get_data_dir, get_models_dir, get_reports_dir
from src.models.labels import CATEGORIES, ID2LABEL, LABEL2ID, LABELS

CONFIG = Path(__file__).resolve().parents[3] / "configs" / "main_model.yaml"


def load_config(path: str | Path = CONFIG) -> dict:
    """Lit les hyperparamètres."""
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def compute_metrics(eval_pred) -> dict:
    """Précision, rappel et F1 par entité avec seqeval, sur les étiquettes BIO.

    Sert à suivre l'entraînement. Les scores finaux viennent de scripts/evaluation/metrics.py.
    """
    predictions, labels = eval_pred
    attendues, predites = [], []
    for ligne_predite, ligne_attendue in zip(predictions, labels, strict=True):
        garder = ligne_attendue != IGNORE  # tokens spéciaux et padding exclus
        attendues.append([ID2LABEL[int(x)] for x in ligne_attendue[garder]])
        predites.append([ID2LABEL[int(x)] for x in ligne_predite[garder]])
    rapport = classification_report(attendues, predites, output_dict=True, zero_division=0)
    total = rapport["micro avg"]
    scores = {"precision": total["precision"], "recall": total["recall"], "f1": total["f1-score"]}
    for categorie in CATEGORIES:
        if categorie in rapport:
            scores[f"f1_{categorie}"] = rapport[categorie]["f1-score"]
    return {nom: float(valeur) for nom, valeur in scores.items()}


def keep_best_label(logits, labels):
    """Garde seulement l'étiquette la plus probable : évite de stocker 13 nombres par token."""
    return (logits[0] if isinstance(logits, tuple) else logits).argmax(dim=-1)


def make_dataset(examples: list[dict], tokenizer, config: dict) -> Dataset:
    """Encode les textes en passages étiquetés, avec leur longueur pour les regrouper."""
    passages = encode_examples(examples, tokenizer, config["max_length"], config["stride"])
    return Dataset.from_list([
        {"input_ids": p["input_ids"], "attention_mask": p["attention_mask"], "labels": p["labels"],
         "length": len(p["input_ids"])}
        for p in passages
    ])


def make_training_arguments(config: dict, checkpoints_dir: Path, nb_passages: int) -> TrainingArguments:
    """Traduit la config en options pour le Trainer."""
    nb_corrections = math.ceil(nb_passages / config["batch_size"]) * config["epochs"]
    # Regrouper les passages de longueur proche : l'option a changé de nom dans transformers 5
    if "train_sampling_strategy" in TrainingArguments.__dataclass_fields__:
        regroupement = {"train_sampling_strategy": "group_by_length"}
    else:
        regroupement = {"group_by_length": True}
    return TrainingArguments(
        output_dir=str(checkpoints_dir),
        learning_rate=float(config["learning_rate"]),
        per_device_train_batch_size=config["batch_size"],
        per_device_eval_batch_size=config["batch_size"] * 2,
        num_train_epochs=config["epochs"],
        weight_decay=config["weight_decay"],
        warmup_steps=round(nb_corrections * config["warmup_ratio"]),
        seed=config["seed"],
        fp16=torch.cuda.is_available(),
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=2,  # la meilleure époque et la dernière
        load_best_model_at_end=True,
        metric_for_best_model="f1",
        greater_is_better=True,
        logging_steps=max(1, min(100, nb_corrections // 20)),
        report_to="none",
        **regroupement,
    )


def data_fingerprint(splits_dir: Path) -> str:
    """Empreinte des données d'entraînement : elle change si un seul caractère change."""
    empreinte = hashlib.sha256()
    for nom in ("train", "validation"):
        empreinte.update((Path(splits_dir) / f"{nom}.jsonl").read_bytes())
    return empreinte.hexdigest()[:12]


def check_same_config(config: dict, checkpoints_dir: Path) -> None:
    """Refuse de reprendre des checkpoints créés avec d'autres réglages ou d'autres données."""
    trace = checkpoints_dir / "config.yaml"
    if trace.is_file() and load_config(trace) != config:
        raise ValueError(
            f"Les checkpoints de {checkpoints_dir} viennent d'une autre configuration "
            "ou d'autres données. "
            "Supprimer ce dossier (ou le renommer) avant de relancer l'entraînement."
        )
    checkpoints_dir.mkdir(parents=True, exist_ok=True)
    trace.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")


def train(config: dict, splits_dir: Path, output_dir: Path, limit: int | None = None) -> dict:
    """Entraîne le modèle, garde la meilleure époque dans output_dir/final et retourne l'historique.

    Si output_dir/checkpoints contient déjà un checkpoint de la même config, l'entraînement
    reprend à partir de là. limit ne garde que les premiers textes, pour un essai court.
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

    trainer.save_model(str(output_dir / "final"))  # meilleure époque, rechargée par le Trainer
    tokenizer.save_pretrained(str(output_dir / "final"))

    historique = trainer.state.log_history
    epoques = [ligne for ligne in historique if "eval_f1" in ligne]
    return {
        "config": config,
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
    historique = train(config, splits_dir, get_models_dir() / "main_model")
    save_json(historique, get_reports_dir() / "main_model" / "training_history.json")
    return historique


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Entraîne le modèle principal.")
    parser.add_argument("--limit", type=int, help="nombre de textes pour un essai court")
    bilan = run(parser.parse_args().limit)
    print(f"Meilleure époque : {bilan['best_epoch']}, F1 validation : {bilan['best_f1']}")
