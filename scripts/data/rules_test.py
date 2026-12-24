"""Exemples pour évaluer les règles MOT_DE_PASSE et EMAIL.

Ces deux règles ont été ajoutées après l'évaluation du modèle principal sur le test manuel :
les mots de passe et e-mails de ce test ont servi à repérer le problème. Ces exemples-ci
sont écrits après coup, sans regarder le code des règles, pour les mesurer sur des textes
qu'elles n'ont jamais vus.

Seules les catégories MOT_DE_PASSE et EMAIL sont annotées. Les textes sans annotation
sont des pièges : un mot-clé sans valeur, un pseudo avec « @ ».
Format des entités : [[CATEGORIE|valeur]], comme dans manual_test.py.
"""

from scripts.data.manual_test import parse_annotated

CATEGORIES_EVALUEES = ["MOT_DE_PASSE", "EMAIL"]

TEXTES_ANNOTES = [
    # --- Mots de passe ---
    "Pour te connecter au portail RH, utilise le mot de passe [[MOT_DE_PASSE|Korhogo#88]].",
    "Mdp du compte Netflix familial : [[MOT_DE_PASSE|famille2026]]",
    "Identifiant : a.diabate | mot de passe : [[MOT_DE_PASSE|Diab@te_77]]",
    ("Le nouveau password de la base de test est [[MOT_DE_PASSE|Test!2025db]], merci de ne pas "
     "le diffuser."),
    "Ton MDP provisoire : [[MOT_DE_PASSE|Xp4-qr7z]]. Change-le après ta première connexion.",
    ("Voici les accès du serveur : utilisateur admin, mot de passe [[MOT_DE_PASSE|Plateau2024]]."),
    "J'ai changé mon mot de passe Gmail, c'est maintenant [[MOT_DE_PASSE|Mariam.1999]]",
    "Wi-Fi du bureau, mot de passe : [[MOT_DE_PASSE|bureau@yop]]",
    "password: [[MOT_DE_PASSE|Sunshine_42]]",
    "Le mot de passe de l'archive ZIP est [[MOT_DE_PASSE|rapport2025]], tout en minuscules.",
    "Mot de passe oublié ? L'ancien était [[MOT_DE_PASSE|Lomé!228]], je crois.",
    "Connexion VPN : login kdiallo, pwd [[MOT_DE_PASSE|Vpn#Secure9]]",
    "Le code d'accès à ton espace client est [[MOT_DE_PASSE|Acces2026!]]",

    # --- Adresses e-mail ---
    "Écris-moi à [[EMAIL|kouame.serge@gmail.com]] avant vendredi.",
    "Contact : [[EMAIL|Fatou.Ndiaye@Orange.SN]]",
    "Envoyez votre CV à [[EMAIL|recrutement+stage@banque-atlantique.ci]].",
    "Mon adresse professionnelle, c'est [[EMAIL|a.toure@univ-fhb.edu.ci]].",
    "Merci de répondre sur l'adresse du support ([[EMAIL|support@maskme.io]]).",
    "De : Awa Bamba <[[EMAIL|awa.bamba@yahoo.fr]]>",
    "Lien de contact : mailto:[[EMAIL|info@cabinet-konate.com]]",
    "Adresse de facturation : [[EMAIL|compta_2025@sarl-akwaba.ci]], merci.",
    "Mon mail perso : [[EMAIL|ibrahim.k.diallo@outlook.com]]",
    "Les inscriptions se font par courriel : [[EMAIL|inscription@lycee-moderne.edu.ml]].",
    "Copie à [[EMAIL|dg@ministere.gouv.bf]] et à [[EMAIL|sec.dg@ministere.gouv.bf]].",

    # --- Les deux dans le même texte ---
    ("Compte créé pour [[EMAIL|n.coulibaly@entreprise.ci]] avec le mot de passe temporaire "
     "[[MOT_DE_PASSE|Temp2026#]]."),

    # --- Pièges : rien à masquer ---
    "Pensez à changer votre mot de passe tous les trois mois.",
    "Le mot de passe doit contenir au moins 8 caractères, dont un chiffre.",
    "Suivez-nous sur Instagram : @maskme_officiel",
    "Réunion à 14 h @ la salle B, apportez vos ordinateurs.",
]


def build_rules_test() -> list[dict]:
    """Construit les exemples au format commun (source « manuel »)."""
    exemples = []
    for index, texte_annote in enumerate(TEXTES_ANNOTES):
        texte, entites = parse_annotated(texte_annote)
        exemples.append({
            "id": f"manuel_regles_{index:03d}", "source": "manuel", "text": texte, "entities": entites,
        })
    return exemples
