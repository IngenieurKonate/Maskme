// Maskme : la page. Elle affiche et transmet les gestes de l'utilisateur ; la détection,
// les étiquettes et la table de correspondance restent dans le serveur Python local.
"use strict";

const $ = (id) => document.getElementById(id);
const app = $("app");
let mode = "document";

// --- Outils -------------------------------------------------------------------------------

async function api(method, path, body) {
  const options = { method, headers: {} };
  if (body instanceof FormData) {
    options.body = body;
  } else if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const reponse = await fetch(path, options);
  const donnees = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    const erreur = new Error(path);
    erreur.status = reponse.status;
    erreur.detail = donnees.detail;
    throw erreur;
  }
  return donnees;
}

function messageDe(erreur) {
  const d = erreur.detail;
  return typeof d === "string" ? d : (d && d.message) || "Une erreur est survenue.";
}

function el(tag, classe, texte) {
  const n = document.createElement(tag);
  if (classe) n.className = classe;
  if (texte !== undefined) n.textContent = texte;
  return n;
}

let minuteurToast;
function toast(texte) {
  const t = $("toast");
  t.textContent = texte;
  t.hidden = false;
  clearTimeout(minuteurToast);
  minuteurToast = setTimeout(() => { t.hidden = true; }, 1800);
}

// Une même valeur, malgré les majuscules ou les espaces en trop (comme côté Python)
const norm = (v) => v.split(/\s+/).filter(Boolean).join(" ").toLowerCase();

// --- Sélecteur de mode ----------------------------------------------------------------------

function changerMode(nouveau) {
  mode = nouveau;
  app.dataset.mode = nouveau;
  document.querySelectorAll(".segment").forEach((b) => {
    b.setAttribute("aria-pressed", String(b.dataset.mode === nouveau));
  });
  $("document").hidden = nouveau !== "document";
  $("conversation").hidden = nouveau !== "conversation";
  fermerDetail();
  $("masquer-selection").hidden = true;
  if (nouveau === "conversation") $("message").focus();
}
document.querySelectorAll(".segment").forEach((b) => {
  b.addEventListener("click", () => changerMode(b.dataset.mode));
});

// ============================================================================================
// Mode Document
// ============================================================================================

const original = $("original");
const masquee = $("masquee");
let doc = null; // dernière vue renvoyée par le serveur

function montrerVide(titre = "Collez un texte, ou déposez un fichier", indication = ".txt ou .pdf") {
  doc = null;
  $("depot-titre").textContent = titre;
  $("depot-indication").textContent = indication;
  $("depot").classList.remove("survol");
  $("doc-vide").hidden = false;
  $("doc-relecture").hidden = true;
  fermerDetail();
}

function montrerEnCours(texte) {
  // Le texte s'affiche tout de suite ; la version masquée reste pâle jusqu'à la réponse.
  $("doc-vide").hidden = true;
  $("doc-relecture").hidden = false;
  original.textContent = texte;
  masquee.textContent = texte;
  masquee.classList.add("en-cours");
  $("decompte").replaceChildren();
}

async function masquerTexte(texte) {
  montrerEnCours(texte);
  try {
    afficher(await api("POST", "/api/document", { text: texte }), true);
  } catch (erreur) {
    montrerVide();
    toast(messageDe(erreur));
  }
}

async function masquerFichier(fichier) {
  const formulaire = new FormData();
  formulaire.append("file", fichier);
  $("depot-titre").textContent = "Lecture du fichier…";
  $("depot-indication").textContent = fichier.name;
  try {
    afficher(await api("POST", "/api/document/file", formulaire), true);
  } catch (erreur) {
    if (erreur.detail && erreur.detail.code === "pdf_sans_texte") {
      montrerVide("Ce PDF ne contient pas de texte lisible",
        "C'est sans doute un scan. Copiez son texte et collez-le ici.");
    } else {
      montrerVide(messageDe(erreur), ".txt ou .pdf");
    }
  }
}

// Découpe le texte en morceaux : le texte ordinaire, et une fabrique pour chaque entité.
function morceaux(vue, entite) {
  const sortie = [];
  let position = 0;
  vue.entities.forEach((e) => {
    if (e.start > position) sortie.push(document.createTextNode(vue.text.slice(position, e.start)));
    sortie.push(entite(e, vue.text.slice(e.start, e.end)));
    position = e.end;
  });
  if (position < vue.text.length) sortie.push(document.createTextNode(vue.text.slice(position)));
  return sortie;
}

function afficher(vue, anime = false) {
  doc = vue;
  $("doc-vide").hidden = true;
  $("doc-relecture").hidden = false;
  masquee.classList.remove("en-cours");

  // À gauche, les données en ambre. Un clic les laisse en clair.
  original.replaceChildren(...morceaux(vue, (e, valeur) => {
    const s = el("span", "expose" + (e.kept ? " laisse" : "") + (anime ? " eteint" : ""), valeur);
    s.dataset.tag = e.tag;
    s.dataset.tip = e.kept ? "Cliquer pour masquer" : "Cliquer pour laisser en clair";
    return s;
  }));

  // À droite, les étiquettes, qui arrivent l'une après l'autre (110 ms d'écart).
  let rang = 0;
  masquee.replaceChildren(...morceaux(vue, (e, valeur) => {
    if (e.kept) return document.createTextNode(valeur);
    const s = el("span", "etiquette" + (anime ? " entre" : ""), e.tag);
    s.dataset.tip = valeur; // à l'écran seulement : le texte copié garde l'étiquette
    if (anime) s.style.animationDelay = `${rang++ * 110}ms`;
    return s;
  }));

  if (anime) {
    // Deux images plus tard : le navigateur a dessiné l'état éteint, la transition peut jouer.
    requestAnimationFrame(() => requestAnimationFrame(() => {
      original.querySelectorAll(".eteint").forEach((s) => s.classList.remove("eteint"));
    }));
  }
  afficherDecompte(vue);
  if (!$("detail").hidden) afficherDetail(vue);
}

function pluriel(n, mot) {
  return `${n} ${mot}${n > 1 ? "s" : ""}`;
}

function afficherDecompte(vue) {
  const zone = $("decompte");
  if (!vue.rows.length) {
    const gras = el("b", "", "Aucune donnée personnelle repérée");
    zone.replaceChildren(gras, " · sélectionnez un mot pour le masquer");
    return;
  }
  const masquees = vue.rows.filter((r) => !r.kept).length;
  const enClair = vue.rows.length - masquees;
  const bouton = el("button", "ouvrir-detail");
  bouton.setAttribute("aria-expanded", String(!$("detail").hidden));
  bouton.append(el("span", "", `${pluriel(masquees, "donnée")} ${masquees > 1 ? "masquées" : "masquée"}`));
  if (enClair) bouton.append(` · ${enClair} en clair`);
  bouton.insertAdjacentHTML("beforeend",
    '<svg aria-hidden="true" width="10" height="10" viewBox="0 0 10 10" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2 6.5 5 3.5l3 3"/></svg>');
  bouton.addEventListener("click", (evt) => {
    evt.stopPropagation();
    if ($("detail").hidden) {
      afficherDetail(doc);
      $("detail").hidden = false;
    } else {
      fermerDetail();
    }
    afficherDecompte(doc);
  });
  zone.replaceChildren(bouton);
}

// La liste des données (exigence F5) : chaque ligne permet le geste inverse.
function afficherDetail(vue) {
  const detail = $("detail");
  const masquees = vue.rows.filter((r) => !r.kept);
  const enClair = vue.rows.filter((r) => r.kept);
  const contenu = [];

  const ligne = (r) => {
    const li = el("li", "ligne" + (r.kept ? " en-clair" : ""));
    const gauche = el("span");
    gauche.append(r.kept ? el("span", "categorie", r.label) : el("span", "etiquette", r.tag));
    const valeur = el("span", "valeur", r.value);
    if (r.manual) valeur.append(el("span", "note", "ajoutée à la main"));
    const action = el("button", "", r.kept ? "Masquer" : "Laisser en clair");
    action.addEventListener("click", () => basculer(r.tag));
    li.append(gauche, valeur, action);
    return li;
  };

  if (masquees.length) {
    const ul = el("ul");
    ul.append(...masquees.map(ligne));
    contenu.push(el("h3", "", "Masquées"), ul);
  }
  if (masquees.length && enClair.length) contenu.push(el("hr"));
  if (enClair.length) {
    const ul = el("ul");
    ul.append(...enClair.map(ligne));
    contenu.push(el("h3", "", "En clair"), ul);
  }
  detail.replaceChildren(...contenu);
}

function fermerDetail() {
  $("detail").hidden = true;
  const bouton = document.querySelector(".ouvrir-detail");
  if (bouton) bouton.setAttribute("aria-expanded", "false");
}

async function basculer(tag) {
  try {
    afficher(await api("POST", "/api/document/toggle", { tag }));
  } catch (erreur) {
    toast(messageDe(erreur));
  }
}

original.addEventListener("click", (evt) => {
  const donnee = evt.target.closest(".expose");
  if (donnee && window.getSelection().isCollapsed) basculer(donnee.dataset.tag);
});

// Masquer un mot oublié : on le sélectionne, un bouton « Masquer » apparaît au-dessus.
function selectionDansOriginal() {
  const selection = window.getSelection();
  if (!selection.rangeCount || selection.isCollapsed) return null;
  const zone = selection.getRangeAt(0);
  if (!original.contains(zone.startContainer) || !original.contains(zone.endContainer)) return null;
  // Le texte affiché à gauche est exactement le texte original : la longueur de ce qui précède
  // la sélection donne donc sa position dans le texte.
  const avant = document.createRange();
  avant.setStart(original, 0);
  avant.setEnd(zone.startContainer, zone.startOffset);
  const start = avant.toString().length;
  return { start, end: start + zone.toString().length, rect: zone.getBoundingClientRect() };
}

original.addEventListener("mouseup", () => {
  setTimeout(() => {
    const s = selectionDansOriginal();
    const bouton = $("masquer-selection");
    if (!s || !s.rect.width) { bouton.hidden = true; return; }
    bouton.style.left = `${s.rect.left + s.rect.width / 2}px`;
    bouton.style.top = `${s.rect.top}px`;
    bouton.hidden = false;
  });
});

document.addEventListener("selectionchange", () => {
  if (window.getSelection().isCollapsed) $("masquer-selection").hidden = true;
});

// mousedown et non click : sinon la sélection disparaît avant qu'on ait pu la lire
$("masquer-selection").addEventListener("mousedown", async (evt) => {
  evt.preventDefault();
  const s = selectionDansOriginal();
  $("masquer-selection").hidden = true;
  if (!s) return;
  window.getSelection().removeAllRanges();
  try {
    afficher(await api("POST", "/api/document/mask", { start: s.start, end: s.end }));
  } catch (erreur) {
    toast(messageDe(erreur));
  }
});

$("copier").addEventListener("click", async () => {
  await navigator.clipboard.writeText(doc.masked);
  toast("Texte masqué copié");
});

$("telecharger").addEventListener("click", () => {
  const lien = el("a");
  lien.href = URL.createObjectURL(new Blob([doc.masked], { type: "text/plain;charset=utf-8" }));
  lien.download = doc.name ? `${doc.name.replace(/\.[^.]+$/, "")}-masque.txt` : "texte-masque.txt";
  lien.click();
  setTimeout(() => URL.revokeObjectURL(lien.href), 1000);
});

$("effacer").addEventListener("click", async () => {
  await api("DELETE", "/api/document");
  montrerVide();
});

// Coller : le masquage part tout seul, sans bouton « Masquer ».
document.addEventListener("paste", (evt) => {
  if (mode !== "document" || $("doc-vide").hidden) return;
  const fichier = evt.clipboardData.files[0];
  const texte = evt.clipboardData.getData("text/plain");
  if (fichier) {
    evt.preventDefault();
    masquerFichier(fichier);
  } else if (texte.trim()) {
    evt.preventDefault();
    masquerTexte(texte);
  }
});

$("depot").addEventListener("click", () => $("fichier").click());
$("fichier").addEventListener("change", () => {
  const fichier = $("fichier").files[0];
  $("fichier").value = "";
  if (fichier) masquerFichier(fichier);
});

// Glisser-déposer : la zone passe à l'indigo pendant le survol.
let profondeur = 0; // dragenter et dragleave arrivent aussi pour chaque élément intérieur
let avantGlisser = null;
const porteDesFichiers = (evt) => [...evt.dataTransfer.types].includes("Files");

$("document").addEventListener("dragenter", (evt) => {
  if (!porteDesFichiers(evt)) return;
  evt.preventDefault();
  if (profondeur++ > 0) return;
  avantGlisser = { relecture: !$("doc-relecture").hidden, titre: $("depot-titre").textContent,
    indication: $("depot-indication").textContent };
  $("doc-relecture").hidden = true;
  $("doc-vide").hidden = false;
  $("depot").classList.add("survol");
  $("depot-titre").textContent = "Déposez pour masquer";
  const nom = evt.dataTransfer.files[0] && evt.dataTransfer.files[0].name;
  $("depot-indication").textContent = nom || ".txt ou .pdf";
});
$("document").addEventListener("dragover", (evt) => {
  if (porteDesFichiers(evt)) evt.preventDefault();
});
$("document").addEventListener("dragleave", () => {
  if (--profondeur > 0 || !avantGlisser) return;
  $("depot").classList.remove("survol");
  $("depot-titre").textContent = avantGlisser.titre;
  $("depot-indication").textContent = avantGlisser.indication;
  if (avantGlisser.relecture) {
    $("doc-vide").hidden = true;
    $("doc-relecture").hidden = false;
  }
});
$("document").addEventListener("drop", (evt) => {
  evt.preventDefault();
  profondeur = 0;
  $("depot").classList.remove("survol");
  const fichier = evt.dataTransfer.files[0];
  if (fichier) masquerFichier(fichier);
});
// Un fichier lâché à côté ne doit pas remplacer la page
window.addEventListener("dragover", (evt) => evt.preventDefault());
window.addEventListener("drop", (evt) => evt.preventDefault());

document.addEventListener("click", (evt) => {
  if (!$("detail").hidden && !$("detail").contains(evt.target)) {
    fermerDetail();
    if (doc) afficherDecompte(doc);
  }
});

// ============================================================================================
// Mode Conversation
// ============================================================================================

const champ = $("message");
const miroir = $("miroir");
const fil = $("fil");
let brouillon = { text: "", entities: [] }; // données repérées pendant la frappe
let enClair = new Set(); // valeurs (normalisées) que l'utilisateur laisse en clair
let conversation = { messages: [], waiting: false };
let occupe = false;
let echec = null;
let vueLlm = false;
let altTenu = false;

// Après une frappe, les positions repérées plus loin dans le texte se décalent : on les
// recale sans attendre le serveur, pour que l'ambre ne saute pas d'un mot à l'autre.
function recaler(ancien, nouveau, entites) {
  let debut = 0;
  while (debut < ancien.length && debut < nouveau.length && ancien[debut] === nouveau[debut]) debut++;
  let fin = 0;
  while (fin < ancien.length - debut && fin < nouveau.length - debut
    && ancien[ancien.length - 1 - fin] === nouveau[nouveau.length - 1 - fin]) fin++;
  const finModifiee = ancien.length - fin;
  const ecart = nouveau.length - ancien.length;
  return entites
    .filter((e) => e.end <= debut || e.start >= finModifiee)
    .map((e) => (e.start >= finModifiee ? { ...e, start: e.start + ecart, end: e.end + ecart } : e));
}

function dessinerMiroir() {
  const texte = champ.value;
  const sortie = [];
  let position = 0;
  brouillon.entities.forEach((e) => {
    if (e.start > position) sortie.push(document.createTextNode(texte.slice(position, e.start)));
    sortie.push(el("span", "expose" + (enClair.has(norm(e.text)) ? " laisse" : ""), texte.slice(e.start, e.end)));
    position = e.end;
  });
  // Le caractère invisible garde la dernière ligne vide à la même hauteur que dans le champ
  sortie.push(document.createTextNode(texte.slice(position) + "\u200b"));
  miroir.replaceChildren(...sortie);
  miroir.scrollTop = champ.scrollTop;

  const valeurs = new Set(brouillon.entities.map((e) => norm(e.text)));
  const masquees = [...valeurs].filter((v) => !enClair.has(v)).length;
  const laissees = valeurs.size - masquees;
  let indication = "";
  if (texte.trim() && masquees === 1) {
    indication = "1 donnée sera masquée à l'envoi · cliquez dessus pour la laisser en clair";
  } else if (texte.trim() && masquees > 1) {
    indication = `${masquees} données seront masquées à l'envoi · cliquez sur l'une d'elles pour la laisser en clair`;
  } else if (texte.trim() && laissees) {
    indication = `${pluriel(laissees, "donnée")} en clair · cliquez dessus pour la masquer`;
  }
  $("indication").textContent = indication;
}

function ajusterHauteur() {
  champ.style.height = "auto";
  champ.style.height = `${Math.min(champ.scrollHeight, 200)}px`;
  champ.style.overflowY = champ.scrollHeight > 200 ? "auto" : "hidden";
}

function majEnvoi() {
  $("envoyer").disabled = !champ.value.trim() || occupe || conversation.waiting;
}

let minuteurReperage;
function planifierReperage() {
  clearTimeout(minuteurReperage);
  minuteurReperage = setTimeout(async () => {
    const texte = champ.value;
    if (!texte.trim()) return;
    try {
      const { entities } = await api("POST", "/api/conversation/preview", { text: texte });
      if (champ.value === texte) { // le texte n'a pas bougé pendant la détection
        brouillon = { text: texte, entities };
        dessinerMiroir();
      }
    } catch (erreur) {
      // Pas d'ambre pour cette fois : à l'envoi, le serveur détecte de toute façon à nouveau.
    }
  }, 250);
}

champ.addEventListener("input", () => {
  brouillon = { text: champ.value, entities: recaler(brouillon.text, champ.value, brouillon.entities) };
  dessinerMiroir();
  ajusterHauteur();
  majEnvoi();
  planifierReperage();
});
champ.addEventListener("scroll", () => { miroir.scrollTop = champ.scrollTop; });

// Un clic sur une donnée en ambre la laisse en clair (un second clic la masque de nouveau).
champ.addEventListener("click", () => {
  if (champ.selectionStart !== champ.selectionEnd) return;
  const i = champ.selectionStart;
  const e = brouillon.entities.find((x) => x.start < i && i < x.end);
  if (!e) return;
  const cle = norm(e.text);
  if (enClair.has(cle)) enClair.delete(cle); else enClair.add(cle);
  dessinerMiroir();
});

champ.addEventListener("keydown", (evt) => {
  if (evt.key === "Enter" && !evt.shiftKey && !evt.isComposing) {
    evt.preventDefault();
    envoyer();
  }
});
$("envoyer").addEventListener("click", envoyer);

async function envoyer() {
  const texte = champ.value;
  if (!texte.trim() || occupe || conversation.waiting) return;
  const gardees = brouillon.entities.filter((e) => enClair.has(norm(e.text))).map((e) => e.text);
  occupe = true;
  majEnvoi();
  try {
    // 1. Le message est masqué et ajouté au fil : il s'affiche, protégé, pendant l'attente.
    conversation = await api("POST", "/api/conversation/messages", { text: texte, kept: gardees });
  } catch (erreur) {
    occupe = false;
    majEnvoi();
    toast(messageDe(erreur));
    return;
  }
  champ.value = "";
  brouillon = { text: "", entities: [] };
  enClair = new Set();
  dessinerMiroir();
  ajusterHauteur();
  await demanderReponse(); // 2. puis on demande la réponse
}

async function demanderReponse() {
  occupe = true;
  echec = null;
  dessinerFil();
  try {
    conversation = await api("POST", "/api/conversation/reply");
  } catch (erreur) {
    // LLM non configuré : on dit quoi faire. Sinon, une phrase calme et une seule action.
    echec = erreur.status === 503 ? messageDe(erreur)
      : "Le LLM n'a pas répondu. Votre message masqué est prêt à repartir.";
  }
  occupe = false;
  majEnvoi();
  dessinerFil();
}

function dessinerFil() {
  const vue = vueLlm || altTenu;
  fil.classList.toggle("vue-llm", vue);
  $("vue-llm").setAttribute("aria-checked", String(vue));
  $("fil-vide").hidden = conversation.messages.length > 0;

  const elements = [];
  if (vue && conversation.messages.length) {
    elements.push(el("p", "bandeau-llm",
      "Exactement ce que le LLM a reçu et renvoyé. Les vraies valeurs ne sont jamais sorties."));
  }
  conversation.messages.forEach((m) => {
    const contenu = m.segments.map((s) => {
      if (!s.tag) return document.createTextNode(s.text);
      if (vue) return el("span", "etiquette", s.tag);
      // Vue normale : la vraie valeur, remise en place sur l'ordinateur ; le survol montre l'étiquette.
      const v = el("span", "protege", s.value);
      v.dataset.tip = s.tag;
      return v;
    });
    if (m.role === "user") {
      const bulle = el("div", "bulle-utilisateur");
      const p = el("p");
      p.append(...contenu);
      bulle.append(p);
      elements.push(bulle);
    } else {
      const p = el("p", "reponse");
      p.append(...contenu);
      elements.push(p);
    }
  });
  if (occupe && conversation.waiting) {
    const attente = el("p", "attente", "•••");
    attente.setAttribute("aria-label", "Réponse en cours");
    elements.push(attente);
  } else if (echec) {
    const bloc = el("div", "erreur");
    bloc.append(el("p", "", echec));
    if (conversation.waiting) {
      const reessayer = el("button", "bouton", "Réessayer");
      reessayer.addEventListener("click", demanderReponse);
      bloc.append(reessayer);
    }
    elements.push(bloc);
  }
  $("fil-messages").replaceChildren(...elements);
  fil.scrollTop = fil.scrollHeight;
}

$("vue-llm").addEventListener("click", () => {
  vueLlm = !vueLlm;
  dessinerFil();
});

// Touche ⌥ (Alt) maintenue : la vue du LLM, le temps de l'appui.
window.addEventListener("keydown", (evt) => {
  if (evt.key === "Alt" && mode === "conversation" && !altTenu) {
    evt.preventDefault();
    altTenu = true;
    dessinerFil();
  }
  if (evt.key === "Escape") {
    fermerDetail();
    if (doc) afficherDecompte(doc);
    $("masquer-selection").hidden = true;
  }
});
window.addEventListener("keyup", (evt) => {
  if (evt.key === "Alt" && altTenu) {
    altTenu = false;
    dessinerFil();
  }
});
window.addEventListener("blur", () => {
  if (altTenu) {
    altTenu = false;
    dessinerFil();
  }
});

$("nouvelle").addEventListener("click", async () => {
  conversation = await api("POST", "/api/conversation/new"); // la numérotation repart de 1
  echec = null;
  dessinerFil();
  champ.focus();
});

// Au chargement : reprendre la conversation en cours, si la page a été rechargée.
api("GET", "/api/conversation").then((c) => {
  conversation = c;
  dessinerFil();
});
