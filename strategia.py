"""Pagina "Organizzazione e Strategia": analisi e tendenze da testate specializzate.

Solo fonti leggibili per intero senza abbonamento. Restano fuori, perché hanno il paywall:
HBR.org, The Economist, Stanford Social Innovation Review, MIT Sloan Management Review.
"""
import concurrent.futures
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone

import build

OUT = build.OUT.with_name("strategia.json")
HBR_CACHE = build.CACHE.with_name("hbr.json")
TRANSLATIONS = build.CACHE.with_name("strategia-traduzioni.json")
MAX_AGE = timedelta(days=90)
PER_SOURCE = 12

# (testata, feed, lingua)
FEEDS = [
    ("Knowledge at Wharton", "https://knowledge.wharton.upenn.edu/feed/", "en"),
    ("LSE Business Review", "https://blogs.lse.ac.uk/businessreview/feed/", "en"),
    ("Secondo Welfare", "https://www.secondowelfare.it/feed/", "it"),
    ("lavoce.info", "https://lavoce.info/feed/", "it"),
]

TOPICS = {
    "Strategia": r"strateg|competi|mercat|business|impres|aziend|crescita|innovaz|investim|fusion|acquisiz",
    "Organizzazione e persone": r"organizza|leader|manag|lavor|\bteam|talent|risorse umane|\bHR\b|dipendent|formazion|competenz",
    "Tecnologia e IA": r"intelligenza artificiale|\b(?-i:IA|AI)\b|digital|\bdati\b|algoritm|automaz|tecnolog|robot",
    "Futuro e tendenze": r"futur|20(2[7-9]|3\d)|tendenz|trend|scenar|prevision|trasforma|evoluz",
    "Società e impatto": r"welfare|social|sostenib|clima|ambient|comunità|terzo settore|disuguagl",
}


def topics_for(text):
    return [name for name, words in TOPICS.items() if re.search(words, text, re.I)]


def meta_tag(page, name):
    found = re.search(r'<meta[^>]+property="og:%s"[^>]+content="([^"]*)"' % name, page)
    return build.clean(found.group(1)) if found else ""


def hbr_italia(now):
    """HBR Italia non ha un feed aggiornato: si leggono gli articoli liberi dalla pagina principale."""
    home = build.fetch("https://www.hbritalia.it/").decode("utf-8", "replace")
    links = {m.group(0): m.group(1, 2, 3) for m in re.finditer(
        r'https://www\.hbritalia\.it/[\w-]+/(20\d\d)/(\d\d)/(\d\d)/news/[\w-]+/', home)}
    recent = []
    for url, (year, month, day) in links.items():
        try:
            date = datetime(int(year), int(month), int(day), 8, tzinfo=timezone.utc)
        except ValueError:
            continue
        if timedelta(0) <= now - date <= MAX_AGE:
            recent.append((date, url))
    try:
        cache = json.loads(HBR_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    items = []
    for date, url in sorted(recent, reverse=True)[:PER_SOURCE]:
        if url not in cache:
            page = build.fetch(url).decode("utf-8", "replace")
            if re.search(r'"isAccessibleForFree"\s*:\s*"?false', page, re.I):
                continue
            cache[url] = {"title": meta_tag(page, "title"), "desc": meta_tag(page, "description"),
                          "image": build.safe_url(meta_tag(page, "image"))}
        if cache[url]["title"]:
            items.append({**cache[url], "link": url, "date": date})
    HBR_CACHE.parent.mkdir(exist_ok=True)
    HBR_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return items


def update():
    now = datetime.now(timezone.utc)
    jobs = [("HBR Italia", "it", lambda: hbr_italia(now))]
    jobs += [(name, lang, lambda url=url: list(build.parse_feed(build.fetch(url)))) for name, url, lang in FEEDS]

    def run(job):
        name, lang, load = job
        try:
            return name, lang, load(), None
        except Exception as exc:
            return name, lang, [], f"{name}: {exc}"

    articles, failed = [], []
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for name, lang, items, error in pool.map(run, jobs):
            if error or not items:
                failed.append(name)
            fresh = [i for i in items if i["date"] and timedelta(0) <= now - i["date"] <= MAX_AGE]
            for it in sorted(fresh, key=lambda i: i["date"], reverse=True)[:PER_SOURCE]:
                articles.append({
                    "id": hashlib.sha1(it["link"].encode()).hexdigest()[:10], "source": name, "lang": lang,
                    # HBR Italia scrive molti titoli tutti in maiuscolo
                    "title": it["title"].capitalize() if it["title"].isupper() else it["title"], "summary": build.shorten(it["desc"], 600), "url": it["link"],
                    "image": it["image"], "date": it["date"].isoformat(timespec="seconds"),
                })
    build.translate(articles, TRANSLATIONS)
    articles = [a for a in articles if a["lang"] == "it" or a.get("translated")]
    if not articles:
        return
    for art in articles:
        art["topics"] = topics_for(art["title"] + " " + art["summary"])
    articles.sort(key=lambda a: a["date"], reverse=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps({"updated": now.isoformat(timespec="seconds"), "failed": failed,
                               "topics": list(TOPICS), "articles": articles},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(OUT)
    print(f"{len(articles)} articoli di strategia -> {OUT}")


if __name__ == "__main__":
    update()
