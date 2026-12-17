"""Tests de l'entraînement du modèle principal, avec un mini modèle sur CPU."""

import numpy as np
import pytest
import yaml

from scripts.data.loader import write_jsonl
from scripts.models.main_model.train import compute_metrics, load_config, train
from src.models.camembert_detector import CamembertDetector
from src.models.labels import LABEL2ID


def test_config_complete():
    config = load_config()
    assert set(config) == {"model_name", "max_length", "stride", "learning_rate", "batch_size",
                           "epochs", "weight_decay", "warmup_ratio", "seed"}
    assert isinstance(config["learning_rate"], float)  # « 3e-5 » serait lu comme du texte
    assert (config["max_length"], config["stride"], config["seed"]) == (512, 128, 42)


def test_compute_metrics_compte_des_entites_et_ignore_le_padding():
    o, b, i, email = (LABEL2ID[x] for x in ("O", "B-NOM", "I-NOM", "B-EMAIL"))
    labels = np.array([[-100, b, i, o, email, -100], [-100, o, b, -100, -100, -100]])
    # Un nom juste, un e-mail oublié, un nom juste. Les tokens à -100 ne comptent pas.
    predictions = np.array([[b, b, i, o, o, email], [b, o, b, b, b, b]])
    scores = compute_metrics((predictions, labels))
    assert scores["precision"] == 1.0
    assert scores["recall"] == pytest.approx(2 / 3)
    assert scores["f1"] == pytest.approx(0.8)
    assert scores["f1_NOM"] == 1.0 and scores["f1_EMAIL"] == 0.0


@pytest.fixture(scope="module")
def entrainement(tmp_path_factory):
    """Entraîne un mini modèle pendant deux époques sur quelques textes."""
    from transformers import AutoTokenizer, CamembertConfig, CamembertForMaskedLM

    try:
        tokenizer = AutoTokenizer.from_pretrained("almanach/camembert-base")
    except OSError:
        pytest.skip("tokenizer CamemBERT indisponible (pas de connexion ni de cache)")
    racine = tmp_path_factory.mktemp("entrainement")
    CamembertForMaskedLM(CamembertConfig(
        vocab_size=len(tokenizer), hidden_size=16, num_hidden_layers=1, num_attention_heads=2,
        intermediate_size=16, max_position_embeddings=514, pad_token_id=tokenizer.pad_token_id,
    )).save_pretrained(racine / "depart")
    tokenizer.save_pretrained(racine / "depart")

    exemples = [
        {"id": f"manuel_{n}", "source": "manuel", "text": "Bonjour Awa, à demain." + " Merci." * n,
         "entities": [{"start": 8, "end": 11, "label": "NOM"}]}
        for n in range(20)
    ]
    write_jsonl(exemples, racine / "splits" / "train.jsonl")
    write_jsonl(exemples[:6], racine / "splits" / "validation.jsonl")
    config = {**load_config(), "model_name": str(racine / "depart"), "epochs": 2, "batch_size": 4}
    bilan = train(config, racine / "splits", racine / "sortie")
    return racine, config, bilan


def test_entrainement_produit_un_modele_utilisable(entrainement):
    racine, _, bilan = entrainement
    assert len(bilan["validation"]) == 2 and bilan["best_epoch"] in (1, 2)
    assert bilan["num_passages"] == {"train": 20, "validation": 6}
    assert bilan["loss"]
    assert len(list((racine / "sortie" / "checkpoints").glob("checkpoint-*"))) <= 2
    CamembertDetector(racine / "sortie" / "final").detect("Bonjour Awa.")  # se recharge sans erreur


def test_reprise_et_refus_d_une_autre_config_ou_d_autres_donnees(entrainement):
    racine, config, bilan = entrainement
    assert train(config, racine / "splits", racine / "sortie")["resumed"]
    with pytest.raises(ValueError, match="autre configuration"):
        train({**config, "learning_rate": 1e-3}, racine / "splits", racine / "sortie")
    trace = racine / "sortie" / "checkpoints" / "config.yaml"
    assert yaml.safe_load(trace.read_text(encoding="utf-8")) == bilan["config"]  # trace d'origine gardée

    train_jsonl = racine / "splits" / "train.jsonl"
    train_jsonl.write_text(train_jsonl.read_text(encoding="utf-8").replace("NOM", "EMAIL"), encoding="utf-8")
    with pytest.raises(ValueError, match="autres données"):
        train(config, racine / "splits", racine / "sortie")
