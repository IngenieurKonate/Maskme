"""Jeu de test manuel (tâche B5).

Textes réalistes écrits à la main, avec des noms africains et français, de vrais formats
(téléphones +225 / +33, IBAN et cartes valides) et les 13 catégories du projet.
Il sert à évaluer le modèle hors des données synthétiques, et à évaluer les règles.

Chaque entité est écrite dans le texte sous la forme [[CATEGORIE|valeur]] :
build_manual_test() retire ces marques et calcule les positions exactes.
Chaque catégorie a au moins 10 entités, sous des formats variés.

Les pièges ne sont pas annotés, exprès : dates qui ne sont pas des dates de naissance,
numéros de commande qui ressemblent à une carte mais ne passent pas le contrôle de Luhn,
codes postaux, numéros de ticket. Ils vérifient que le modèle et les règles ne masquent
pas n'importe quel nombre.
"""

import re

MARQUE = re.compile(r"\[\[([A-Z_]+)\|(.+?)\]\]")

TEXTES_ANNOTES = [
    # --- Courriers et formulaires administratifs ---
    ("Je soussigné Monsieur [[NOM|Koné Moussa]], né le [[DATE_NAISSANCE|03/07/2000]] à Bouaké, "
    "demeurant au [[ADRESSE|Lot 245, Cité des Arts, Cocody, Abidjan]], certifie sur l'honneur "
    "l'exactitude des informations fournies."),

    ("Madame [[NOM|Awa Traoré]] est invitée à se présenter le 15 mars 2025 à 9 h. Pour toute "
    "question, écrivez à [[EMAIL|awa.traore@gmail.com]] ou appelez le [[TELEPHONE|+225 07 08 09 10 11]]."),

    ("Objet : demande de stage. Je m'appelle [[NOM|Fatou Diallo]], j'ai 22 ans et je suis "
    "étudiante en master. Vous pouvez me joindre au [[TELEPHONE|77 123 45 67]] ou par mail : "
    "[[EMAIL|fatou.diallo@ucad.edu.sn]]."),

    ("Fiche d'inscription\nNom : [[NOM|Coulibaly]]\nPrénom : [[NOM|Aminata]]\n"
    "Date de naissance : [[DATE_NAISSANCE|14 février 1995]]\nAdresse : [[ADRESSE|12 rue des Lilas, 75011 Paris]]\n"
    "Téléphone : [[TELEPHONE|06 12 34 56 78]]"),

    ("Bonjour, suite à notre échange du 2 octobre, je vous confirme que [[NOM|Jean-Baptiste Kouadio]] "
    "rejoindra l'équipe le 1er novembre. Son adresse personnelle est le "
    "[[ADRESSE|18 avenue Jean Jaurès, 69007 Lyon]]."),

    ("Attestation de domicile : M. [[NOM|Ibrahim Ouattara]], né le [[DATE_NAISSANCE|21/09/1987]], "
    "réside au [[ADRESSE|Rue 12, Quartier Hamdallaye ACI 2000, Bamako]] depuis janvier 2019."),

    ("Le dossier de Mme [[NOM|Marie-Claire Dupont]] a été transmis au service juridique le 4 avril. "
    "Merci de la recontacter à l'adresse [[EMAIL|mc.dupont@orange.fr]]."),

    ("Pièces à fournir pour le visa : passeport valide, photo d'identité. Numéro de passeport de "
    "M. [[NOM|Ousmane Diop]] : [[PASSEPORT|17SN84520]], délivré le 10 mai 2021."),

    ("Formulaire de candidature\nCandidat : [[NOM|Bintou Cissé]]\nNée le : [[DATE_NAISSANCE|1998-11-23]]\n"
    "Courriel : [[EMAIL|bintou.cisse98@yahoo.fr]]\nPortable : [[TELEPHONE|+223 76 54 32 10]]"),

    ("Les participants à la réunion du 12 juin étaient [[NOM|Marie Dupont]], [[NOM|Jean Martin]] et "
    "[[NOM|Kouassi Yao Serge]]. Le compte rendu sera envoyé par la direction."),

    # --- Banque et finance ---
    ("Veuillez effectuer le virement de 450 000 FCFA sur le compte de [[NOM|Adjoua N'Guessan]], "
    "IBAN [[IBAN|CI93 CI00 8011 1301 1342 9120 0589]], avant le 30 juin."),

    ("Bonjour, pour le remboursement, voici mon RIB : [[IBAN|FR14 2004 1010 0505 0001 3M02 606]]. "
    "Cordialement, [[NOM|Léa Martin]]."),

    ("Ma carte [[CARTE_BANCAIRE|4970 1012 3456 7893]] a été débitée deux fois le 8 août pour la même "
    "commande. Pouvez-vous annuler le second paiement ?"),

    ("Pour activer votre nouvelle carte, composez votre code PIN : [[PIN|4821]]. Ne communiquez "
    "jamais ce code, même à un conseiller."),

    ("Relevé de compte n° 2024-118 du 31 janvier 2024. Titulaire : [[NOM|Mamadou Sylla]]. "
    "Solde au 31/01 : 1 250 000 FCFA. IBAN : [[IBAN|SN08 SN01 0015 2000 0485 0000 3035]]."),

    ("Paiement refusé pour la carte [[CARTE_BANCAIRE|5354123456789016]] : plafond atteint. "
    "Le montant de 89,90 € n'a pas été prélevé."),

    ("Ordre de virement international\nBénéficiaire : [[NOM|Thomas Bernard]]\n"
    "IBAN : [[IBAN|DE89 3704 0044 0532 0130 00]]\nMontant : 2 300 €\nDate d'exécution : 05/09/2024"),

    ("Votre code confidentiel est [[PIN|7390]]. Il vous est envoyé séparément de votre carte "
    "[[CARTE_BANCAIRE|4012 8888 8888 1881]] pour des raisons de sécurité."),

    ("Dans le cadre de la réservation, la carte [[CARTE_BANCAIRE|3782 822463 10005]] au nom de "
    "[[NOM|Khadija Benali]] sera débitée à l'arrivée."),

    ("Le contrat de prêt n° PR-55821 signé le 3 mars 2023 prévoit 48 mensualités de 125 000 FCFA. "
    "Aucune donnée personnelle ne figure dans ce résumé."),

    # --- Informatique et sécurité ---
    ("Identifiants de connexion pour [[NOM|Serge Kouamé]] : identifiant skouame, mot de passe : "
    "[[MOT_DE_PASSE|Abidjan2024!]]. Merci de le changer dès la première connexion."),

    ("Le serveur de production est accessible à l'adresse [[IP|192.168.10.24]]. La passerelle "
    "externe utilise [[IP|41.202.207.15]]."),

    ("Ne partagez jamais votre mot de passe. Le vôtre, [[MOT_DE_PASSE|Kf8#qLm2pZ]], a été "
    "réinitialisé le 14 mai à votre demande."),

    ("Configuration de l'API : la clé [[CLE_API|AKIAIOSFODNN7EXAMPLE]] doit être stockée dans "
    "le coffre-fort, jamais dans le code source."),

    ("Erreur 403 lors de l'appel au service de paiement avec la clé "
    "[[CLE_API|sk_live_51HxY7kLmN0pQrStUvWxYz12]]. Vérifier les droits du compte."),

    ("Connexion suspecte détectée depuis l'adresse IPv6 [[IP|2001:db8:85a3::8a2e:370:7334]] "
    "le 22 juillet à 03 h 14."),

    ("Le jeton GitHub [[CLE_API|ghp_A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8]] a été révoqué après "
    "sa publication par erreur dans un dépôt public."),

    ("Pour le paiement en cryptomonnaie, envoyez les fonds à l'adresse Ethereum "
    "[[CRYPTO|0x122c0493ff25a73119b920cdca7f2b4baef9e31f]]."),

    ("Adresse Bitcoin pour les dons : [[CRYPTO|bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq]]. "
    "Merci pour votre soutien."),

    ("Bonjour [[NOM|Yao]], ton nouveau mot de passe Wi-Fi est [[MOT_DE_PASSE|Soleil#2025]] et "
    "l'adresse de la box est [[IP|192.168.1.1]]."),

    # --- Santé et assurances ---
    ("Patient : [[NOM|Aïcha Bamba]], née le [[DATE_NAISSANCE|7 juin 1979]]. Consultation du "
    "12 décembre pour suivi de traitement. Prochain rendez-vous le 9 janvier."),

    ("Madame, nous accusons réception de votre déclaration de sinistre du 18 mars. Votre "
    "conseiller, [[NOM|Pierre Lefèvre]], vous contactera au [[TELEPHONE|01 45 67 89 10]]."),

    ("Ordonnance établie pour M. [[NOM|Didier Zadi]], [[ADRESSE|25 boulevard Lagunaire, Plateau, Abidjan]]. "
    "Renouvelable trois mois."),

    ("Le centre de vaccination sera fermé du 24 au 26 décembre. Les rendez-vous sont reportés "
    "automatiquement."),

    ("Assuré : [[NOM|Nadia Haddad]]\nDate de naissance : [[DATE_NAISSANCE|02.04.1990]]\n"
    "Contact : [[EMAIL|nadia.haddad@laposte.net]]"),

    # --- Ressources humaines ---
    ("Nous avons le plaisir d'accueillir [[NOM|Seydou Keïta]] au poste de comptable. Son "
    "numéro professionnel est le [[TELEPHONE|+225 27 22 41 50 00]]."),

    ("Liste des absents du 3 février : [[NOM|Koffi Ange]], [[NOM|Sophie Girard]]. Merci de "
    "régulariser leurs justificatifs."),

    ("Le salarié s'engage à respecter la confidentialité des informations de l'employeur. "
    "Ce contrat prend effet le 1er septembre 2024."),

    ("Mutation de [[NOM|Hawa Sangaré]], domiciliée [[ADRESSE|7 rue Victor Hugo, 31000 Toulouse]], "
    "vers l'agence de Dakar à compter du 2 mai."),

    ("Bulletin de paie de mars 2024. Salarié : [[NOM|Emmanuel Gnagne]]. Né le "
    "[[DATE_NAISSANCE|30/11/1985]]. Salaire net : 650 000 FCFA."),

    # --- Messages et conversations ---
    ("Salut, c'est [[NOM|Moussa]] ! Mon nouveau numéro c'est le [[TELEPHONE|07 58 42 19 63]], "
    "enregistre-le. On se voit samedi ?"),

    ("Peux-tu transférer ce document à [[EMAIL|k.ouattara@entreprise.ci]] avant midi ? "
    "Il en a besoin pour la réunion de demain."),

    ("Rappel : la réunion de l'association aura lieu le 20 avril à Yamoussoukro. "
    "L'ordre du jour sera envoyé la veille."),

    ("Coucou [[NOM|Mariam]], voici l'adresse pour la fête : [[ADRESSE|Rue des Jardins, Riviera 3, Abidjan]]. "
    "Appelle-moi au [[TELEPHONE|+225 05 44 33 22 11]] si tu te perds."),

    ("Je vous écris au sujet de ma commande. Mon nom est [[NOM|Claire Rousseau]], mon "
    "téléphone [[TELEPHONE|+33 6 45 78 12 90]]."),

    ("La température à Abidjan atteindra 33 degrés cette semaine, avec des averses en fin de "
    "journée."),

    # --- Textes mixtes ---
    ("Dossier client\nNom : [[NOM|Traoré Ibrahima]]\nNé le : [[DATE_NAISSANCE|12/12/1992]]\n"
    "Adresse : [[ADRESSE|45 rue Paul Doumer, 33000 Bordeaux]]\nE-mail : [[EMAIL|itraore@gmail.com]]\n"
    "IBAN : [[IBAN|FR90 3000 3034 5200 0005 6789 044]]\nMot de passe espace client : [[MOT_DE_PASSE|Bdx_33!rue]]"),

    ("Suite au piratage, changez votre mot de passe. L'attaque venait de l'adresse "
    "[[IP|185.220.101.45]] et a visé le compte de [[NOM|Paul Kassi]]."),

    ("Voyageur : [[NOM|Assita Kaboré]], passeport n° [[PASSEPORT|B1234567]], vol du 18 août "
    "Ouagadougou - Paris. Contact d'urgence : [[TELEPHONE|+226 70 12 34 56]]."),

    ("Merci de régler la facture avant le 15/10. Coordonnées bancaires : "
    "[[IBAN|BE68 5390 0754 7034]]. Pour tout litige, contactez [[EMAIL|compta@sarl-baobab.com]]."),

    # --- Compléments : IBAN ---
    ("Pour recevoir le remboursement, merci de virer sur l'IBAN "
     "[[IBAN|ML03 D008 9017 0001 0021 2000 0447]] au nom de [[NOM|Boubacar Maïga]]."),

    ("Coordonnées bancaires de l'association : [[IBAN|BF22 BF04 2001 0000 0000 0000 0001]]. "
     "Merci de préciser « cotisation 2025 » dans le libellé."),

    "Mon IBAN a changé, voici le nouveau : [[IBAN|FR3910096000507123456789012]].",

    ("Facture n° 2024-0317 réglée par virement depuis le compte "
     "[[IBAN|CM21 1000 3001 0005 0000 0605 306]] le 17 mars."),

    ("Notre fournisseur marocain demande un paiement sur "
     "[[IBAN|MA64 0115 1900 0001 2050 0053 4921]] sous 30 jours."),

    # --- Compléments : cartes bancaires ---
    ("J'ai réglé l'abonnement avec la carte [[CARTE_BANCAIRE|4532-0151-1283-0366]], mais le "
     "service reste bloqué."),

    ("Numéro de carte : [[CARTE_BANCAIRE|2221 0012 3456 7896]], expiration 09/27, titulaire "
     "[[NOM|Rokia Dembélé]]."),

    "Le terminal a refusé la carte [[CARTE_BANCAIRE|6011110000990128]] pour fonds insuffisants.",

    ("Remboursement effectué sur la carte [[CARTE_BANCAIRE|5167 3200 2846 1507]] le 4 juin. "
     "Délai d'apparition : 3 à 5 jours."),

    ("Pour retirer au guichet, j'utilise ma carte [[CARTE_BANCAIRE|4921 8126 5431 0073]] et "
     "mon code PIN [[PIN|5068]]."),

    "Opposition faite sur la carte [[CARTE_BANCAIRE|5500 4987 6543 2109]] suite au vol du 2 juillet.",

    # --- Compléments : PIN ---
    "Votre nouveau code confidentiel : [[PIN|3381]]. Mémorisez-le puis détruisez ce courrier.",

    ("En cas d'oubli du code PIN [[PIN|920417]] de votre téléphone, contactez le service "
     "client."),

    "Le code PIN de ta carte SIM est [[PIN|2468]], le code PUK est dans le livret.",

    ("Merci de saisir le code confidentiel [[PIN|74120]] reçu par SMS pour valider "
     "l'opération."),

    "Carte agent : [[NOM|Abou Fofana]]\nPIN : [[PIN|8806]]\nBadge n° 4471",

    "Mon code PIN Orange Money est [[PIN|1793]], ne le donne à personne.",

    ("Courrier de la banque : votre code confidentiel provisoire est [[PIN|602915]]. Il expire "
     "dans 15 jours."),

    # --- Compléments : passeports ---
    "Numéro de passeport : [[PASSEPORT|19CI52741]], date d'expiration : 14/03/2029.",

    ("Le passeport [[PASSEPORT|22AB65432]] de Mme [[NOM|Salimata Konaté]] a été déclaré "
     "perdu."),

    ("Joindre la copie du passeport n° [[PASSEPORT|A01234567]] au dossier de demande de "
     "visa."),

    ("Passeport : [[PASSEPORT|P2457893]]\nNationalité : sénégalaise\nNom : [[NOM|Ndiaye]]\n"
     "Prénom : [[NOM|Cheikh]]"),

    "Pour l'enregistrement, présentez le passeport [[PASSEPORT|18FR44120]] au comptoir 12.",

    ("Renouvellement du passeport [[PASSEPORT|20BJ07733]] demandé le 6 janvier au "
     "consulat."),

    ("Identité du voyageur : [[NOM|Grace Mensah]], passeport ghanéen "
     "[[PASSEPORT|G1987654]]."),

    ("Fiche hôtel. Client : [[NOM|Hugo Lambert]], numéro de passeport : "
     "[[PASSEPORT|21KM30981]], arrivée le 3 août."),

    # --- Compléments : cryptomonnaies ---
    "Envoyez le paiement à l'adresse Bitcoin [[CRYPTO|1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa]].",

    "Portefeuille de réception : [[CRYPTO|3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy]] (BTC).",

    ("Retrait vers [[CRYPTO|bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4]] confirmé après "
     "3 validations."),

    "Mon adresse ETH : [[CRYPTO|0x71C7656EC7ab88b098defB751B7401B5f6d8976F]]",

    ("Le contrat a reçu 2 ETH depuis [[CRYPTO|0xde0B295669a9FD93d5F28D9Ec85E40f4cb697BAe]] "
     "le 11 avril."),

    ("Pour les dons en USDT (réseau Ethereum) : "
     "[[CRYPTO|0xAb5801a7D398351b8bE11C439e05C5B3259aeC9B]]."),

    ("Transaction suspecte : 0,5 BTC envoyés depuis "
     "[[CRYPTO|1BoatSLRHtKNngkdXEeobR76b53LETtpyT]]."),

    # --- Compléments : clés API ---
    ("Clé Google Maps : [[CLE_API|AIzaSyA1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q]], à restreindre "
     "au domaine du site."),

    ("Le bot Slack utilise le jeton "
     "[[CLE_API|xoxb-284719305512-3917204856123-Hq8LmZp2RtYv5WcXn7Bk4Jsd]]."),

    "Variable d'environnement : STRIPE_KEY=[[CLE_API|sk_test_4eC39HqLyjWDarjtT1zdp7dc]]",

    ("Authorization: Bearer [[CLE_API|eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
     "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkF3YSJ9.Xk3vQ2pL8sR1tY6uW0zA5bC7dE9fG2hJ4kM6nP8qS0U]]"),

    "api_key = [[CLE_API|9f8e7d6c5b4a39281706f5e4d3c2b1a0]] (à ne pas versionner).",

    ("Nouvelle clé OpenAI générée : "
     "[[CLE_API|sk-proj-Ab12Cd34Ef56Gh78Ij90Kl12Mn34Op56Qr78St90]]."),

    "Token d'accès au dépôt GitLab : [[CLE_API|glpat-x2Yb7KqP9mZr4Tn8Wd3F]].",

    # --- Compléments : adresses IP ---
    ("Journal : connexion refusée depuis [[IP|172.16.254.1]] à 23:41, puis depuis "
     "[[IP|10.0.0.5]] à 23:43."),

    "Le routeur de l'agence d'Abidjan a l'adresse publique [[IP|197.159.200.12]].",

    "Adresse IPv6 du serveur DNS : [[IP|2001:0db8:0000:0000:0000:ff00:0042:8329]].",

    "Interface locale de la machine : [[IP|fe80::1ff:fe23:4567:890a]].",

    # --- Compléments : mots de passe ---
    ("Ton mdp provisoire est [[MOT_DE_PASSE|Temp-7741xq]], tu devras le changer à la première "
     "connexion."),

    "Identifiant : kone.m / Mot de passe : [[MOT_DE_PASSE|Bouake@1987]]",

    ("Le mot de passe du coffre-fort numérique est [[MOT_DE_PASSE|v9!Rt#2LmQ]] ; ne l'écris "
     "nulle part."),

    "Wi-Fi invités : réseau HOTEL_GUEST, mot de passe [[MOT_DE_PASSE|Bienvenue2025]].",

    "Password : [[MOT_DE_PASSE|Xa7$kP0w]] (compte administrateur)",

    ("J'ai oublié mon mot de passe, l'ancien était [[MOT_DE_PASSE|Chelsea_10]], je "
     "crois."),

    # --- Compléments : textes mixtes ---
    ("Inscription validée pour [[NOM|Aya Kouakou]], née le [[DATE_NAISSANCE|5 mai 2001]], "
     "domiciliée [[ADRESSE|Résidence Les Palmiers, Bâtiment B, Yopougon, Abidjan]]. "
     "Confirmation envoyée à [[EMAIL|aya.kouakou@outlook.fr]]."),

    ("Né le [[DATE_NAISSANCE|19/08/1976]], M. [[NOM|René Faure]] habite "
     "[[ADRESSE|3 impasse des Tilleuls, 44000 Nantes]] ; son courriel est "
     "[[EMAIL|rene.faure76@free.fr]]. Il paie aussi en cryptomonnaie via "
     "[[CRYPTO|0x5aAeb6053F3E94C9b9A09f33669435E7Ef1BeAed]]."),

    # --- Pièges : rien à masquer ---
    ("Commande n° 4970 1012 3456 7890 expédiée le 2 mai. Code postal de livraison : 75011, "
     "ticket de caisse 4821."),

    ("La version 3.2 du logiciel corrige le bug 1029. Le build 20240517 est disponible sur le "
     "serveur de test."),

    ("Le code de la porte d'entrée a été changé, demandez-le à l'accueil. Réunion en salle 204 "
     "à 14 h."),
]


def parse_annotated(texte_annote: str) -> tuple[str, list[dict]]:
    """Retire les marques [[CATEGORIE|valeur]] et retourne le texte et ses entités."""
    morceaux, entites, position, fin_marque = [], [], 0, 0
    for marque in MARQUE.finditer(texte_annote):
        avant = texte_annote[fin_marque:marque.start()]
        morceaux.append(avant)
        position += len(avant)
        valeur = marque.group(2)
        entites.append({"start": position, "end": position + len(valeur), "label": marque.group(1)})
        morceaux.append(valeur)
        position += len(valeur)
        fin_marque = marque.end()
    morceaux.append(texte_annote[fin_marque:])
    return "".join(morceaux), entites


def build_manual_test() -> list[dict]:
    """Construit le test manuel au format commun (source « manuel »)."""
    exemples = []
    for index, texte_annote in enumerate(TEXTES_ANNOTES):
        texte, entites = parse_annotated(texte_annote)
        exemples.append({"id": f"manuel_{index:03d}", "source": "manuel", "text": texte, "entities": entites})
    return exemples
