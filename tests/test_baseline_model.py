"""Tests de l'entraînement de la baseline (encodeur gelé), avec un mini modèle sur CPU."""

import pytest
import torch

from scripts.data.loader import write_jsonl
from scripts.models.baseline_model.train import count_parameters, freeze_encoder, load_config, train
from scripts.models.main_model.train import load_config as load_main_config
from src.models.camembert_detector import CamembertDetector
from src.models.labels import LABELS


def test_config_complete_et_alignee_sur_le_modele_principal():
    config, principal = load_config(), load_main_config()
    assert set(config) == set(principal) | {"freeze_encoder"}  # mêmes clés, plus le gel
    assert config["freeze_encoder"] is True
    assert isinstance(config["learning_rate"], float)  # « 1e-3 » serait lu comme du texte
    # Même découpage et même graine : sinon la comparaison ne mesurerait pas que le gel
    for cle in ("model_name", "max_length", "stride", "seed"):
        assert config[cle] == principal[cle], cle


def _mini_modele(tokenizer):
    from transformers import CamembertConfig, CamembertForTokenClassification

    return CamembertForTokenClassification(CamembertConfig(
        vocab_size=len(tokenizer), hidden_size=16, num_hidden_layers=1, num_attention_heads=2,
        intermediate_size=16, max_position_embeddings=514, pad_token_id=tokenizer.pad_token_id,
        num_labels=len(LABELS),
    ))


@pytest.fixture(scope="module")
def tokenizer():
    from transformers import AutoTokenizer

    try:
        return AutoTokenizer.from_pretrained("almanach/camembert-base")
    except OSError:
        pytest.skip("tokenizer CamemBERT indisponible (pas de connexion ni de cache)")


def test_freeze_encoder_ne_laisse_que_la_tete(tokenizer):
    model = _mini_modele(tokenizer)
    freeze_encoder(model)
    tete = 16 * len(LABELS) + len(LABELS)  # une couche linéaire : 16 x 13 poids + 13 biais
    assert count_parameters(model)["trainable"] == tete
    assert all(p.requires_grad for p in model.classifier.parameters())
    assert not any(p.requires_grad for p in model.roberta.parameters())


@pytest.fixture(scope="module")
def entrainement(tmp_path_factory, tokenizer):
    """Entraîne la tête d'un mini modèle pendant deux époques sur quelques textes."""
    from transformers import CamembertConfig, CamembertForMaskedLM

    racine = tmp_path_factory.mktemp("baseline")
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


def test_l_encodeur_ne_bouge_pas_et_la_tete_apprend(entrainement):
    from transformers import AutoModelForTokenClassification

    racine, _, bilan = entrainement
    depart = AutoModelForTokenClassification.from_pretrained(racine / "depart", num_labels=len(LABELS))
    final = AutoModelForTokenClassification.from_pretrained(racine / "sortie" / "final")

    poids_depart = depart.roberta.state_dict()
    for nom, poids in final.roberta.state_dict().items():
        assert torch.equal(poids, poids_depart[nom]), f"l'encodeur a bougé : {nom}"
    assert bilan["parameters"]["trainable"] == 16 * len(LABELS) + len(LABELS)
    assert bilan["parameters"]["trainable"] < bilan["parameters"]["total"]
    assert bilan["loss"] and len(bilan["validation"]) == 2 and bilan["best_epoch"] in (1, 2)


def test_le_modele_final_se_recharge_avec_le_detecteur(entrainement):
    racine, _, bilan = entrainement
    assert bilan["num_passages"] == {"train": 20, "validation": 6}
    assert len(list((racine / "sortie" / "checkpoints").glob("checkpoint-*"))) <= 2
    CamembertDetector(racine / "sortie" / "final").detect("Bonjour Awa.")  # même format que le principal


def test_reprise_et_refus_d_une_autre_config(entrainement):
    racine, config, _ = entrainement
    assert train(config, racine / "splits", racine / "sortie")["resumed"]
    with pytest.raises(ValueError, match="autre configuration"):
        train({**config, "freeze_encoder": False}, racine / "splits", racine / "sortie")
