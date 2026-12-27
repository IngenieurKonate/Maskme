// La page affiche et transmet les gestes. Détection et étiquettes : côté serveur.
"use strict";

const $ = (id) => document.getElementById(id);
const app = $("app");
let mode = "document";

// appels qui ne dépendent pas de ce qui est affiché : si la session a expiré,
// on peut les refaire tels quels dans une session neuve
const REJOUABLES = new Set([
  "POST /api/document", "POST /api/document/file", "DELETE /api/document",
  "GET /api/conversation", "POST /api/conversation/new", "POST /api/conversation/preview",
]);

async function api(method, path, body, dejaRejoue = false) {
  const options = { method, headers: {} };
  if (body instanceof FormData) {
    options.body = body;
  } else if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const reponse = await fetch(path, options);
  const donnees = await reponse.json().catch(() => ({}));
  if (reponse.status === 410) { // session expirée ; le serveur a retiré l'ancien cookie
    const premierMessage = path === "/api/conversation/messages" && !conversation.messages.length;
    signalerExpiration();
    if (!dejaRejoue && (REJOUABLES.has(`${method} ${path}`) || premierMessage)) {
      return api(method, path, body, true);
    }
  }
  if (!reponse.ok) {
    const erreur = new Error(path);
    erreur.status = reponse.status;
    erreur.detail = donnees.detail;
    throw erreur;
  }
  return donnees;
}

// document et conversation partagent la session : les deux modes sont prévenus,
// mais seulement s'ils affichaient quelque chose
function signalerExpiration() {
  if (doc) {
    montrerVide("Votre session a expiré",
      "Le document a été effacé. Collez un texte, ou déposez un fichier, pour recommencer.");
  }
  if (conversation.messages.length) {
    expiree = true;
    majEnvoi();
    dessinerFil();
  }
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

// même normalisation que côté Python
const norm = (v) => v.split(/\s+/).filter(Boolean).join(" ").toLowerCase();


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

// Mode Document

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
  // le texte s'affiche tout de suite, la version masquée reste pâle en attendant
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

// texte découpé autour des entités ; `entite` fabrique le rendu de chacune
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

  // gauche : données en ambre, un clic les laisse en clair
  original.replaceChildren(...morceaux(vue, (e, valeur) => {
    const s = el("span", "expose" + (e.kept ? " laisse" : "") + (anime ? " eteint" : ""), valeur);
    s.dataset.tag = e.tag;
    s.dataset.tip = e.kept ? "Cliquer pour masquer" : "Cliquer pour laisser en clair";
    return s;
  }));

  // droite : étiquettes en cascade, 110 ms d'écart
  let rang = 0;
  masquee.replaceChildren(...morceaux(vue, (e, valeur) => {
    if (e.kept) return document.createTextNode(valeur);
    const s = el("span", "etiquette" + (anime ? " entre" : ""), e.tag);
    s.dataset.tip = valeur; // à l'écran seulement, la copie garde l'étiquette
    if (anime) s.style.animationDelay = `${rang++ * 110}ms`;
    return s;
  }));

  if (anime) {
    // deux frames plus tard, pour que la transition parte de l'état éteint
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

// liste des données (F5), avec le geste inverse sur chaque ligne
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

// masquage à la main : sélection, puis bouton « Masquer » au-dessus
function selectionDansOriginal() {
  const selection = window.getSelection();
  if (!selection.rangeCount || selection.isCollapsed) return null;
  const zone = selection.getRangeAt(0);
  if (!original.contains(zone.startContainer) || !original.contains(zone.endContainer)) return null;
  // la colonne de gauche contient exactement le texte original,
  // donc la longueur de ce qui précède = position dans le texte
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

// mousedown, pas click : sinon la sélection a disparu avant qu'on la lise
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

// coller suffit, pas de bouton « Masquer »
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

// glisser-déposer
let profondeur = 0; // dragenter/dragleave arrivent aussi pour les enfants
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
// un fichier lâché à côté ne doit pas remplacer la page
window.addEventListener("dragover", (evt) => evt.preventDefault());
window.addEventListener("drop", (evt) => evt.preventDefault());

document.addEventListener("click", (evt) => {
  if (!$("detail").hidden && !$("detail").contains(evt.target)) {
    fermerDetail();
    if (doc) afficherDecompte(doc);
  }
});

// Mode Conversation

const champ = $("message");
const miroir = $("miroir");
const fil = $("fil");
let brouillon = { text: "", entities: [] }; // données repérées pendant la frappe
let enClair = new Set(); // valeurs (normalisées) que l'utilisateur laisse en clair
let conversation = { messages: [], waiting: false };
let occupe = false;
let echec = null;
let expiree = false; // la conversation affichée n'existe plus côté serveur
let vueLlm = false;
let altTenu = false;

// recale l'ambre après une frappe, sans attendre le serveur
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
  // \u200b : garde la hauteur d'une dernière ligne vide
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
  $("envoyer").disabled = !champ.value.trim() || occupe || expiree || conversation.waiting;
}

let minuteurReperage;
function planifierReperage() {
  clearTimeout(minuteurReperage);
  minuteurReperage = setTimeout(async () => {
    const texte = champ.value;
    if (!texte.trim()) return;
    try {
      const { entities } = await api("POST", "/api/conversation/preview", { text: texte });
      if (champ.value === texte) { // sinon la réponse est périmée
        brouillon = { text: texte, entities };
        dessinerMiroir();
      }
    } catch (erreur) {
      // pas grave : le serveur redétecte à l'envoi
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

// clic sur l'ambre : laisser en clair, ou masquer de nouveau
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
  if (!texte.trim() || occupe || expiree || conversation.waiting) return;
  const gardees = brouillon.entities.filter((e) => enClair.has(norm(e.text))).map((e) => e.text);
  occupe = true;
  majEnvoi();
  try {
    // d'abord le message masqué, affiché pendant l'attente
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
  await demanderReponse();
}

async function demanderReponse() {
  occupe = true;
  echec = null;
  dessinerFil();
  try {
    conversation = await api("POST", "/api/conversation/reply");
  } catch (erreur) {
    // 503 = LLM non configuré : on dit quoi faire
    echec = erreur.status === 503 ? messageDe(erreur)
      : "Le LLM n'a pas répondu. Votre message masqué est prêt à repartir.";
  }
  occupe = false;
  majEnvoi();
  dessinerFil();
}

// Mistral répond en Markdown : on rend le gras, les titres et les puces, et on retire
// les lignes de séparation (---). Rien d'autre.
// Une étiquette peut être entourée de ** : chaque étiquette devient un caractère
// réservé (zone privée Unicode), on lit le Markdown sur la réponse entière, puis on
// remet les étiquettes à leur place. Jamais d'innerHTML : le texte du LLM reste du texte.
const RESERVE = 0xE000;

function markdown(segments, noeudEtiquette) {
  const brut = segments.map((s, i) => (s.tag ? String.fromCharCode(RESERVE + i) : s.text)).join("");
  const lignes = brut.split("\n").map((ligne) => {
    if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(ligne)) return "";
    const titre = ligne.match(/^\s*#{1,6}\s+(.*)$/);
    if (titre) return `**${titre[1].replace(/\*\*/g, "")}**`;
    return ligne.replace(/^(\s*)[-*]\s+/, "$1• ");
  });
  // une séparation retirée laisse des lignes vides en trop : deux au plus
  const morceaux = lignes.join("\n").replace(/\n{3,}/g, "\n\n").split(/\*\*(.+?)\*\*/s);
  // split avec un groupe : les morceaux impairs sont ceux qui étaient entre **
  return morceaux.flatMap((texte, rang) => {
    const noeuds = texte.split(/([\uE000-\uF8FF])/).filter(Boolean).map((c) => {
      const i = c.charCodeAt(0) - RESERVE;
      return c.length === 1 && segments[i]?.tag ? noeudEtiquette(segments[i]) : document.createTextNode(c);
    });
    if (rang % 2 === 0) return noeuds;
    const gras = el("strong");
    gras.append(...noeuds);
    return [gras];
  });
}

function blocErreur(texte, libelle, action) {
  const bloc = el("div", "erreur");
  bloc.append(el("p", "", texte));
  if (libelle) {
    const bouton = el("button", "bouton", libelle);
    bouton.addEventListener("click", action);
    bloc.append(bouton);
  }
  return bloc;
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
    const etiquette = (s) => {
      if (vue) return el("span", "etiquette", s.tag);
      // vue normale : la vraie valeur, l'étiquette au survol
      const v = el("span", "protege", s.value);
      v.dataset.tip = s.tag;
      return v;
    };
    if (m.role === "user") {
      // le message de l'utilisateur s'affiche tel qu'il l'a tapé
      const bulle = el("div", "bulle-utilisateur");
      const p = el("p");
      p.append(...m.segments.map((s) => (s.tag ? etiquette(s) : document.createTextNode(s.text))));
      bulle.append(p);
      elements.push(bulle);
    } else {
      const p = el("p", "reponse");
      p.append(...markdown(m.segments, etiquette));
      elements.push(p);
    }
  });
  if (expiree) {
    elements.push(blocErreur("Votre session a expiré, cette conversation est terminée.",
      "Recommencer", nouvelleConversation));
  } else if (occupe && conversation.waiting) {
    const attente = el("p", "attente", "•••");
    attente.setAttribute("aria-label", "Réponse en cours");
    elements.push(attente);
  } else if (echec) {
    elements.push(blocErreur(echec, conversation.waiting && "Réessayer", demanderReponse));
  }
  $("fil-messages").replaceChildren(...elements);
  fil.scrollTop = fil.scrollHeight;
}

$("vue-llm").addEventListener("click", () => {
  vueLlm = !vueLlm;
  dessinerFil();
});

// ⌥ maintenue : vue du LLM le temps de l'appui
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

async function nouvelleConversation() {
  conversation = await api("POST", "/api/conversation/new"); // numérotation remise à zéro
  echec = null;
  expiree = false;
  majEnvoi();
  dessinerFil();
  champ.focus();
}
$("nouvelle").addEventListener("click", nouvelleConversation);

// page rechargée : on reprend la conversation en cours
api("GET", "/api/conversation").then((c) => {
  conversation = c;
  dessinerFil();
});
