"""État des deux modes de l'application : un document, une conversation.

Tout reste dans le processus Python, sur l'ordinateur : le texte original et la table de
correspondance ne passent jamais par le service de chat. Le navigateur, lui aussi local,
reçoit seulement ce qu'il doit afficher.
"""

import re
from collections.abc import Callable

from src.models.detector import Detector, Entity
from src.services.anonymisation_service import (
    AnonymisationSession,
    anonymise,
    split_tags,
    tag_entities,
)

# Catégorie d'un mot masqué à la main. Le cas type des maquettes est un prénom oublié
# (Inès devient [NOM_3]) ; une catégorie à part ajouterait une 14e catégorie absente du PRD.
MANUAL_LABEL = "NOM"


def _norm(value: str) -> str:
    return " ".join(value.split()).casefold()


class Document:
    """Le mode Document : un texte, ses données, et les choix de l'utilisateur."""

    def __init__(self, text: str, entities: list[Entity], name: str | None = None):
        self.text = text
        self.name = name
        self.entities = sorted(entities, key=lambda e: e.start)
        self.session = AnonymisationSession()
        tag_entities(self.entities, self.session)  # numéros fixés une fois pour toutes
        self.kept: set[str] = set()  # étiquettes laissées en clair
        self.manual: set[str] = set()  # étiquettes ajoutées à la main

    def tag(self, entity: Entity) -> str:
        return self.session.tag_for(entity.text, entity.label)

    def toggle(self, tag: str) -> None:
        """Laisse une donnée en clair, ou la masque de nouveau. Vaut pour toutes ses occurrences."""
        if tag not in self.session.mapping:
            raise KeyError(tag)
        self.kept ^= {tag}

    def mask(self, start: int, end: int) -> None:
        """Masque un mot oublié, sélectionné par l'utilisateur, partout où il apparaît."""
        while start < end and not (self.text[start].isalnum()):
            start += 1
        while end > start and not (self.text[end - 1].isalnum()):
            end -= 1
        if start >= end:
            raise ValueError("Sélection vide.")
        if any(start < e.end and e.start < end for e in self.entities):
            raise ValueError("Cette sélection touche une donnée déjà repérée.")

        valeur = self.text[start:end]
        # Laisser les autres occurrences visibles serait une fuite : on les masque toutes.
        nouvelles = [
            Entity(m.start(), m.end(), MANUAL_LABEL, m.group(), 1.0)
            for m in re.finditer(rf"(?<!\w){re.escape(valeur)}(?!\w)", self.text, re.IGNORECASE)
            if not any(m.start() < e.end and e.start < m.end() for e in self.entities)
        ]
        self.entities = sorted(self.entities + nouvelles, key=lambda e: e.start)
        deja_connue = any(_norm(v) == _norm(valeur) for v in self.session.mapping.values())
        tag = self.session.tag_for(valeur, MANUAL_LABEL)  # le numéro suivant, rien n'est renuméroté
        if not deja_connue:
            self.manual.add(tag)
        self.kept.discard(tag)

    def view(self) -> dict:
        masques = [e for e in self.entities if self.tag(e) not in self.kept]
        texte_masque, _ = anonymise(self.text, masques, self.session)
        entites = [{"start": e.start, "end": e.end, "label": e.label, "tag": self.tag(e),
                    "kept": self.tag(e) in self.kept} for e in self.entities]
        lignes, vues = [], set()
        for e in entites:  # une ligne par donnée, dans l'ordre du texte
            if e["tag"] not in vues:
                vues.add(e["tag"])
                lignes.append({"tag": e["tag"], "label": e["label"], "kept": e["kept"],
                               "value": self.session.mapping[e["tag"]],
                               "manual": e["tag"] in self.manual})
        return {"name": self.name, "text": self.text, "entities": entites, "rows": lignes,
                "masked": texte_masque}


class Conversation:
    """Le mode Conversation : une seule session pour toute la conversation (PRD F6)."""

    def __init__(self):
        self.session = AnonymisationSession()
        self.history: list[dict[str, str]] = []  # versions masquées, exactement ce que voit le LLM

    @property
    def waiting(self) -> bool:
        """Le dernier message de l'utilisateur attend sa réponse."""
        return bool(self.history) and self.history[-1]["role"] == "user"

    def add_user_message(self, text: str, detector: Detector, kept: list[str]) -> None:
        en_clair = {_norm(v) for v in kept}
        entites = [e for e in detector.detect(text) if _norm(e.text) not in en_clair]
        texte_masque, _ = anonymise(text, entites, self.session)
        self.history.append({"role": "user", "content": texte_masque})

    def reply(self, send: Callable[[list[dict[str, str]]], str]) -> None:
        """Envoie l'historique masqué et garde la réponse telle quelle, avec ses étiquettes."""
        reponse = send(list(self.history))
        self.history.append({"role": "assistant", "content": reponse})

    def view(self) -> dict:
        # Les étiquettes sont remplacées par leurs valeurs ici, sur l'ordinateur (PRD F7) :
        # chaque morceau garde les deux, pour la vue normale et pour « Ce que voit le LLM ».
        return {"messages": [{"role": m["role"], "segments": split_tags(m["content"], self.session)}
                             for m in self.history],
                "waiting": self.waiting}
