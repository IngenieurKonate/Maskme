"""Détecteur à règles (tâche K4, PRD 4 et 12.4).

Neuf catégories au format bien défini : les 7 de RULE_CATEGORIES, plus MOT_DE_PASSE et EMAIL,
que le modèle manque parfois. Chaque règle cherche des candidats avec une expression régulière,
puis les vérifie quand un contrôle existe : Luhn pour les cartes, modulo 97 pour les IBAN,
somme de contrôle pour les adresses crypto. Le score vaut toujours 1.0.

Quand deux règles visent le même passage, la plus sûre l'emporte : l'ordre de RULES va de la
plus sûre à la moins sûre.
"""

import hashlib
import ipaddress
import math
import re
from collections import Counter
from collections.abc import Callable, Iterator

from src.models.detector import Detector, Entity

Span = tuple[int, int]

# --- IBAN : format, puis modulo 97 ------------------------------------------------------------

IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]){11,30}\b")


def _iban_ok(compact: str) -> bool:
    if not 15 <= len(compact) <= 34:
        return False
    chiffres = "".join(str(int(c, 36)) for c in compact[4:] + compact[:4])  # A=10 ... Z=35
    return int(chiffres) % 97 == 1


def find_iban(text: str) -> Iterator[Span]:
    for m in IBAN.finditer(text):
        # L'expression peut avaler un mot en majuscules qui suit (« ... 189 EUR ») :
        # on raccourcit groupe par groupe jusqu'à un IBAN valide.
        groupes = re.split(r"[ \u00a0]", m.group())
        for fin in range(len(groupes), 0, -1):
            valeur = " ".join(groupes[:fin])
            if _iban_ok(valeur.replace(" ", "")):
                yield m.start(), m.start() + len(valeur)
                break


# --- Carte bancaire : 13 à 19 chiffres, puis Luhn ---------------------------------------------

# Pas collé à des lettres : sinon les chiffres d'une adresse 0x... passeraient pour une carte
CARTE = re.compile(r"(?<![\w-])\d(?:[ -]?\d){12,18}(?!\w)")


def _luhn_ok(chiffres: str) -> bool:
    total = 0
    for rang, c in enumerate(reversed(chiffres)):
        n = int(c)
        if rang % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def find_card(text: str) -> Iterator[Span]:
    for m in CARTE.finditer(text):
        # Le candidat peut coller deux nombres (« 4970 1012 3456 7893 2 fois ») : on essaie
        # toutes les suites de groupes, de la plus longue à la plus courte.
        groupes = [(g.start(), g.end()) for g in re.finditer(r"\d+", m.group())]
        for taille in range(len(groupes), 0, -1):
            trouve = False
            for i in range(len(groupes) - taille + 1):
                debut, fin = groupes[i][0], groupes[i + taille - 1][1]
                chiffres = re.sub(r"\D", "", m.group()[debut:fin])
                # Les numéros de carte commencent par 2 à 6 (Mastercard, Amex, Visa, Discover...)
                if 13 <= len(chiffres) <= 19 and chiffres[0] in "23456" and _luhn_ok(chiffres):
                    yield m.start() + debut, m.start() + fin
                    trouve = True
                    break
            if trouve:
                break


# --- Adresses crypto : Ethereum, Bitcoin et Litecoin ------------------------------------------

ETHEREUM = re.compile(r"(?<!\w)0x[0-9a-fA-F]{40}(?!\w)")
BASE58 = re.compile(r"(?<!\w)[13LM][1-9A-HJ-NP-Za-km-z]{25,34}(?!\w)")  # anciennes adresses
BECH32 = re.compile(r"(?<!\w)(?:bc|ltc|tb)1[02-9ac-hj-np-z]{8,87}(?!\w)", re.IGNORECASE)

ALPHABET_58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
ALPHABET_32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def _base58_ok(adresse: str) -> bool:
    # 25 octets : version, 20 octets d'empreinte, 4 octets de contrôle (double SHA-256)
    n = 0
    for c in adresse:
        n = n * 58 + ALPHABET_58.index(c)
    zeros = len(adresse) - len(adresse.lstrip("1"))
    brut = b"\0" * zeros + n.to_bytes((n.bit_length() + 7) // 8, "big")
    if len(brut) != 25:
        return False
    controle = hashlib.sha256(hashlib.sha256(brut[:-4]).digest()).digest()[:4]
    return controle == brut[-4:]


def _bech32_ok(adresse: str) -> bool:
    # Algorithme de référence des BIP 173 (bech32) et BIP 350 (bech32m)
    adresse = adresse.lower()
    prefixe, _, donnees = adresse.rpartition("1")
    valeurs = ([ord(c) >> 5 for c in prefixe] + [0] + [ord(c) & 31 for c in prefixe]
               + [ALPHABET_32.index(c) for c in donnees])
    generateur = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    controle = 1
    for v in valeurs:
        haut = controle >> 25
        controle = (controle & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            if (haut >> i) & 1:
                controle ^= generateur[i]
    return controle in (1, 0x2BC830A3)


def find_crypto(text: str) -> Iterator[Span]:
    yield from (m.span() for m in ETHEREUM.finditer(text))
    yield from (m.span() for m in BASE58.finditer(text) if _base58_ok(m.group()))
    yield from (m.span() for m in BECH32.finditer(text) if _bech32_ok(m.group()))


# --- E-mail -----------------------------------------------------------------------------------

EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}(?![\w-])")


def find_email(text: str) -> Iterator[Span]:
    yield from (m.span() for m in EMAIL.finditer(text))


# --- Clé d'API : préfixes connus, mot-clé, ou chaîne très aléatoire ---------------------------

CLE_PREFIXE = re.compile(
    r"(?<![\w-])(?:"
    r"AKIA[0-9A-Z]{16}"                                 # AWS
    r"|AIza[0-9A-Za-z_-]{35}"                           # Google
    r"|(?:sk|pk|rk)_(?:live|test)_[0-9A-Za-z]{10,}"     # Stripe
    r"|sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}"            # OpenAI, Anthropic
    r"|xox[abposr]-[A-Za-z0-9-]{10,}"                   # Slack
    r"|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}"   # GitHub
    r"|glpat-[A-Za-z0-9_-]{20,}"                        # GitLab
    r"|eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}"              # jeton JWT
    r")(?![\w-])"
)
# Le mot-clé, puis la valeur : « api_key = ... », « token : ... », « la clé API est ... »
CLE_MOT = re.compile(
    r"(?i:\b(?:api[_ -]?key|apikey|secret|token|bearer|cl[ée]\s+(?:d['’]\s*|de\s+l['’]\s*)?api)"
    r"|\b[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET))"           # variable d'environnement : MY_SECRET=
    r"\s*(?:[:=]|est|vaut)?\s*[\"']?"
    r"([A-Za-z0-9_\-./+=]{16,})"
)
ALEATOIRE = re.compile(r"(?<![\w/.-])[A-Za-z0-9_-]{32,}(?![\w/.-])")


def find_api_key(text: str) -> Iterator[Span]:
    yield from (m.span() for m in CLE_PREFIXE.finditer(text))
    for m in CLE_MOT.finditer(text):
        valeur = m.group(1)
        if re.search(r"\d", valeur) and re.search(r"[A-Za-z]", valeur):
            yield m.span(1)


def _entropie(valeur: str) -> float:
    """Bits d'information par caractère : environ 6 pour une clé aléatoire, 3 à 4 pour un mot."""
    return -sum(n / len(valeur) * math.log2(n / len(valeur)) for n in Counter(valeur).values())


def find_random_key(text: str) -> Iterator[Span]:
    # Dernier recours, sans mot-clé : 32 caractères ou plus, minuscules, majuscules et chiffres
    # mélangés. Une empreinte en hexadécimal (pas de majuscules) n'est pas visée.
    for m in ALEATOIRE.finditer(text):
        v = m.group()
        if (re.search(r"[a-z]", v) and re.search(r"[A-Z]", v) and re.search(r"\d", v)
                and _entropie(v) >= 4.2):
            yield m.span()


# --- Adresse IP : IPv4 et IPv6 ----------------------------------------------------------------

OCTET = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
IPV4 = re.compile(rf"(?<![\d.]){OCTET}(?:\.{OCTET}){{3}}(?!\d|\.\d)")
IPV6 = re.compile(r"(?<![\w:.])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![\w:])")


def find_ip(text: str) -> Iterator[Span]:
    yield from (m.span() for m in IPV4.finditer(text))
    for m in IPV6.finditer(text):
        try:
            ipaddress.IPv6Address(m.group())
        except ValueError:
            continue  # une heure comme 12:30:45 n'est pas une adresse valide
        if m.group() != "::":
            yield m.span()


# --- Passeport et code PIN : un nombre précédé d'un mot-clé -----------------------------------

PASSEPORT_MOT = re.compile(r"\b(?:passeports?|passport)\b", re.IGNORECASE)
PASSEPORT = re.compile(r"(?<!\w)(?=[A-Z0-9]*\d)[A-Z0-9]{6,9}(?!\w)")
PIN_MOT = re.compile(r"\b(?:code\s+pin|pin|code\s+confidentiel|code\s+secret)\b", re.IGNORECASE)
PIN = re.compile(r"(?<![\w.,/])\d{4,6}(?!\w|[.,/:]\d)")


def _after_keyword(text: str, mot: re.Pattern, valeur: re.Pattern, portee: int) -> Iterator[Span]:
    """Première valeur trouvée peu après le mot-clé, sans changer de ligne."""
    for m in mot.finditer(text):
        fenetre = text[m.end():m.end() + portee].split("\n")[0]
        trouve = valeur.search(fenetre)
        if trouve:
            yield m.end() + trouve.start(), m.end() + trouve.end()


def find_passport(text: str) -> Iterator[Span]:
    yield from _after_keyword(text, PASSEPORT_MOT, PASSEPORT, 40)


def find_pin(text: str) -> Iterator[Span]:
    yield from _after_keyword(text, PIN_MOT, PIN, 30)


# --- Mot de passe : le premier mot qui en a l'air, juste après le mot-clé ---------------------

MDP_MOT = re.compile(r"\b(?:mots? de passe|mdp|password|passwd|pwd)\b", re.IGNORECASE)
DATE = re.compile(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}")
SYMBOLE = re.compile(r"[!@#$%^&*_+=?~§€£<>|\\/]")


def _looks_like_password(mot: str) -> bool:
    # Au moins 6 caractères avec un chiffre ou un symbole : écarte « oublié », « Wi-Fi »,
    # « coffre-fort » (le tiret seul ne compte pas) et les dates.
    return (6 <= len(mot) <= 64 and not DATE.fullmatch(mot)
            and bool(re.search(r"\d", mot) or SYMBOLE.search(mot)))


def find_password(text: str) -> Iterator[Span]:
    for m in MDP_MOT.finditer(text):
        fenetre = text[m.end():m.end() + 60].split("\n")[0]
        for rang, mot in enumerate(re.finditer(r"\S+", fenetre)):
            if rang == 8:
                break
            debut, fin = mot.span()
            while debut < fin and fenetre[debut] in "\"'«(":
                debut += 1
            while fin > debut and fenetre[fin - 1] in ".,;:)»\"'":
                fin -= 1
            if _looks_like_password(fenetre[debut:fin]):
                yield m.end() + debut, m.end() + fin
                break


# --- Le détecteur -----------------------------------------------------------------------------

# De la règle la plus sûre à la moins sûre. Un IBAN contient des suites de chiffres qui
# peuvent passer le contrôle de Luhn : il passe donc avant la carte. Un e-mail placé après
# « mot de passe » reste un e-mail.
RULES: list[tuple[str, Callable[[str], Iterator[Span]]]] = [
    ("IBAN", find_iban),
    ("CARTE_BANCAIRE", find_card),
    ("CRYPTO", find_crypto),
    ("EMAIL", find_email),
    ("CLE_API", find_api_key),
    ("IP", find_ip),
    ("PASSEPORT", find_passport),
    ("PIN", find_pin),
    ("MOT_DE_PASSE", find_password),
    ("CLE_API", find_random_key),
]


class RulesDetector(Detector):
    """Détecteur des 9 catégories à format défini (7 + MOT_DE_PASSE et EMAIL)."""

    def detect(self, text: str) -> list[Entity]:
        candidats = sorted(
            (rang, -(fin - debut), debut, fin, label)
            for rang, (label, trouver) in enumerate(RULES)
            for debut, fin in trouver(text)
        )
        retenus: list[tuple[int, int, str]] = []
        for _, _, debut, fin, label in candidats:
            if all(fin <= d or debut >= f for d, f, _ in retenus):
                retenus.append((debut, fin, label))
        return [Entity(start=d, end=f, label=label, text=text[d:f], score=1.0)
                for d, f, label in sorted(retenus)]
