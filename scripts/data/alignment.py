"""Alignement des entités sur les tokens pour l'entraînement (tâche B4).

Convertit les entités (positions en caractères) en étiquettes BIO par token,
avec découpage en passages qui se chevauchent. Utilisé par la baseline
et par le modèle principal (voir docs/PRD.md, section 12.2).

Règles :
- un token appartient à une entité s'il partage au moins un caractère avec elle ;
- le premier token d'une entité dans le passage reçoit B-, les suivants I- ;
- les tokens spéciaux (<s>, </s>) reçoivent -100 et sont ignorés par la perte ;
- un texte plus long que max_length est découpé en passages qui se chevauchent de stride tokens.
Aucun padding n'est ajouté : il est fait lot par lot à l'entraînement
(DataCollatorForTokenClassification).
"""

from src.models.labels import LABEL2ID

IGNORE = -100


def encode_example(example: dict, tokenizer, max_length: int = 512, stride: int = 128) -> list[dict]:
    """Retourne un ou plusieurs passages {input_ids, attention_mask, labels}."""
    encodage = tokenizer(
        example["text"],
        truncation=True,
        max_length=max_length,
        stride=stride,
        return_overflowing_tokens=True,
        return_offsets_mapping=True,
    )
    entites = sorted(example["entities"], key=lambda e: e["start"])
    passages = []
    for index in range(len(encodage["input_ids"])):
        offsets = encodage["offset_mapping"][index]
        sequence_ids = encodage.sequence_ids(index)  # None pour les tokens spéciaux
        labels = []
        entite_precedente = None
        for position, (debut, fin) in enumerate(offsets):
            if sequence_ids[position] is None:
                labels.append(IGNORE)
                entite_precedente = None
                continue
            entite = next((e for e in entites if debut < e["end"] and fin > e["start"]), None)
            if entite is None:
                labels.append(LABEL2ID["O"])
            elif entite is entite_precedente:
                labels.append(LABEL2ID[f"I-{entite['label']}"])
            else:
                labels.append(LABEL2ID[f"B-{entite['label']}"])
            entite_precedente = entite
        passages.append({
            "input_ids": encodage["input_ids"][index],
            "attention_mask": encodage["attention_mask"][index],
            "labels": labels,
        })
    return passages


def encode_examples(examples: list[dict], tokenizer, max_length: int = 512, stride: int = 128) -> list[dict]:
    """Encode une liste d'exemples. Chaque passage garde l'id de son texte (clé example_id)."""
    passages = []
    for example in examples:
        for passage in encode_example(example, tokenizer, max_length, stride):
            passages.append({**passage, "example_id": example["id"]})
    return passages
