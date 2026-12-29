"use strict";
const NAMES = { italia: "Italia", europa: "Europa", mondo: "Mondo", economia: "Economia",
  scienza: "Scienza e tech", cultura: "Cultura", sport: "Sport" };
const $ = (s) => document.querySelector(s);

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) node[k] = v;
  node.append(...children.filter(Boolean));
  return node;
}

const monthName = (m) => m.length === 4 ? "Speciale anno " + m
  : new Date(m + "-15").toLocaleDateString("it-IT", { month: "long", year: "numeric" });
const day = (iso) => new Date(iso).toLocaleDateString("it-IT", { day: "numeric", month: "long" });
const image = (src, cls) => src ? el("img", { src, alt: "", className: cls || "", referrerPolicy: "no-referrer",
  onerror: (e) => e.target.remove() }) : null;
const link = (url, text) => el("a", { href: url, target: "_blank", rel: "noopener noreferrer", textContent: text });
const translated = (url) => "https://translate.google.com/translate?sl=auto&tl=it&u=" + encodeURIComponent(url);
const logo = () => el("span", { className: "logo" }, el("img", { src: "e.svg", alt: "e" }), "News");

function credits(s) {
  return el("p", { className: "credits" }, el("strong", { textContent: s.source }), ` · ${day(s.date)} · `,
    link(s.url, "Leggi l’articolo ↗"),
    s.translated ? " · " : null, s.translated ? link(translated(s.url), "Traduci in italiano ↗") : null);
}

// Riquadro "in numeri": grandi cifre oppure barre (stampabile, senza immagini)
function figures(info) {
  if (!info || !info.items?.length) return null;
  const max = Math.max(...info.items.map((i) => i.bar || 0));
  const body = max
    ? info.items.map((i) => el("div", { className: "row" }, el("span", { textContent: i.label }),
      el("div", {}, el("div", { className: "bar", style: `width:${Math.max(2, 100 * i.bar / max)}%` })),
      el("b", { textContent: i.value })))
    : [el("div", { className: "numbers" }, ...info.items.map((i) =>
      el("div", {}, el("b", { textContent: i.value }), el("span", { textContent: i.label }))))];
  return el("div", { className: "figures" }, el("h4", { textContent: info.title || "In numeri" }), ...body);
}

function render(issue) {
  const issueName = issue.annual ? monthName(issue.month) : `n. ${issue.number} · ${monthName(issue.month)}`;
  const pages = [];
  const page = (cls, section, ...content) => {
    const number = pages.length + 1;
    pages.push(el("section", { className: "page " + cls, id: "p" + number }, ...content,
      section ? el("footer", {}, el("span", { textContent: `eNews Magazine ${issueName}` }),
        el("span", { textContent: section }), el("span", { textContent: "pag. " + number })) : null));
    return number;
  };

  const leads = issue.themes.map((t) => ({ name: t.label || NAMES[t.theme], theme: t.theme, ...t.stories[0] }));
  const cover = leads.find((s) => s.theme === issue.coverTheme && s.image) || leads.find((s) => s.theme === "mondo" && s.image) || leads.find((s) => s.image) || leads[0];
  page("cover", "",
    image(cover.image, "bg"),
    el("header", {}, el("p", { textContent: issue.annual ? monthName(issue.month) : `N° ${issue.number} · ${monthName(issue.month)}` }), logo(),
      el("p", { className: "label", textContent: "Magazine" })),
    el("div", { className: "strill" },
      el("h1", { textContent: issue.cover || cover.title }),
      el("ul", {}, ...leads.filter((s) => s.url !== cover.url).slice(0, 4).map((s) =>
        el("li", {}, el("b", { textContent: s.name }), s.title))),
      el("p", { className: "credit", textContent: cover.image ? "Foto: " + (cover.imageCredit || cover.source) : "" })));

  const toc = el("div", { className: "toc" });
  page("index", "Indice", el("h2", { textContent: "Indice" }), toc,
    el("p", { className: "note", textContent:
      issue.note || `Le notizie più riprese dal ${day(issue.from)} al ${day(issue.to)}, scelte in automatico fra ${issue.total} articoli ad accesso libero.` }));
  const entry = (number, label, title) => toc.append(el("a", { href: "#p" + number },
    el("span", { className: "num", textContent: String(number).padStart(2, "0") }),
    el("span", { className: "what" }, el("b", { textContent: label }), title)));

  if (issue.stats) {
    entry(page("chapter", "In numeri", el("p", { className: "kicker", textContent: "Il mese in numeri" }),
      el("h2", { textContent: "Di cosa abbiamo letto" }), figures(issue.stats.themes), figures(issue.stats.sources)),
    "In numeri", "Di cosa abbiamo letto");
  }

  for (const e of issue.editorials) {
    entry(page("editorial", "Le nostre firme",
      image(e.photo, "hero"), el("h2", { textContent: e.title }),
      el("p", { className: "author", textContent: e.author }),
      el("div", { className: "columns" }, ...e.paragraphs.map((p) => el("p", { textContent: p })))), "Le nostre firme", e.title);
  }

  for (const t of issue.themes) {
    const [lead, ...rest] = t.stories, name = t.label || NAMES[t.theme];
    entry(page("chapter", name,
      el("p", { className: "kicker", textContent: name }),
      image(lead.image, "hero"),
      lead.image && lead.imageCredit ? el("p", { className: "credits", textContent: "Immagine: " + lead.imageCredit }) : null,
      el("h2", { textContent: lead.title }),
      lead.summary ? el("p", { className: "standfirst", textContent: lead.summary }) : null,
      ...(lead.body || []).map((p) => el("p", { className: "body", textContent: p })),
      credits(lead),
      lead.others.length ? el("p", { className: "credits" }, "Ne parlano anche: ",
        ...lead.others.flatMap((o, i) => [i ? ", " : null, link(o.url, o.source)])) : null,
      el("div", { className: "briefs" }, ...rest.map((s) => el("article", {},
        el("h3", { textContent: s.title }),
        s.summary ? el("p", { textContent: s.summary }) : null,
        credits(s)))),
      figures(t.figures)), name, lead.title);
  }

  if (issue.videos.length) {
    entry(page("videos", "Video",
      el("p", { className: "kicker", textContent: "Da guardare" }),
      el("div", { className: "briefs" }, ...issue.videos.map((v) => el("article", {},
        image(`https://i.ytimg.com/vi/${v.id}/hqdefault.jpg`),
        el("h3", {}, link("https://www.youtube.com/watch?v=" + v.id, v.title)),
        el("p", { className: "credits", textContent: `${v.source} · ${day(v.date)}` }))))), "Video", "I video da guardare");
  }

  page("back", "", logo(), el("p", { textContent: "Italia, Europa e mondo" }),
    el("p", { className: "note", textContent:
      "Titoli, sommari, foto e video appartengono alle testate citate. Numero a uso privato, non in vendita e non affiliato alle fonti." }));

  $("#mag").replaceChildren(...pages);
  document.title = `eNews Magazine · ${monthName(issue.month)}`;
  scrollTo(0, 0);
}

async function getJson(url) {
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) throw new Error(res.status);
  return res.json();
}

async function start() {
  try {
    const months = (await getJson("magazine/index.json")).reverse();
    const asked = new URLSearchParams(location.search).get("mese");
    const month = months.includes(asked) ? asked : months[0];
    $("#month").replaceChildren(...months.map((m) => el("option", { value: m, textContent: monthName(m) })));
    $("#month").value = month;
    $("#month").onchange = (e) => { location.search = "?mese=" + e.target.value; };
    render(await getJson(`magazine/${month}.json`));
    // Se il PDF già impaginato c'è, si scarica quello invece di stampare dal browser
    const file = `magazine/eNews-${month}.pdf`;
    if ((await fetch(file, { method: "HEAD", cache: "no-store" })).ok) {
      Object.assign($("#pdf"), { href: file, download: file.split("/")[1], hidden: false });
      $("#print").hidden = true;
    }
  } catch {
    $("#mag").replaceChildren(el("p", { className: "wait", textContent: "Il magazine non è ancora disponibile." }));
  }
}
start();
