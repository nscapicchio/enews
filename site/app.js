"use strict";
const SECTIONS = { tutte: "In primo piano", italia: "Italia", europa: "Europa", mondo: "Mondo", economia: "Economia",
  scienza: "Scienza e tech", cultura: "Cultura", sport: "Sport", video: "Video" };
const PAGE = 24;
const $ = (s) => document.querySelector(s);
const LANG_NAMES = { en: "inglese", es: "spagnolo", fr: "francese" };
const ORIGINS = { "": "Tutte", it: "Italiane", estere: "Straniere" };
const THEMES = ["italia", "europa", "mondo", "economia", "scienza", "cultura", "sport"];
let data = null, pending = null, section = "tutte", origin = "", source = "", query = "", limit = PAGE;

// I testi dei feed entrano sempre come testo, mai come HTML
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k in node) node[k] = v;
    else node.setAttribute(k, v);
  }
  node.append(...children.filter(Boolean));
  return node;
}

const rel = new Intl.RelativeTimeFormat("it", { numeric: "auto" });
function ago(iso) {
  const min = Math.round((Date.now() - new Date(iso)) / 60000);
  if (min < 60) return rel.format(-Math.max(min, 0), "minute");
  if (min < 60 * 24) return rel.format(-Math.round(min / 60), "hour");
  return rel.format(-Math.round(min / 1440), "day");
}

const image = (url) => url ? el("img", { src: url, alt: "", loading: "lazy", referrerPolicy: "no-referrer",
  onerror: (e) => e.target.remove() }) : null;

const meta = (a) => el("p", { className: "meta" },
  el("span", { className: "source", textContent: a.source }),
  el("time", { dateTime: a.date, textContent: ago(a.date) }),
  LANG_NAMES[a.lang] ? el("span", { className: "badge", textContent: a.translated ? `tradotto · ${a.lang.toUpperCase()}` : a.lang.toUpperCase(),
    title: (a.translated ? "Traduzione automatica dal testo in " : "Testo in ") + LANG_NAMES[a.lang] }) : null,
  a.coverage > 1 ? el("span", { className: "badge", textContent: `${a.coverage} fonti` }) : null,
  a.videos?.length || a.isVideo ? el("span", { className: "badge", textContent: "▶ video" }) : null);

const textLang = (a) => a.translated ? "it" : a.lang;
const translateUrl = (url) => "https://translate.google.com/translate?sl=auto&tl=it&u=" + encodeURIComponent(url);

// Ordine per orario, ma senza file di notizie della stessa testata
function mix(list) {
  const rest = [...list], out = [];
  while (rest.length) {
    const recent = out.slice(-5).map((a) => a.source);
    const near = rest.slice(0, 60);
    let i = near.findIndex((a) => !recent.includes(a.source));
    if (i < 0) i = near.findIndex((a) => a.source !== recent.at(-1));
    out.push(...rest.splice(Math.max(i, 0), 1));
  }
  return out;
}

function card(a) {
  return el("article", { className: "card", onclick: () => { location.hash = "n=" + a.id; } },
    image(a.image),
    el("div", { className: "body" }, meta(a),
      el("h2", { lang: textLang(a) }, el("button", { type: "button", textContent: a.title })),
      a.summary ? el("p", { className: "summary", lang: textLang(a), textContent: a.summary }) : null));
}

function videoButton(v) {
  const btn = el("button", { type: "button", className: "play", "aria-label": "Guarda: " + v.title,
    onclick: () => btn.replaceWith(el("iframe", { src: `https://www.youtube-nocookie.com/embed/${v.id}?autoplay=1`,
      title: v.title, allow: "autoplay; encrypted-media; picture-in-picture", allowFullscreen: true,
      referrerPolicy: "strict-origin-when-cross-origin" })) },
    image(`https://i.ytimg.com/vi/${v.id}/hqdefault.jpg`));
  return btn;
}

function videoCard(v) {
  return el("article", { className: "card" }, videoButton(v),
    el("div", { className: "body" }, meta(v), el("h2", { textContent: v.title })));
}

const fromOrigin = (x) => !origin || ((x.lang || "it") === "it") === (origin === "it");
const matches = (x) => fromOrigin(x) && (!source || x.source === source) &&
  (!query || (x.title + " " + (x.summary || "")).toLowerCase().includes(query));

// Una scheda per fatto; in primo piano contano numero di fonti, freschezza e foto
function stories() {
  const byStory = new Map();
  for (const a of data.articles) {
    if (!matches(a) || (section !== "tutte" && a.section !== section)) continue;
    const best = byStory.get(a.story);
    // La scheda del fatto: meglio una testata italiana, poi una con foto
    const rank = (x) => (x.lang === "it" ? 2 : 0) + (x.image ? 1 : 0);
    if (!best || rank(a) > rank(best)) byStory.set(a.story, a);
  }
  return [...byStory.values()].sort((a, b) => b.date.localeCompare(a.date));
}

function score(a) {
  const hours = (Date.now() - new Date(a.date)) / 3.6e6;
  const hard = ["italia", "europa", "mondo", "economia"].includes(a.section);
  return (a.lang === "it" ? 3 : 0) + a.coverage * 6 + (a.videos.length ? 3 : 0) + (a.image ? 4 : 0) + (hard ? 3 : 0) - hours;
}

function render() {
  $("#tabs").replaceChildren(...Object.entries(SECTIONS).map(([key, label]) =>
    el("button", { type: "button", role: "tab", "aria-selected": String(key === section), textContent: label,
      onclick: () => { section = key; limit = PAGE; render(); } })));
  if (!data) return;

  const pool = section === "video" ? data.videos : data.articles;
  const names = [...new Set(pool.filter(fromOrigin).map((x) => x.source))].sort((a, b) => a.localeCompare(b, "it"));
  if (source && !names.includes(source)) source = "";
  const select = el("select", { "aria-label": "Scegli la testata",
    onchange: (e) => { source = e.target.value; limit = PAGE; render(); } },
    ...["", ...names].map((name) => el("option", { value: name, textContent: name || `Tutte le testate (${names.length})` })));
  select.value = source;
  $("#sources").replaceChildren(...Object.entries(ORIGINS).map(([key, label]) =>
    el("button", { type: "button", textContent: label, "aria-pressed": String(key === origin),
      onclick: () => { origin = key; source = ""; limit = PAGE; render(); } })), select);

  let list = section === "video" ? data.videos.filter(matches) : stories();
  let top = [];
  if (section !== "video" && !query && list.length > 6) {
    // In primo piano una sola notizia per testata, salvo quando se ne è scelta una
    for (const a of [...list].sort((x, y) => score(y) - score(x))) {
      if (source || !top.some((t) => t.source === a.source)) top.push(a);
      if (top.length === 4) break;
    }
    list = list.filter((a) => !top.includes(a));
  }
  $("#hero").replaceChildren(...top.map(card));
  // In primo piano: un blocco per tema, ciascuno con testate diverse
  const byTheme = section === "tutte" && !query && !source;
  if (byTheme) {
    $("#grid").replaceChildren(...THEMES.flatMap((theme) => {
      const items = mix(list.filter((a) => a.section === theme)).slice(0, 6);
      if (!items.length) return [];
      return [el("div", { className: "theme" },
        el("h2", { textContent: SECTIONS[theme] }),
        el("button", { type: "button", textContent: "Vedi tutte →",
          onclick: () => { section = theme; limit = PAGE; render(); scrollTo(0, 0); } })), ...items.map(card)];
    }));
  } else {
    const ordered = section === "video" ? mix(list) : source || query ? list : mix(list);
    $("#grid").replaceChildren(...ordered.slice(0, limit).map(section === "video" ? videoCard : card));
  }
  $("#more").hidden = byTheme || list.length <= limit;
  $("#status").textContent = list.length || top.length ? "" : "Nessuna notizia con questi filtri.";

  const last = data.articles.find((a) => ["italia", "europa", "mondo"].includes(a.section) && a.lang === "it") || data.articles[0];
  $("#ticker").textContent = `${last.title} (${last.source}, ${ago(last.date)})`;
  $("#ticker").href = "#n=" + last.id;
  $("#updated").textContent = "Aggiornato " + ago(data.updated);
  $("#failed").textContent = data.failed.length ? "Fonti non raggiunte all’ultimo aggiornamento: " + data.failed.join(", ") + "." : "";
}

function openDetail() {
  const dialog = $("#detail");
  const id = new URLSearchParams(location.hash.slice(1)).get("n");
  const a = data?.articles.find((x) => x.id === id);
  if (!a) { if (dialog.open) dialog.close(); return; }

  const others = data.articles.filter((x) => x.story === a.story && x.id !== a.id);
  const videos = data.videos.filter((v) => a.videos.includes(v.id));
  const link = (x, text, cls) => el("a", { href: x.url, target: "_blank", rel: "noopener noreferrer", textContent: text, className: cls || "" });

  dialog.replaceChildren(el("div", { className: "inner" },
    el("button", { type: "button", className: "close", textContent: "Chiudi ✕", onclick: () => dialog.close() }),
    meta(a),
    el("h2", { id: "d-title", lang: textLang(a), textContent: a.title }),
    a.translated ? el("p", { className: "meta", lang: a.lang, textContent: "Titolo originale: " + a.originalTitle }) : null,
    image(a.image),
    el("p", { lang: a.summary ? textLang(a) : "it", textContent: a.summary || "La fonte non pubblica un sommario: apri l’articolo per leggere la notizia." }),
    link(a, (a.isVideo ? "Guarda il video su " : "Leggi l’articolo su ") + a.source + " ↗", "cta"),
    LANG_NAMES[a.lang] ? link({ url: translateUrl(a.url) }, "Traduci l’articolo in italiano ↗", "cta") : null,
    el("button", { type: "button", textContent: "Condividi", onclick: (e) => share(a.title, e.target) }),
    videos.length ? el("h3", { textContent: "Video collegati" }) : null,
    ...videos.flatMap((v) => [videoButton(v), el("p", { className: "meta", textContent: `${v.source} · ${v.title}` })]),
    others.length ? el("h3", { textContent: "La stessa notizia da altre angolazioni" }) : null,
    others.length ? el("ul", {}, ...others.map((o) =>
      el("li", {}, el("span", { className: "source", textContent: o.source + " " }), link(o, o.title),
        LANG_NAMES[o.lang] ? link({ url: translateUrl(o.url) }, "Traduci in italiano ↗", "translate") : null))) : null));
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}

async function share(title, button) {
  try {
    if (navigator.share) return await navigator.share({ title, url: location.href });
    await navigator.clipboard.writeText(location.href);
    button.textContent = "Link copiato";
  } catch { /* condivisione annullata dall'utente */ }
}

async function load() {
  try {
    const res = await fetch("data.json", { cache: "no-store" });
    if (!res.ok) throw new Error(res.status);
    const next = await res.json();
    if (!data) { data = next; render(); openDetail(); }
    else if (next.updated !== data.updated) { pending = next; $("#fresh").hidden = false; }
  } catch {
    if (!data) $("#status").textContent = "Notizie non ancora disponibili: riprovo tra un minuto.";
  }
}

$("#fresh").addEventListener("click", () => { data = pending; $("#fresh").hidden = true; render(); scrollTo(0, 0); });
$("#more").addEventListener("click", () => { limit += PAGE; render(); });
$("#search").addEventListener("input", (e) => { query = e.target.value.trim().toLowerCase(); limit = PAGE; render(); });
$("#share").addEventListener("click", (e) => share(document.title, e.target));
$("#detail").addEventListener("click", (e) => { if (e.target === e.currentTarget) e.currentTarget.close(); });
$("#detail").addEventListener("close", () => {
  $("#detail").replaceChildren(); // ferma i video
  if (location.hash) history.replaceState(null, "", location.pathname + location.search);
});
addEventListener("hashchange", openDetail);

$("#today").textContent = new Date().toLocaleDateString("it-IT", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
render();
load();
setInterval(load, 60000);
