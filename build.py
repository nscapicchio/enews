#!/usr/bin/env python3
"""Raccoglie le notizie dai feed ufficiali delle testate e scrive site/data.json.

Solo libreria standard + curl (che usa i certificati di sistema).
Per aggiungere o togliere una fonte, modificare FEEDS o VIDEO_FEEDS.
"""
import concurrent.futures
import hashlib
import html
import json
import re
import subprocess
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import magazine

OUT = Path(__file__).parent / "site" / "data.json"
CACHE = Path(__file__).parent / ".cache" / "translations.json"
PAYWALL_CACHE = CACHE.with_name("paywall.json")
# Servizio gratuito di Google Traduttore, senza chiave né garanzie: riceve solo titoli e sommari pubblici
TRANSLATE_URL = "https://translate.googleapis.com/translate_a/single?client=gtx&tl=it&dt=t&sl="
MAX_AGE = timedelta(hours=72)
PER_FEED = 25
YT = "https://www.youtube.com/feeds/videos.xml?channel_id="

# (testata, url, sezione predefinita; None = da dedurre dalla notizia)
# Entrano solo testate gratuite il cui robots.txt non vieta l'accesso ai programmi di Claude.
# Tolte per questo motivo: ANSA, Rai News, la Repubblica, The Guardian, CNN, France 24, Al Jazeera.
FEEDS = [
    ("askanews", "https://www.askanews.it/feed/", None),
    ("Dire", "https://www.dire.it/feed/", None),
    ("LaPresse", "https://www.lapresse.it/feed/", None),
    ("Sky TG24", "https://tg24.sky.it/rss/tg24.xml", None),
    ("Sky TG24", "https://tg24.sky.it/rss/tg24_mondo.xml", "mondo"),
    ("Il Post", "https://www.ilpost.it/italia/feed/", "italia"),
    ("Il Post", "https://www.ilpost.it/politica/feed/", "italia"),
    ("Il Post", "https://www.ilpost.it/mondo/feed/", "mondo"),
    ("Il Post", "https://www.ilpost.it/europa/feed/", "europa"),
    ("Il Post", "https://www.ilpost.it/economia/feed/", "economia"),
    ("Il Post", "https://www.ilpost.it/scienza/feed/", "scienza"),
    ("Il Post", "https://www.ilpost.it/tecnologia/feed/", "scienza"),
    ("Il Post", "https://www.ilpost.it/cultura/feed/", "cultura"),
    ("Il Post", "https://www.ilpost.it/sport/feed/", "sport"),
    ("Euronews", "https://it.euronews.com/rss", None),
    ("AGI", "https://www.agi.it/cronaca/rss", "italia"),
    ("Adnkronos", "https://www.adnkronos.com/RSS_PrimaPagina.xml", None),
    ("Commissione europea", "https://ec.europa.eu/commission/presscorner/api/rss?language=it", "europa"),
    ("Parlamento europeo", "https://www.europarl.europa.eu/rss/doc/top-stories/it.xml", "europa"),
    ("Il Fatto Quotidiano", "https://www.ilfattoquotidiano.it/feed/", None),
    ("Open", "https://www.open.online/feed/", None),
    ("Internazionale", "https://www.internazionale.it/sitemaps/rss.xml", None),
    # Testate straniere, nella loro lingua (vedi LANGUAGES)
    ("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml", "mondo"),
    ("BBC", "https://feeds.bbci.co.uk/news/world/europe/rss.xml", "europa"),
    ("Time", "https://time.com/feed/", None),
    ("NPR", "https://feeds.npr.org/1004/rss.xml", "mondo"),
    ("Deutsche Welle", "https://rss.dw.com/rdf/rss-en-all", None),
]

# Le fonti non elencate qui scrivono in italiano
LANGUAGES = {name: "en" for name in ("BBC", "Time", "NPR", "Deutsche Welle")}

# Queste testate mescolano articoli liberi e riservati: di ogni articolo si controlla la pagina
# e si tiene solo quello dichiarato "isAccessibleForFree". Nel dubbio si scarta.
# Escluse del tutto perché a pagamento e non verificabili: The New York Times, Le Monde, El País.
CHECK_PAYWALL = {"Il Fatto Quotidiano", "Il Post", "Internazionale"}

FOREIGN_SECTIONS = [
    ("sport", r"/(sports?|football|deportes)/"),
    ("economia", r"/(business|economy|economia|economie)/"),
    ("cultura", r"/(culture|cultura|arts?|entertainment|film|music|books|lifeandstyle|style|travel)/"),
    ("scienza", r"/(tech|technology|tecnologia|science|sciences|ciencia|health|climate|environment|planete)/"),
    ("europa", r"/(europe|europe-news|europa|espana)/"),
]

VIDEO_FEEDS = [
    ("Sky TG24", YT + "UCz6E3lF72mb6uoJ-mOlNo2A"),
    ("Euronews", YT + "UC1mX9vuLOYf8fhaXS_KcDRg"),
]

MONTHS = dict(zip("gen feb mar apr mag giu lug ago set ott nov dic".split(),
                  "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()))

STOPWORDS = set("""
il lo la le gli un uno una di del dello della dei degli delle a al allo alla ai agli alle da dal dalla
dai dagli dalle in nel nello nella nei negli nelle su sul sulla sui sugli sulle the of and to in on for with as at by from after over says is are be its his her new
el la los las del que con por para una un sus les des une dans pour sur aux est au
con per tra fra e ed o
che chi non piu come dopo prima contro anche sono stato stata essere ha hanno si no se ma nuovo nuova
anni anno oggi ieri domani live diretta ultime notizie news video foto ecco cosa quando dove perche
mila milioni primo prima due tre suo sua loro questo questa
""".split())

EUROPE_WORDS = r"\b(ue|unione europea|europa|europe[oaie]|bruxelles|strasburgo|bce|von der leyen|francia|germania|spagna|parigi|berlino|madrid|londra|regno unito|polonia|ungheria|grecia|olanda|belgio|austria|svezia|finlandia)\b"
WORLD_WORDS = r"\b(usa|stati uniti|trump|cina|russia|ucraina|putin|israele|gaza|iran|libano|siria|cuba|onu|nato|india|giappone|africa|brasile|argentina|messico|venezuela|nigeria|kiev|mosca|washington|pechino)\b"

URL_SECTIONS = [
    ("sport", r"/(sport|calcio)/"),
    ("economia", r"/(economia|finanza)/"),
    ("cultura", r"/(cultura|spettacolo|spettacoli|culture|cinema|musica|lifestyle)/"),
    ("scienza", r"/(tecnologia|scienza|salute|ambiente|salute_benessere|green|next)/"),
    ("europa", r"/(europa|my-europe)/"),
    ("mondo", r"/(mondo|esteri)/"),
    ("italia", r"/(cronaca|politica|italia)/"),
]


def fetch(url):
    # Euronews rifiuta alcune intestazioni: per lui si usa curl così com'è
    extra = [] if re.search(r"euronews\.com", url) else [
        "--compressed", "-A", "Mozilla/5.0 (news-reader)",
        "-H", "Accept: application/rss+xml, application/xml;q=0.9, */*;q=0.8"]
    proc = subprocess.run(
        ["curl", "-sSfL", *extra, "--max-time", "25", "--max-filesize", "8000000",
         "--proto", "=https", "--proto-redir", "=https", url],
        capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace").strip())
    return proc.stdout


def local(tag):
    return tag.rsplit("}", 1)[-1]


def clean(text):
    """Toglie HTML e spazi superflui."""
    text = html.unescape(text or "")
    text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    text = re.split(r"\s*(Fonte ?:|The post .{0,200} appeared first)", text)[0]
    return re.sub(r"\s+", " ", text).strip()


def tidy(summary):
    """Toglie le firme che alcune agenzie accodano o antepongono al sommario."""
    summary = re.sub(r"\s*(Questo articolo|L.articolo) .{0,250}proviene da .*$", "", summary)
    return re.sub(r"^\(Adnkronos\)\s*-\s*", "", summary).strip()


def shorten(text, limit):
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:.- ")
    return cut + "…"


def parse_date(raw):
    if not raw:
        return None
    raw = raw.strip()
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        pass
    # Sky TG24 scrive giorni e mesi in italiano ("mar, 29 dic 2026 ...")
    raw = re.sub(r"^\w{3},\s*", "", raw)
    raw = re.sub(r"\b(%s)\b" % "|".join(MONTHS), lambda m: MONTHS[m.group(1)], raw)
    try:
        dt = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def safe_url(url):
    url = (url or "").strip()
    return url if re.match(r"https://[^\s\"'<>]+$", url) else ""


def parse_feed(data):
    root = ET.fromstring(data.strip())  # Il Post ha una riga vuota iniziale
    for node in root.iter():
        if local(node.tag) not in ("item", "entry", "url"):  # "url": sitemap di notizie (CNN)
            continue
        it = {"title": "", "link": "", "desc": "", "date": None, "image": "", "cats": [], "video_id": ""}
        for child in node.iter():
            name, text = local(child.tag), (child.text or "")
            media = "mrss" in child.tag
            if name == "title" and not media and not it["title"]:
                it["title"] = clean(text)
            elif name == "link" and not it["link"]:
                if child.get("href") is None:
                    it["link"] = safe_url(text)
                elif child.get("rel", "alternate") == "alternate":
                    it["link"] = safe_url(child.get("href"))
            elif name in ("description", "summary") and not it["desc"]:
                it["desc"] = clean(text)
                img = re.search(r'<img[^>]+src="(https://[^"]+)"', text)
                if img and not it["image"]:
                    it["image"] = safe_url(img.group(1))
            elif name == "loc":
                if "sitemap-image" in child.tag:
                    it["image"] = it["image"] or safe_url(text)
                elif "sitemap-video" not in child.tag and not it["link"]:
                    it["link"] = safe_url(text)
            elif name in ("pubDate", "published", "date", "publication_date") and not it["date"]:
                it["date"] = parse_date(text)
            elif name in ("enclosure", "content", "thumbnail") and child.get("url"):
                kind = child.get("type", "") + child.get("medium", "")
                if name == "thumbnail" or "image" in kind:
                    it["image"] = it["image"] or safe_url(child.get("url"))
            elif name == "category" and text:
                it["cats"].append(text.strip().lower())
            elif name == "videoId":
                it["video_id"] = text.strip() if re.match(r"[\w-]{11}$", text.strip()) else ""
        if it["title"] and it["link"]:
            yield it


def section_for(item, default, lang):
    if default:
        return default
    path = item["link"].split("://", 1)[1]
    if lang != "it":
        return next((name for name, pattern in FOREIGN_SECTIONS if re.search(pattern, path)), "mondo")
    for name, pattern in URL_SECTIONS:
        if re.search(pattern, path):
            return name
    cats = " ".join(item["cats"])
    for name, words in [("sport", r"sport|calcio|tennis"), ("economia", r"economia|borsa|finanza"),
                        ("cultura", r"cultura|spettacol|cinema|musica|libri"),
                        ("scienza", r"scienz|tecnolog|salute|ambiente"),
                        ("mondo", r"esteri|mondo"), ("italia", r"cronaca|politica|italia")]:
        if re.search(words, cats):
            # Una "politica" o "cronaca" estera non è una notizia italiana
            if name == "italia" and "italia" not in cats:
                break
            return name
    text = (item["title"] + " " + item["desc"][:200] + " " + cats).lower()
    if re.search(WORLD_WORDS, text):
        return "mondo"
    if re.search(EUROPE_WORDS, text):
        return "europa"
    return "italia"


def keywords(title):
    text = unicodedata.normalize("NFKD", title.lower()).encode("ascii", "ignore").decode()
    return {w[:6] for w in re.findall(r"[a-z0-9]{2,}", text) if w not in STOPWORDS}


def similar(a, b, min_shared, min_ratio):
    shared = len(a & b)
    return shared >= min_shared and shared / max(1, min(len(a), len(b))) >= min_ratio


def collect(feeds, label):
    def one(feed):
        source, url = feed[0], feed[1]
        try:
            return feed, list(parse_feed(fetch(url))), None
        except Exception as exc:  # una fonte guasta non deve fermare le altre
            return feed, [], f"{source} ({url}): {exc}"

    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        results = list(pool.map(one, feeds))
    for _, items, error in results:
        if error:
            print(f"[{label}] {error}", file=sys.stderr)
    return results


def translate_text(text, lang):
    proc = subprocess.run(
        ["curl", "-sSf", "--retry", "2", "--retry-delay", "3", "--max-time", "20", "--data-urlencode", "q@-", TRANSLATE_URL + lang],
        input=text.encode(), capture_output=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.decode(errors="replace").strip())
    return "".join(part[0] for part in json.loads(proc.stdout)[0] if part[0])


def translate(articles, path=CACHE):
    """Porta in italiano titolo e sommario. Quelle non riuscite si ritentano al giro dopo."""
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    used, errors, todo = {}, [], {}

    def apply(art, key, result):
        used[key] = result
        art["originalTitle"] = art["title"]
        art["title"], art["summary"] = result
        art["translated"] = True

    for art in articles:
        if art["lang"] == "it":
            continue
        key = hashlib.sha1(f"{art['lang']}|{art['title']}|{art['summary']}".encode()).hexdigest()
        if key in cache:
            apply(art, key, cache[key])
        else:
            todo.setdefault(art["lang"], []).append((art, key))

    # Più articoli per richiesta: troppe richieste ravvicinate vengono rifiutate
    for lang, waiting in todo.items():
        batches, size = [[]], 0
        for art, key in waiting:
            length = len(art["title"]) + len(art["summary"])
            if batches[-1] and size + length > 3500:
                batches.append([])
                size = 0
            batches[-1].append((art, key))
            size += length
        for batch in batches:
            if len(errors) >= 3:  # servizio bloccato: si riprova al giro dopo
                break
            text = "\n".join(f"{art['title']}\n{art['summary'] or '-'}" for art, _ in batch)
            try:
                lines = translate_text(text, lang).strip().split("\n")
                if len(lines) != 2 * len(batch):
                    raise ValueError("risposta con righe mancanti")
            except Exception as exc:
                errors.append(str(exc))
                continue
            for (art, key), title, summary in zip(batch, lines[::2], lines[1::2]):
                apply(art, key, [title.strip(), "" if summary.strip() == "-" else summary.strip()])
            time.sleep(1)

    if errors:
        print(f"[traduzione] {len(errors)} non riuscite: {errors[0]}", file=sys.stderr)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(used or cache, ensure_ascii=False), encoding="utf-8")


def is_free(url):
    """True o False secondo quanto dichiara la pagina; None se non si riesce a leggerla."""
    try:
        page = fetch(url).decode("utf-8", "replace")
    except Exception:
        return None
    flags = re.findall(r'"isAccessibleForFree"\s*:\s*"?(true|false)', page, re.I)
    return bool(flags) and all(flag.lower() == "true" for flag in flags)


def drop_paywalled(articles):
    try:
        cache = json.loads(PAYWALL_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    todo = [a["url"] for a in articles if a["source"] in CHECK_PAYWALL and a["url"] not in cache]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for url, free in zip(todo, pool.map(is_free, todo)):
            if free is not None:  # se la lettura fallisce si riprova al giro dopo
                cache[url] = free
    current = {a["url"] for a in articles}
    PAYWALL_CACHE.parent.mkdir(exist_ok=True)
    PAYWALL_CACHE.write_text(json.dumps({u: f for u, f in cache.items() if u in current}), encoding="utf-8")
    return [a for a in articles if a["source"] not in CHECK_PAYWALL or cache.get(a["url"])]


def build():
    now = datetime.now(timezone.utc)
    articles, seen, failed = [], set(), set()
    for (source, _, default), items, error in collect(FEEDS, "notizie"):
        if error:
            failed.add(source)
        kept = 0
        lang = LANGUAGES.get(source, "it")
        for it in sorted(items, key=lambda i: i["date"] or now - MAX_AGE, reverse=True):
            date = it["date"]
            if not date or now - date > MAX_AGE or kept >= PER_FEED:
                continue
            key = it["link"].split("?")[0].rstrip("/")
            title_key = (source, it["title"].lower())
            if key in seen or title_key in seen:
                continue
            seen.update({key, title_key})
            kept += 1
            desc = "" if it["desc"].lower() == it["title"].lower() else it["desc"]
            articles.append({
                "id": hashlib.sha1(key.encode()).hexdigest()[:10],
                "source": source,
                "lang": lang,
                "section": section_for(it, default, lang),
                "title": it["title"].strip("+ "),
                "summary": shorten(tidy(desc), 900),
                "url": it["link"],
                "image": it["image"],
                "date": min(date, now).isoformat(timespec="seconds"),
                "isVideo": "/video" in it["link"],
            })
    if not articles:
        raise SystemExit("Nessuna notizia scaricata: data.json lasciato com'era.")
    articles.sort(key=lambda a: a["date"], reverse=True)

    articles = drop_paywalled(articles)
    translate(articles)
    # Le estere si pubblicano solo in italiano: quelle non tradotte aspettano il giro dopo
    articles = [a for a in articles if a["lang"] == "it" or a.get("translated")]

    videos = []
    for (source, _), items, error in collect(VIDEO_FEEDS, "video"):
        for it in items:
            if it["video_id"] and it["date"] and now - it["date"] <= MAX_AGE:
                videos.append({"id": it["video_id"], "source": source, "title": it["title"],
                               "date": min(it["date"], now).isoformat(timespec="seconds")})
    videos.sort(key=lambda v: v["date"], reverse=True)

    # Raggruppa le notizie sullo stesso fatto: confronto solo con la capofila, per evitare catene
    clusters = []
    for art in articles:
        words = keywords(art["title"])
        for cluster in clusters:
            if similar(words, cluster["words"], 3, 0.45):
                cluster["items"].append(art)
                break
        else:
            clusters.append({"words": words, "items": [art]})

    for cluster in clusters:
        items = cluster["items"]
        cluster_id = items[-1]["id"]  # la più vecchia: l'id resta stabile nel tempo
        sources = len({a["source"] for a in items})
        matched = [v["id"] for v in videos if similar(keywords(v["title"]), cluster["words"], 3, 0.4)][:3]
        for art in items:
            art["story"] = cluster_id
            art["coverage"] = sources
            art["videos"] = matched

    OUT.parent.mkdir(exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps({
        "updated": now.isoformat(timespec="seconds"),
        "failed": sorted(failed),
        "articles": articles,
        "videos": videos,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(OUT)
    magazine.update(articles, videos)
    print(f"{len(articles)} notizie, {len(videos)} video -> {OUT}")


if __name__ == "__main__":
    build()
    import strategia
    try:
        strategia.update()
    except Exception as exc:  # la pagina specialistica non deve bloccare le notizie
        print(f"[strategia] {exc}", file=sys.stderr)
