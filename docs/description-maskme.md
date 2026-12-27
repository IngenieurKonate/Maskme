# Maskme : cacher ses informations personnelles avant de parler à une IA

## Le problème

Chaque jour, des millions de personnes copient des textes dans ChatGPT ou d'autres assistants : un e-mail à reformuler, un contrat à résumer, une lettre à corriger. Ces textes contiennent souvent des informations personnelles, comme un nom, une adresse, un numéro de téléphone ou même un mot de passe. Une fois envoyées, ces informations quittent l'ordinateur et partent chez une entreprise extérieure. On ne sait plus vraiment ce qu'elles deviennent.

## La solution

Maskme est un outil qui relit le texte **sur votre propre ordinateur**, avant qu'il soit envoyé. Il repère les informations personnelles et les remplace par des étiquettes neutres.

> **Avant :** Bonjour, je suis Marie Dupont, joignable au 06 12 34 56 78 ou à marie.dupont@mail.fr.
>
> **Après :** Bonjour, je suis [NOM_1], joignable au [TEL_1] ou à [EMAIL_1].

Le texte masqué garde tout son sens : l'assistant peut toujours aider, mais il ne voit plus qui vous êtes. Quand sa réponse revient, Maskme remet automatiquement les vraies informations à leur place, toujours sur votre ordinateur.

Maskme reconnaît 13 types d'informations : noms, adresses, e-mails, téléphones, dates de naissance et mots de passe, mais aussi numéros de carte bancaire, IBAN, numéros de passeport, codes PIN, adresses IP, adresses de cryptomonnaie et clés d'accès à des services en ligne. Pour cela, il combine une intelligence artificielle entraînée sur des dizaines de milliers de textes en français, et des vérifications automatiques pour les numéros qui suivent un format précis.

## Les résultats

- Sur des textes qu'il n'avait jamais vus pendant son apprentissage, Maskme obtient un score de **96 sur 100** pour retrouver les informations personnelles.
- Sur des textes que nous avons écrits nous-mêmes, plus variés et plus proches de la vie réelle, il cache **99 % des informations personnelles**.
- Le masquage fonctionne sur un ordinateur portable ordinaire, sans carte graphique et sans connexion à un service extérieur, en environ 2 secondes pour une page de texte.

---

**Équipe :** Sylla Karamo et Konate Bachirou · Projet de fin de module NLP · BDIA 3

**Ressources du projet :**

- **Essayer Maskme en ligne** : [maskme-452916329582.europe-west1.run.app](https://maskme-452916329582.europe-west1.run.app/)
- **Vidéo de démonstration** : [youtu.be/kdPAKauuWBc](https://youtu.be/kdPAKauuWBc)
- **Code et documentation** : [github.com/IngenieurKonate/Maskme](https://github.com/IngenieurKonate/Maskme)
- **Modèle sur Hugging Face** : [huggingface.co/bachirou14/maskme-camembert-pii-fr](https://huggingface.co/bachirou14/maskme-camembert-pii-fr)
