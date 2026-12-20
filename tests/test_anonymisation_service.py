"""Tests du masquage numéroté et du démasquage (K1)."""

import pytest

from src.models.detector import Entity
from src.services.anonymisation_service import (
    AnonymisationSession,
    anonymise,
    deanonymise,
    split_tags,
)


def entites(text, *valeurs):
    """Entités à partir de (valeur, catégorie), dans l'ordre du texte."""
    sortie, position = [], 0
    for valeur, label in valeurs:
        start = text.index(valeur, position)
        sortie.append(Entity(start, start + len(valeur), label, valeur, 1.0))
        position = start + len(valeur)
    return sortie


def test_exemple_du_prd():
    texte = "Je soussigné Monsieur Koné Moussa, né le 03/07/2000."
    masque, session = anonymise(texte, entites(texte, ("Koné Moussa", "NOM"),
                                               ("03/07/2000", "DATE_NAISSANCE")))
    assert masque == "Je soussigné Monsieur [NOM_1], né le [DATE_NAISSANCE_1]."
    assert session.mapping == {"[NOM_1]": "Koné Moussa", "[DATE_NAISSANCE_1]": "03/07/2000"}


def test_une_meme_valeur_garde_la_meme_etiquette():
    texte = "Paul Martin écrit à Léa. Réponse de paul  martin."
    masque, _ = anonymise(texte, entites(texte, ("Paul Martin", "NOM"), ("Léa", "NOM"),
                                         ("paul  martin", "NOM")))
    assert masque == "[NOM_1] écrit à [NOM_2]. Réponse de [NOM_1]."


def test_la_session_garde_la_numerotation_d_un_message_a_l_autre():
    premier = "Je suis Awa."
    _, session = anonymise(premier, entites(premier, ("Awa", "NOM")))
    second = "Mon frère Issa et moi, Awa."
    masque, _ = anonymise(second, entites(second, ("Issa", "NOM"), ("Awa", "NOM")), session)
    assert masque == "Mon frère [NOM_2] et moi, [NOM_1]."


def test_deanonymise_remet_les_valeurs():
    texte = "Écrire à Awa Traoré (awa@mail.fr)."
    masque, session = anonymise(texte, entites(texte, ("Awa Traoré", "NOM"), ("awa@mail.fr", "EMAIL")))
    assert deanonymise(masque, session) == texte


def test_deanonymise_laisse_une_etiquette_inventee_par_le_llm():
    session = AnonymisationSession(mapping={"[NOM_1]": "Awa"}, counters={"NOM": 1})
    assert deanonymise("[NOM_1] et [NOM_7]", session) == "Awa et [NOM_7]"


def test_deanonymise_ne_relit_pas_une_valeur_remise_en_place():
    # Une valeur qui ressemble à une étiquette ne doit pas être remplacée à son tour
    session = AnonymisationSession(mapping={"[MOT_DE_PASSE_1]": "[NOM_1]", "[NOM_1]": "Awa"})
    assert deanonymise("mdp : [MOT_DE_PASSE_1]", session) == "mdp : [NOM_1]"


def test_entites_qui_se_chevauchent_refusees():
    texte = "Koné Moussa"
    with pytest.raises(ValueError):
        anonymise(texte, [Entity(0, 11, "NOM", texte, 1.0), Entity(5, 11, "NOM", "Moussa", 1.0)])


def test_split_tags_pour_l_affichage():
    session = AnonymisationSession(mapping={"[NOM_1]": "Awa"})
    assert split_tags("Bonjour [NOM_1], et [NOM_9].", session) == [
        {"text": "Bonjour "}, {"tag": "[NOM_1]", "value": "Awa"}, {"text": ", et [NOM_9]."},
    ]
