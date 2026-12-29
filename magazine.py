"""eNews Magazine: conserva le notizie del mese e compone il numero mensile.

build.py chiama update() a ogni giro: l'archivio cresce in archivio/AAAA-MM.json
e il numero del mese viene ricomposto in site/magazine/AAAA-MM.json.
"""
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
ARCHIVE = ROOT / "archivio"
ARTICOLI = ROOT / "articoli"   # testi scritti da voi, vedi articoli/_esempio.md
OUT = ROOT / "site" / "magazine"
SPECIALI = ROOT / "speciali"  # numeri o storie scritti a mano, vedi README
MONTH_NAMES = ("Gennaio Febbraio Marzo Aprile Maggio Giugno Luglio Agosto "
               "Settembre Ottobre Novembre Dicembre").split()

THEMES = ["italia", "europa", "mondo", "economia", "scienza", "cultura", "sport"]
FIELDS = ("source", "section", "title", "summary", "url", "image", "date", "translated", "lang")
PER_THEME = 5
# Sul mensile le code da diretta online non servono
LIVE = re.compile(r"(\s*[-–—.|]\s*(la )?(diretta|live)|\s+(LIVE|DIRETTA))\s*$", re.I)


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def archive(articles, videos):
    months = {}
    for kind, items, key in (("articles", articles, "url"), ("videos", videos, "id")):
        for item in items:
            month = item["date"][:7]
            if month not in months:
                months[month] = read_json(ARCHIVE / f"{month}.json", {"articles": {}, "videos": {}})
            record = item if kind == "videos" else {f: item[f] for f in FIELDS if f in item}
            old = months[month][kind].get(item[key])
            if old:  # la data resta quella della prima comparsa
                record = {**record, "date": old["date"]}
            months[month][kind][item[key]] = record
    for month, data in months.items():
        write_json(ARCHIVE / f"{month}.json", data)


def editorials(month):
    """File con intestazione 'chiave: valore', una riga vuota e poi il testo."""
    found = []
    for path in sorted(ARTICOLI.glob("*.md")):
        if path.name.startswith("_"):
            continue
        head, _, body = path.read_text(encoding="utf-8").replace("\r\n", "\n").partition("\n\n")
        meta = {k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in head.splitlines())}
        if meta.get("mese") == month and meta.get("titolo") and body.strip():
            found.append({"title": meta["titolo"], "author": meta.get("autore", ""), "photo": meta.get("foto", ""),
                          "paragraphs": [" ".join(p.split()) for p in body.split("\n\n") if p.strip()]})
    return found


def pick_stories(articles):
    """Le notizie più riprese del mese, per tema, senza doppioni sullo stesso fatto."""
    from build import keywords, shorten, similar, tidy

    clusters = []
    for art in sorted(articles, key=lambda a: a["date"]):
        words = keywords(art["title"])
        for cluster in clusters:
            if similar(words, cluster["words"], 3, 0.45):
                cluster["items"].append(art)
                break
        else:
            clusters.append({"words": words, "items": [art]})

    def weight(cluster):
        items = cluster["items"]
        return (len({a["source"] for a in items}), len(items), any(a.get("image") for a in items),
                max(a["date"] for a in items))

    picked, themes = [], {theme: [] for theme in THEMES}
    for cluster in sorted(clusters, key=weight, reverse=True):
        # Capofila: testata italiana, con foto e sommario
        lead = max(cluster["items"], key=lambda a: (bool(a.get("image")), a.get("lang", "it") == "it",
                                                    bool(a.get("summary"))))
        theme = lead["section"]
        if theme not in themes or len(themes[theme]) >= PER_THEME:
            continue
        if any(len(cluster["words"] & words) >= 2 for words in picked):
            continue
        picked.append(cluster["words"])
        others = {a["source"]: a["url"] for a in cluster["items"] if a["source"] != lead["source"]}
        themes[theme].append({**lead, "title": LIVE.sub("", lead["title"]), "others": [{"source": s, "url": u} for s, u in sorted(others.items())][:6]})
    # In apertura di ogni tema va una notizia con foto; le altre hanno sommari più brevi, per stare in pagina
    for stories in themes.values():
        stories.sort(key=lambda s: not s.get("image"))
        for i, story in enumerate(stories):
            story["summary"] = shorten(tidy(story.get("summary", "")), 340 if i else 700)
    return [{"theme": t, "stories": s} for t, s in themes.items() if s]


def stats(items):
    """Conteggi per il grafico del mese; niente grafico se l'archivio è troppo piccolo."""
    if len(items) < 100:
        return None

    def bars(title, values, names):
        return {"title": title, "items": [{"label": names(k), "value": str(n), "bar": n} for k, n in values]}

    themes = Counter(a["section"] for a in items if a["section"] in THEMES).most_common()
    return {"themes": bars("Notizie raccolte per tema", themes, lambda t: "Scienza e tech" if t == "scienza" else t.capitalize()),
            "sources": bars("Le testate più presenti", Counter(a["source"] for a in items).most_common(8), str)}


def merge(auto, curated):
    """Prima le storie scritte in speciali/, poi quelle automatiche che non le ripetono."""
    from build import keywords

    by_theme = {t["theme"]: list(t["stories"]) for t in curated}
    seen = [keywords(s["title"]) for stories in by_theme.values() for s in stories]
    for theme in auto:
        stories = by_theme.setdefault(theme["theme"], [])
        for story in theme["stories"]:
            words = keywords(story["title"])
            if len(stories) < PER_THEME and not any(len(words & other) >= 2 for other in seen):
                stories.append(story)
                seen.append(words)
    boxes = {t["theme"]: t.get("figures") for t in curated}
    return [{"theme": t, "stories": by_theme[t], "figures": boxes.get(t)} for t in THEMES if by_theme.get(t)]


def annual_from_months(year):
    """Dal 29 dicembre, se non c'è uno speciale scritto, l'anno si compone dai numeri mensili."""
    chapters = []
    for path in sorted(OUT.glob(f"{year}-??.json")):
        issue = read_json(path, {})
        stories = [t["stories"][0] for t in issue.get("themes", [])][:5]
        if stories:
            name = MONTH_NAMES[int(path.stem[-2:]) - 1]
            chapters.append({"theme": name.lower(), "label": name, "stories": stories})
    return chapters


def update(articles, videos):
    archive(articles, videos)
    months = sorted({p.stem for folder in (ARCHIVE, SPECIALI) for p in folder.glob("????-??.json")})
    current = {a["date"][:7] for a in articles}
    for number, month in enumerate(months, 1):
        target = OUT / f"{month}.json"
        curated = read_json(SPECIALI / f"{month}.json", None)
        if month not in current and target.exists() and not curated:
            continue
        data = read_json(ARCHIVE / f"{month}.json", {"articles": {}, "videos": {}})
        items = list(data["articles"].values())
        themes = pick_stories(items) if items else []
        if curated:
            themes = merge(themes, curated["themes"])
        if not themes:
            continue
        dates = [a["date"] for a in items] + [s["date"] for t in themes for s in t["stories"]]
        write_json(target, {
            "stats": stats(items),
            "month": month, "number": number, "from": min(dates), "to": max(dates), "total": len(items),
            "note": curated.get("note", "") if curated else "",
            "editorials": editorials(month),
            "themes": themes,
            "videos": sorted(data["videos"].values(), key=lambda v: v["date"], reverse=True)[:6],
        })

    # Numero annuale
    now = datetime.now(timezone.utc)
    years = {m[:4] for m in months}
    for year in sorted(years):
        special = read_json(SPECIALI / f"{year}.json", None)
        if not special and now < datetime(int(year), 12, 29, tzinfo=timezone.utc):
            continue
        themes = special["themes"] if special else annual_from_months(year)
        if themes:
            write_json(OUT / f"{year}.json", {
                "month": year, "annual": True, "note": special.get("note", "") if special else "",
                "cover": special.get("cover", "") if special else f"Il {year} mese per mese",
                "editorials": editorials(year), "themes": themes, "videos": [],
                "coverTheme": special.get("coverTheme", "") if special else "",
            })
    issues = sorted([p.stem for p in OUT.glob("*.json") if p.stem != "index"],
                    key=lambda k: k if len(k) > 4 else k + "-13")  # l'annuale dopo dicembre
    write_json(OUT / "index.json", issues)
