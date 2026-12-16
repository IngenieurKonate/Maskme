"""Détecteur CamemBERT commun au modèle baseline et au modèle principal (tâche B8).

Implémente l'interface Detector (src/models/detector.py) : charge un modèle sauvegardé
(models/baseline/final/ ou models/main_model/final/) et s'exécute sur CPU par défaut.

Étapes de detect() (voir docs/PRD.md, section 12.4) :
1. découpage du texte en passages de 512 tokens avec un chevauchement de 128 ;
2. prédiction d'une étiquette BIO par token ;
3. réunion des passages : un token vu dans deux passages garde la prédiction du passage où il
   est le plus loin du bord, donc celle qui dispose du plus de contexte. Une entité située dans
   un chevauchement n'est ainsi jamais renvoyée deux fois ;
4. regroupement des tokens B- / I- en entités, étendues aux limites des mots ;
5. retrait de la ponctuation au bord des entités : le tokenizer colle souvent un signe aux
   chiffres (« 444. » est un seul token), le modèle ne peut donc pas l'exclure lui-même.
"""

from dataclasses import dataclass
from pathlib import Path

import torch
from transformers import AutoModelForTokenClassification, AutoTokenizer

from src.models.detector import Detector, Entity
from src.models.labels import ID2LABEL

# Signes retirés au bord d'une entité. « ! », « # » ou « + » n'y sont pas : ils peuvent faire
# partie d'un mot de passe ou d'un numéro de téléphone.
PONCTUATION_FIN = ".,;:"
PONCTUATION_DEBUT = ".,;:/-"


@dataclass(frozen=True)
class TokenPrediction:
    """Étiquette prédite pour un token, repéré par ses positions dans le texte original."""

    start: int
    end: int
    label: str  # étiquette BIO : "O", "B-NOM", "I-NOM"...
    score: float  # probabilité de cette étiquette


def merge_passages(passages: list[list[TokenPrediction]]) -> list[TokenPrediction]:
    """Réunit les tokens des passages en une seule suite, sans doublon, dans l'ordre du texte."""
    meilleurs = {}
    for passage in passages:
        for index, token in enumerate(passage):
            distance_au_bord = min(index, len(passage) - 1 - index)
            cle = (token.start, token.end)
            if cle not in meilleurs or distance_au_bord > meilleurs[cle][0]:
                meilleurs[cle] = (distance_au_bord, token)
    return [meilleurs[cle][1] for cle in sorted(meilleurs)]


def _extend_to_word(text: str, start: int, end: int) -> tuple[int, int]:
    """Étend une portion de texte pour ne pas couper un mot (lettres, chiffres et « _ »)."""

    def dans_un_mot(position: int) -> bool:
        return text[position].isalnum() or text[position] == "_"

    while start > 0 and dans_un_mot(start) and dans_un_mot(start - 1):
        start -= 1
    while end < len(text) and dans_un_mot(end - 1) and dans_un_mot(end):
        end += 1
    return start, end


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    """Retire les espaces et la ponctuation au bord, sans casser une paire de parenthèses."""
    while start < end:
        valeur = text[start:end]
        if valeur[-1].isspace() or valeur[-1] in PONCTUATION_FIN:
            end -= 1
        elif valeur[0].isspace() or valeur[0] in PONCTUATION_DEBUT:
            start += 1
        elif valeur[-1] == ")" and valeur.count(")") > valeur.count("("):
            end -= 1
        elif valeur[0] == "(" and valeur.count("(") > valeur.count(")"):
            start += 1
        else:
            break
    return start, end


def tokens_to_entities(text: str, tokens: list[TokenPrediction]) -> list[Entity]:
    """Regroupe les tokens étiquetés en entités triées et sans chevauchement."""
    # 1. Regroupement. Un I- sans B- devant (erreur fréquente du modèle) ouvre une entité :
    #    on préfère masquer en trop qu'oublier une donnée.
    groupes = []
    precedent = None  # catégorie du token précédent, None s'il vaut O
    for token in tokens:
        if token.label == "O":
            precedent = None
            continue
        prefixe, categorie = token.label.split("-", 1)
        if prefixe == "I" and precedent == categorie:
            groupes[-1]["end"] = token.end
            groupes[-1]["scores"].append(token.score)
        else:
            groupes.append({
                "start": token.start, "end": token.end, "label": categorie, "scores": [token.score],
            })
        precedent = categorie

    # 2. Extension aux mots. Deux groupes qui se retrouvent dans le même mot n'en font plus qu'un,
    #    avec la catégorie du groupe le plus sûr.
    fusionnes = []
    for groupe in groupes:
        groupe["start"], groupe["end"] = _extend_to_word(text, groupe["start"], groupe["end"])
        if fusionnes and groupe["start"] < fusionnes[-1]["end"]:
            dernier = fusionnes[-1]
            if _mean(groupe["scores"]) > _mean(dernier["scores"]):
                dernier["label"] = groupe["label"]
            dernier["end"] = max(dernier["end"], groupe["end"])
            dernier["scores"] += groupe["scores"]
        else:
            fusionnes.append(groupe)

    # 3. Retrait de la ponctuation au bord et création des entités
    entites = []
    for groupe in fusionnes:
        start, end = _trim(text, groupe["start"], groupe["end"])
        if start < end:
            entites.append(Entity(
                start=start, end=end, label=groupe["label"], text=text[start:end],
                score=_mean(groupe["scores"]),
            ))
    return entites


def _mean(valeurs: list[float]) -> float:
    return sum(valeurs) / len(valeurs)


class CamembertDetector(Detector):
    """Détecteur qui charge un modèle CamemBERT sauvegardé par save_pretrained()."""

    def __init__(self, model_dir: str | Path, max_length: int = 512, stride: int = 128,
                 batch_size: int = 8, device: str = "cpu"):
        model_dir = Path(model_dir)
        if not (model_dir / "config.json").is_file():
            raise FileNotFoundError(f"Aucun modèle sauvegardé dans : {model_dir}")
        self.max_length = max_length
        self.stride = stride
        self.batch_size = batch_size
        self.device = torch.device(device)
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForTokenClassification.from_pretrained(model_dir)
        self.id2label = {int(index): label for index, label in self.model.config.id2label.items()}
        if self.id2label != ID2LABEL:
            raise ValueError(
                f"Les étiquettes du modèle {model_dir} ne correspondent pas à src/models/labels.py : "
                "il a été entraîné avec une autre liste de catégories."
            )
        self.model.to(self.device).eval()

    @property
    def size_mb(self) -> float:
        """Taille des poids du modèle en mémoire, en Mo."""
        return sum(p.numel() * p.element_size() for p in self.model.parameters()) / 1e6

    def detect(self, text: str) -> list[Entity]:
        """Retourne les entités détectées, triées par position et sans chevauchement."""
        if not text.strip():
            return []
        return tokens_to_entities(text, merge_passages(self._predict_passages(text)))

    def _predict_passages(self, text: str) -> list[list[TokenPrediction]]:
        """Prédit une étiquette par token, passage par passage (tokens spéciaux exclus)."""
        encodage = self.tokenizer(
            text,
            truncation=True,
            max_length=self.max_length,
            stride=self.stride,
            return_overflowing_tokens=True,
            return_offsets_mapping=True,
            padding=True,
            return_tensors="pt",
        )
        passages = []
        for debut in range(0, len(encodage["input_ids"]), self.batch_size):
            lot = slice(debut, debut + self.batch_size)
            with torch.inference_mode():
                logits = self.model(
                    input_ids=encodage["input_ids"][lot].to(self.device),
                    attention_mask=encodage["attention_mask"][lot].to(self.device),
                ).logits
            scores, indices = logits.softmax(dim=-1).max(dim=-1)
            for position, (scores_passage, indices_passage) in enumerate(
                zip(scores.tolist(), indices.tolist(), strict=True)
            ):
                numero = debut + position
                offsets = encodage["offset_mapping"][numero].tolist()
                sequence_ids = encodage.sequence_ids(numero)  # None : token spécial ou padding
                passages.append([
                    TokenPrediction(start, end, self.id2label[indice], score)
                    for (start, end), sequence_id, indice, score in zip(
                        offsets, sequence_ids, indices_passage, scores_passage, strict=True
                    )
                    if sequence_id is not None and start < end
                ])
        return passages
