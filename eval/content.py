"""What the bot actually had for a cited URL (fix of 5 Nov 2026).

The bot answers from its crawled index (exported in config.INDEX_EXPORT_DIR) and, for schemes and services, from
two UMANG APIs (myScheme search, UMANG all-services). Checking its answers against today's live page is unfair when the
page changed after the crawl, and impossible for myScheme pages (JavaScript only). content_for(url) returns the text the
bot had: the API record for myScheme / UMANG URLs, else the indexed copy of the page, else None (caller uses the live page).
"""
import json
import re
from functools import lru_cache
from urllib.parse import parse_qs, unquote, urlsplit

import config

META_URL = re.compile(r"^- \*\*url:\*\* (.*)$", re.M)
META_CRAWLED = re.compile(r"^- \*\*crawledAt:\*\* (.*)$", re.M)
CHUNK_HDR = re.compile(r"^## Chunk \d+ of \d+.*$", re.M)
CHUNK_ID = re.compile(r"^chunkId: `.*$", re.M)


def url_key(u):
    """host (no www) + decoded path (no trailing slash, no index.html) + sorted query; scheme and case of host ignored."""
    p = urlsplit((u or "").strip())
    host = (p.hostname or "").lower().removeprefix("www.")
    path = re.sub(r"/(index|default)\.(html?|aspx?|php)$", "", unquote(p.path)).rstrip("/")
    q = "&".join(sorted(p.query.split("&"))) if p.query else ""
    return host + path + ("?" + q if q else "")


@lru_cache(maxsize=1)
def _url_map():
    """{url_key: relative file} for every indexed page; cached on disk next to the page cache."""
    root = config.INDEX_EXPORT_DIR
    if not root.is_dir():
        return {}
    cache = config.CACHE_DIR / "index_url_map.json"
    files = sorted(p for p in root.glob("*/*.md") if p.name != "_site.md")
    stamp = f"{root}|{len(files)}"
    if cache.exists():
        try:
            d = json.loads(cache.read_text(encoding="utf-8"))
        except ValueError:  # cut short by an interrupted run: built again below
            d = {}
        if d.get("stamp") == stamp:
            return d["map"]
    m = {}
    for p in files:
        with p.open(encoding="utf-8", errors="replace") as f:
            head = f.read(2500)
        u = META_URL.search(head)
        if u:
            m.setdefault(url_key(u.group(1).strip()), str(p.relative_to(root)))
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    config.write_atomic(cache, json.dumps({"stamp": stamp, "map": m}))
    return m


def _index_page_text(rel):
    t = (config.INDEX_EXPORT_DIR / rel).read_text(encoding="utf-8", errors="replace")
    head, _, body = t.partition("\n---\n")
    crawled = (META_CRAWLED.search(head).group(1)[:10] if META_CRAWLED.search(head) else "")
    text = ""
    for chunk in CHUNK_HDR.split(CHUNK_ID.sub("", body)):
        c = " ".join(chunk.split()).strip(" -")
        if not c:
            continue
        probe = c[:60]
        k = text.rfind(probe, max(0, len(text) - 3000)) if text and len(probe) == 60 else -1
        if k != -1 and c.startswith(text[k:]):  # the chunker repeats the tail of the previous chunk
            c = c[len(text) - k:]
        text = (text + " " + c).strip()
    return text, crawled


@lru_cache(maxsize=1)
def _myscheme():
    p = config.API_SNAPSHOT_DIR / "myscheme_search.json"
    return {r.get("slug"): r for r in json.loads(p.read_text(encoding="utf-8"))} if p.exists() else {}


@lru_cache(maxsize=1)
def _umang():
    p = config.API_SNAPSHOT_DIR / "umang_allservices.json"
    return {str(r.get("serviceId")): r for r in json.loads(p.read_text(encoding="utf-8")).get("addServiceList", [])} if p.exists() else {}


def _snapshot_day():
    p = config.API_SNAPSHOT_DIR / "snapshot.json"
    return json.loads(p.read_text(encoding="utf-8")).get("fetched_at", "")[:10] if p.exists() else ""


def _api_text(url):
    p = urlsplit(url)
    host = (p.hostname or "").lower().removeprefix("www.")
    if host == "myscheme.gov.in":
        m = re.match(r"^/schemes/([^/?#]+)", p.path)
        r = _myscheme().get(m.group(1)) if m else None
        if r:
            fields = [f"{k}: {v}" for k, v in r.items() if k not in ("id", "priority") and v not in (None, "", "None", [])]
            return " | ".join(fields), f"myScheme API record '{r.get('slug')}' (snapshot {_snapshot_day()})"
    if host.endswith("umang.gov.in"):
        qs = parse_qs(p.query)
        dept = (qs.get("dept_id") or [None])[0]
        if not dept:
            m = re.search(r"dept/(\d+)", unquote(p.path + "?" + p.query))
            dept = m.group(1) if m else None
        r = _umang().get(str(dept)) if dept else None
        if r:
            keys = ("serviceName", "description", "categoryName", "multicatname", "alliases", "website", "contact", "email",
                    "workingHours", "url")
            return " | ".join(f"{k}: {r.get(k)}" for k in keys if r.get(k)), f"UMANG all-services API record dept {dept} (snapshot {_snapshot_day()})"
    return None


SUPP_SECTION = re.compile(r"^## (Passage|Live page) \d+ · (.*)$", re.M)
SUPP_CHUNK = re.compile(r"^chunkId: (?:`([0-9a-f]{32})`)?.*$", re.M)


def supplement_key(u):
    """url_key without the query keys that only pick the language or region of the same PIB release (lang, reg)."""
    k = url_key(u)
    if "?" not in k:
        return k
    base, q = k.split("?", 1)
    q = "&".join(p for p in q.split("&") if p.split("=")[0].lower() not in ("lang", "reg"))
    return base + ("?" + q if q else "")


EXPORTED = re.compile(r"^- \*\*Exported:\*\* (\d{4})-(\d{2})-(\d{2})", re.M)


def export_day():
    """The day the index export was made, as YYYYMMDD (from its README), or "" when it cannot be read."""
    readme = config.INDEX_EXPORT_DIR / "README.md"
    m = EXPORTED.search(readme.read_text(encoding="utf-8", errors="replace")[:2000]) if readme.exists() else None
    return "".join(m.groups()) if m else ""


def read_supplement(root, after=""):
    """{supplement_key: page} for the index supplement (<root>/<date>/<site>/<page>.md): passages of the bot's index that
    are not in the export, as the developers quoted them (excerpts), and sentences of the same page read live by the QE
    side. page = {"url", "file", "date", "passages": [{"chunk", "text"}], "live": [text]}. A dated folder that is not
    later than `after` (the day of the export, YYYYMMDD) is left out: an export made on or after that day is the full
    copy of the index and takes its place (18 Nov 2026)."""
    out = {}
    for p in sorted(root.glob("*/*/*.md")) if root.is_dir() else []:
        folder = p.relative_to(root).parts[0]
        if after and re.fullmatch(r"\d{8}", folder) and folder <= after:
            continue
        head, _, body = p.read_text(encoding="utf-8").partition("\n---\n")
        u = META_URL.search(head)
        if not u:
            continue
        page = {"url": u.group(1).strip(), "file": str(p.relative_to(root)), "date": p.relative_to(root).parts[0],
                "passages": [], "live": []}
        parts = SUPP_SECTION.split(body)  # [before, kind, heading, text, kind, heading, text, ...]
        for kind, text in zip(parts[1::3], parts[3::3]):
            chunk = SUPP_CHUNK.search(text)
            text = " ".join(SUPP_CHUNK.sub("", text).split())
            if not text:
                continue
            if kind == "Passage":
                page["passages"].append({"chunk": chunk.group(1) if chunk else None, "text": text})
            else:
                page["live"].append(text)
        out[supplement_key(page["url"])] = page  # a later dated folder replaces an earlier one for the same page
    return out


@lru_cache(maxsize=1)
def _supplement():
    """The index supplement that still applies: the dated folders later than the index export on this machine."""
    return read_supplement(config.INDEX_SUPPLEMENT_DIR, after=export_day())


def supplement_for(url):
    """The index-supplement page for this URL, or None."""
    return _supplement().get(supplement_key(url)) if config.CONTENT_FROM_INDEX else None


def supplement_urls():
    """URLs of the pages in the index supplement (pages of the bot's index that are not in the export)."""
    return [p["url"] for p in _supplement().values()]


def supplement_text(url):
    """The supplement's passages for this URL as the content checks read them, or "". The passages are excerpts: the
    text says so, and the caller adds it to the indexed or live copy of the page, never uses it in place of the page."""
    page = supplement_for(url)
    if not page:
        return ""
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    d = page["date"]
    day = f"{int(d[6:8])} {months[int(d[4:6]) - 1]} {d[:4]}" if re.fullmatch(r"\d{8}", d) else d
    text = (f"PASSAGES OF THIS PAGE IN THE BOT'S INDEX (crawled after the index export; excerpts the developers gave "
            f"on {day}, the page holds more): " + " ... ".join(x["text"] for x in page["passages"]))
    if page["live"]:
        text += " | THE SAME PAGE, READ LIVE BY THE QE SIDE: " + " ... ".join(page["live"])
    return text


def content_for(url):
    """(text, label) of what the bot had for this URL, or (None, None). A page of the index supplement that is not in
    the export returns (None, None): its passages are excerpts, so the caller reads the live page and adds
    supplement_text(url) to it."""
    if not config.CONTENT_FROM_INDEX:
        return None, None
    api = _api_text(url)
    if api:
        return api
    rel = _url_map().get(url_key(url))
    if rel:
        text, crawled = _index_page_text(rel)
        label = f"indexed copy (crawled {crawled}, {config.INDEX_EXPORT_DIR.name}/{rel})"
        later = supplement_text(url)  # the page was crawled again after the export
        if later:
            text += " | NEWER COPY OF THIS PAGE (where it differs from the text above, this is what the bot has now). " + later
            label += f" + index supplement ({supplement_for(url)['file']})"
        return text, label
    return None, None


def page_for_checks(url, page):
    """The cited page as the content checks read it. `page` is the live fetch (pages.get_page). The text is what the bot
    had when we hold it (API record or indexed copy; "content_source" says which); for a page that is only in the index
    supplement, the live page with the supplement's passages added (a page that did not open stays unreadable: an
    excerpt never stands in for the page); else the live page."""
    text, label = content_for(url)
    if text:
        return {**page, "live_text_chars": len(page.get("text") or ""), "text": text, "content_source": label}
    extra = supplement_text(url)
    if extra and page.get("text") and not page.get("error"):
        return {**page, "text": page["text"] + " | " + extra,
                "content_source": f"live page + index supplement ({supplement_for(url)['file']})"}
    return {**page, "content_source": "live page"}

