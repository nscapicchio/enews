"use strict";
const $ = (s) => document.querySelector(s);
let data = null, topic = "", source = "";

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) node[k] = v;
  node.append(...children.filter(Boolean));
  return node;
}
const day = (iso) => new Date(iso).toLocaleDateString("it-IT", { day: "numeric", month: "long" });
const link = (url, text, cls) => el("a", { href: url, target: "_blank", rel: "noopener noreferrer", textContent: text, className: cls });
const translateUrl = (url) => "https://translate.google.com/translate?sl=auto&tl=it&u=" + encodeURIComponent(url);

function card(a) {
  return el("article", { className: "card static" },
    a.image ? el("img", { src: a.image, alt: "", loading: "lazy", referrerPolicy: "no-referrer", onerror: (e) => e.target.remove() }) : null,
    el("div", { className: "body" },
      el("p", { className: "meta" }, el("span", { className: "source", textContent: a.source }),
        el("time", { dateTime: a.date, textContent: day(a.date) }),
        a.translated ? el("span", { className: "badge", textContent: "tradotto · " + a.lang.toUpperCase() }) : null),
      el("h2", { textContent: a.title }),
      a.summary ? el("details", {}, el("summary", { textContent: "Sintesi" }), el("p", { textContent: a.summary })) : null,
      el("p", { className: "actions" },
        link(a.url, "Articolo originale ↗", "translate"),
        a.translated ? link(translateUrl(a.url), "Traduci l’articolo in italiano ↗", "translate") : null)));
}

function chip(text, pressed, onclick) {
  const button = el("button", { type: "button", textContent: text, onclick });
  button.setAttribute("aria-pressed", String(pressed));
  return button;
}

function render() {
  const sources = [...new Set(data.articles.map((a) => a.source))].sort((a, b) => a.localeCompare(b, "it"));
  const select = el("select", { onchange: (e) => { source = e.target.value; render(); } },
    ...["", ...sources].map((s) => el("option", { value: s, textContent: s || `Tutte le testate (${sources.length})` })));
  select.value = source;
  select.setAttribute("aria-label", "Scegli la testata");
  $("#topics").replaceChildren(...["", ...data.topics].map((t) =>
    chip(t || "Tutti gli argomenti", t === topic, () => { topic = t; render(); })), select);
  const list = data.articles.filter((a) => (!topic || a.topics.includes(topic)) && (!source || a.source === source));
  $("#grid").replaceChildren(...list.map(card));
  $("#status").textContent = list.length ? "" : "Nessun articolo con questi filtri.";
}

async function load() {
  try {
    const res = await fetch("strategia.json", { cache: "no-store" });
    if (!res.ok) throw new Error(res.status);
    data = await res.json();
    render();
    $("#updated").textContent = "Aggiornato il " + day(data.updated);
    $("#failed").textContent = data.failed.length ? "Fonti non raggiunte: " + data.failed.join(", ") + "." : "";
  } catch {
    $("#status").textContent = "Articoli non ancora disponibili: ricarica fra un minuto.";
  }
}
load();
