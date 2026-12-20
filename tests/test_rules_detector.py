"""Tests du détecteur à règles (K4).

Les exemples sont écrits ici, exprès : le test manuel (scripts/data/manual_test.py) sert à
évaluer les règles, il ne doit pas servir à les régler. Chaque catégorie a ses pièges.
"""

import pytest

from src.models.labels import RULE_CATEGORIES
from src.models.rules_detector import RulesDetector

detector = RulesDetector()


def trouve(texte):
    return [(e.label, e.text) for e in detector.detect(texte)]


@pytest.mark.parametrize("texte, attendu", [
    # IBAN : le contrôle modulo 97 décide
    ("Virement vers FR76 3000 6000 0112 3456 7890 189, merci.", ("IBAN", "FR76 3000 6000 0112 3456 7890 189")),
    ("IBAN:GB82WEST12345698765432", ("IBAN", "GB82WEST12345698765432")),
    ("Compte BE71 0961 2345 6769 EUR", ("IBAN", "BE71 0961 2345 6769")),  # « EUR » n'en fait pas partie
    # Carte : 13 à 19 chiffres et contrôle de Luhn
    ("Carte 4111 1111 1111 1111 débitée 2 fois.", ("CARTE_BANCAIRE", "4111 1111 1111 1111")),
    ("Amex 3714-496353-98431", ("CARTE_BANCAIRE", "3714-496353-98431")),
    # IP
    ("Connexion depuis 172.16.254.1 refusée.", ("IP", "172.16.254.1")),
    ("Passerelle fe80::2aa:ff:fe9a:4ca2.", ("IP", "fe80::2aa:ff:fe9a:4ca2")),
    # Crypto : sommes de contrôle des BIP 173 et 350, et Ethereum
    ("Don : 1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2.", ("CRYPTO", "1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2")),
    ("Test : tb1qrp33g0q5c5txsp9arysrx4k6zdkfs4nce4xj0gdcccefvpysxf3q0sl5k7",
     ("CRYPTO", "tb1qrp33g0q5c5txsp9arysrx4k6zdkfs4nce4xj0gdcccefvpysxf3q0sl5k7")),
    ("Wallet 0x52908400098527886E0F7030069857D2E4169EE7", ("CRYPTO", "0x52908400098527886E0F7030069857D2E4169EE7")),
    # Clé d'API : préfixe, mot-clé, chaîne aléatoire
    ("export KEY=AKIAZ7Q3EXAMPLE4X9P2", ("CLE_API", "AKIAZ7Q3EXAMPLE4X9P2")),
    ("token = A9f8Kd73Lm20Qp4zX1c", ("CLE_API", "A9f8Kd73Lm20Qp4zX1c")),
    ("DB_SECRET=s3cr3tV4lu3Xy9Zq2w", ("CLE_API", "s3cr3tV4lu3Xy9Zq2w")),
    ("à garder : a8F3kLmN0pQ7rS2tUvWx9yZ1bC4dE6fG8hJ0kL", ("CLE_API", "a8F3kLmN0pQ7rS2tUvWx9yZ1bC4dE6fG8hJ0kL")),
    # PIN et passeport : seulement après leur mot-clé
    ("Mon code PIN : 0934.", ("PIN", "0934")),
    ("le code confidentiel est 55712", ("PIN", "55712")),
    ("passeport n° 12XY45678, délivré le 10/05/2021", ("PASSEPORT", "12XY45678")),
    # Mot de passe : le premier mot qui en a l'air après le mot-clé
    ("Le nouveau mot de passe est Mangue#77.", ("MOT_DE_PASSE", "Mangue#77")),
    ("mdp : Kolo_2023", ("MOT_DE_PASSE", "Kolo_2023")),
    # E-mail
    ("Écrire à s.kone@univ-abidjan.ci.", ("EMAIL", "s.kone@univ-abidjan.ci")),
])
def test_detecte(texte, attendu):
    assert trouve(texte) == [attendu]


@pytest.mark.parametrize("texte", [
    "Commande 1234 5678 9012 3456 expédiée.",  # 16 chiffres, mais pas Luhn
    "Rendez-vous à 12:30:45 précises.",  # une heure, pas une adresse IPv6
    "Version 3.12 installée, puis 1 250 000 FCFA versés.",
    "Mot de passe oublié ? Cliquez ici.",  # aucun mot qui ressemble à un mot de passe
    "Le mot de passe du coffre-fort expire le 12/03/2026.",  # une date n'est pas un mot de passe
    "Code postal 75011, ticket 884213.",  # des nombres sans mot-clé
    "Le sapin coûte 4500 francs.",  # « pin » au milieu d'un mot
    "Le passeport sera prêt le 12 mai.",
    "Empreinte du fichier : 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
])
def test_ignore_les_pieges(texte):
    assert trouve(texte) == []


def test_somme_de_controle_fausse_pas_une_adresse_crypto():
    # Un caractère changé : ce n'est plus une adresse Bitcoin valide. La chaîne reste masquée
    # comme clé aléatoire, ce qui va dans le sens du rappel (NF4), mais pas comme CRYPTO.
    assert trouve("Don : 1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN3") == [
        ("CLE_API", "1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN3")]


def test_un_email_apres_mot_de_passe_reste_un_email():
    assert trouve("mot de passe envoyé à awa.t@mail.fr") == [("EMAIL", "awa.t@mail.fr")]


def test_l_iban_passe_avant_la_carte():
    # Les chiffres d'un IBAN peuvent passer Luhn : la règle IBAN, plus sûre, l'emporte.
    labels = [label for label, _ in trouve("IBAN FR14 2004 1010 0505 0001 3M02 606")]
    assert labels == ["IBAN"]


def test_positions_et_format_des_entites():
    texte = "Carte 4111 1111 1111 1111 et IP 10.0.0.1"
    entites = detector.detect(texte)
    assert [texte[e.start:e.end] for e in entites] == [e.text for e in entites]
    assert all(e.score == 1.0 for e in entites)
    assert entites == sorted(entites, key=lambda e: e.start)


def test_couvre_les_neuf_categories():
    exemples = ("FR76 3000 6000 0112 3456 7890 189 ; 4111 1111 1111 1111 ; 10.0.0.1 ; "
                "AKIAZ7Q3EXAMPLE4X9P2 ; 0x52908400098527886E0F7030069857D2E4169EE7 ; code PIN 0934 ; "
                "passeport 12XY45678 ; mot de passe Mangue#77 ; a@b.fr")
    assert {e.label for e in detector.detect(exemples)} == {*RULE_CATEGORIES, "MOT_DE_PASSE", "EMAIL"}
