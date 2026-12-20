"""Masquage numéroté et démasquage (tâche K1, PRD 12.6).

anonymise() remplace chaque entité par une étiquette [CATEGORIE_N] et note la correspondance
dans une session. deanonymise() fait l'inverse avec la même session. La session ne quitte
jamais l'ordinateur : seul le texte masqué part vers le LLM.
"""

import re
from dataclasses import dataclass, field
from itertools import pairwise

from src.models.detector import Entity

# Une étiquette telle qu'anonymise() l'écrit : [NOM_1], [DATE_NAISSANCE_12]...
TAG = re.compile(r"\[[A-Z]+(?:_[A-Z]+)*_\d+\]")


@dataclass
class AnonymisationSession:
    """Table de correspondance d'un document ou d'une conversation."""

    mapping: dict[str, str] = field(default_factory=dict)  # "[NOM_1]" -> "Koné Moussa"
    counters: dict[str, int] = field(default_factory=dict)  # "NOM" -> 1

    def tag_for(self, value: str, label: str) -> str:
        """Étiquette d'une valeur : celle qu'elle a déjà, sinon la suivante de sa catégorie."""
        cle = _normalise(value)
        for tag, original in self.mapping.items():
            if _normalise(original) == cle:
                return tag
        self.counters[label] = self.counters.get(label, 0) + 1
        tag = f"[{label}_{self.counters[label]}]"
        self.mapping[tag] = value
        return tag


def _normalise(value: str) -> str:
    # « Koné  Moussa » et « koné moussa » sont la même personne
    return " ".join(value.split()).casefold()


def tag_entities(entities: list[Entity], session: AnonymisationSession) -> list[str]:
    """Donne une étiquette à chaque entité, dans l'ordre du texte."""
    return [session.tag_for(entity.text, entity.label) for entity in sorted(entities, key=_start)]


def anonymise(text: str, entities: list[Entity],
              session: AnonymisationSession | None = None) -> tuple[str, AnonymisationSession]:
    """Remplace chaque entité par son étiquette numérotée."""
    session = session if session is not None else AnonymisationSession()
    entities = sorted(entities, key=_start)
    for avant, apres in pairwise(entities):
        if apres.start < avant.end:
            raise ValueError(f"Entités qui se chevauchent : {avant} et {apres}")

    morceaux, position = [], 0
    for entity, tag in zip(entities, tag_entities(entities, session), strict=True):
        morceaux += [text[position:entity.start], tag]
        position = entity.end
    morceaux.append(text[position:])
    return "".join(morceaux), session


def deanonymise(text: str, session: AnonymisationSession) -> str:
    """Remet les valeurs originales à la place des étiquettes."""
    # Un seul passage : une valeur remise en place n'est jamais relue, même si elle
    # contient elle-même quelque chose qui ressemble à une étiquette.
    # Une étiquette inconnue (inventée par le LLM) reste telle quelle.
    return TAG.sub(lambda m: session.mapping.get(m.group(), m.group()), text)


def split_tags(text: str, session: AnonymisationSession) -> list[dict]:
    """Découpe un texte masqué en morceaux, pour l'affichage.

    [{"text": "Bonjour "}, {"tag": "[NOM_1]", "value": "Koné Moussa"}, {"text": ", ..."}]
    """
    morceaux, position = [], 0
    for m in TAG.finditer(text):
        if m.group() not in session.mapping:
            continue
        if m.start() > position:
            morceaux.append({"text": text[position:m.start()]})
        morceaux.append({"tag": m.group(), "value": session.mapping[m.group()]})
        position = m.end()
    if position < len(text):
        morceaux.append({"text": text[position:]})
    return morceaux


def _start(entity: Entity) -> int:
    return entity.start
