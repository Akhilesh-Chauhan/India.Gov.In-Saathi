"""Cited pages and their hosts: which hosts are official, which sites the bot can use, and how a page is fetched
(once per URL, cached on disk)."""
import csv
import hashlib
import json
import re
import ssl
import subprocess
import tempfile
import time
import urllib.request
from functools import lru_cache
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

import config

# Official service providers outside gov.in/nic.in (PAN, NPS, RBI). Extend as needed.
EXTRA_OFFICIAL = {"rbi.org.in", "protean-tinfopvt.com", "nsdl.co.in", "utiitsl.com", "licindia.in"}
# Not crawled, but served to the bot from internal DB/API (developers, 14-Oct-2026).
API_SOURCES = {"myscheme.gov.in", "umang.gov.in", "web.umang.gov.in"}
UA = "Mozilla/5.0 (golden-test source checker; NeGD)"


DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
MIN_READABLE = 400  # chars; less means the page needs a browser (JavaScript site)


def _readable(page):
    """Usable text: an API record or indexed copy (what the bot had) even if the live fetch failed, else a live page."""
    if not page or len(page.get("text") or "") < MIN_READABLE:
        return False
    return page.get("content_source", "live page") != "live page" or not page.get("error")


def norm_url(u):
    """Compare URLs ignoring scheme, www., case of host, %-encoding, fragments and trailing slashes."""
    from urllib.parse import unquote
    p = urlsplit((u or "").strip())
    return (p.hostname or "").removeprefix("www.") + unquote(p.path).rstrip("/") + ("?" + p.query if p.query else "")


def bare(host):
    return host.lower().split(":")[0].removeprefix("www.")


def official(host, ingested=frozenset()):
    host = bare(host)
    return host.endswith((".gov.in", ".nic.in")) or host in ("gov.in", "nic.in") or host in ingested or \
        any(host == d or host.endswith("." + d) for d in EXTRA_OFFICIAL)


def fetch(url):
    """(status, final URL, text, TLS note) of a live page; a PDF is read with pdftotext."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        tls = ""
    except urllib.error.URLError as e:
        if not isinstance(getattr(e, "reason", None), ssl.SSLError):
            raise
        # Many gov sites ship incomplete cert chains; still check content but flag it.
        resp = urllib.request.urlopen(req, timeout=30, context=ssl._create_unverified_context())
        tls = " (TLS cert problem)"
    body = resp.read()
    if body[:4] == b"%PDF":
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(body)
            f.flush()
            text = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
    else:
        html = body.decode(resp.headers.get_content_charset() or "utf-8", "replace")
        text = unescape(re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", html, flags=re.S | re.I))
    return resp.status, resp.geturl(), text, tls


def ingested_domains(path=config.INGESTED_CSV):
    """Sources the bot can use: the crawled-site CSV plus the bot's own registry (data/bot_sources.json, if saved)."""
    with open(path, encoding="utf-8-sig") as f:
        domains = {bare(r["Domain"].strip()) for r in csv.DictReader(f)}
    reg = config.BOT_SOURCES_FILE
    if reg.exists():
        domains |= {bare(i["domain"]) for i in json.loads(reg.read_text(encoding="utf-8"))["items"]}
    return frozenset(domains)


SITE_PAGE = re.compile(r"^\|\s*\d+\s*\|.*?\]\((https?://[^/\s)]+)", re.M)  # _site.md page table: "| 1 | [title](page URL) | ..."


def index_domains(root=None):
    """Sites in the developers' export of the bot's live index. The bot can cite these even when they are missing from
    the crawled-site CSV. A site's addresses come from the 'domains' line of its _site.md. A folder with no such list
    (the 'web-...' folders of the export of 18 Nov 2026, whose line reads '(not in the website list)') counts with the
    hosts of the pages it holds, read from the page table of its _site.md (fix of 30 Nov 2026)."""
    return _index_domains(str(root or config.INDEX_EXPORT_DIR))


@lru_cache(maxsize=8)
def _index_domains(root):
    root, domains = Path(root), set()
    for f in sorted(root.glob("*/_site.md")) if root.is_dir() else []:
        text = f.read_text(encoding="utf-8", errors="replace")
        listed = set()
        for line in text[:3000].splitlines():
            if line.startswith("- **domains:**"):
                listed = {bare(d.strip()) for d in line.split(":**", 1)[1].split(",") if "." in d and " " not in d.strip()}
        domains |= listed or {bare(urlsplit(u).hostname or "") for u in SITE_PAGE.findall(text)}
    return frozenset(domains - {""})


def available_to_bot(url, ingested, indexed=frozenset(), evidence=frozenset()):
    """Official and available to the bot. Official (QE decision 6 Nov 2026): a .gov.in / .nic.in or other official host,
    or a site in the bot's index export, its APIs or the ground-truth evidence. Available: the crawled list, the bot's
    registry, the APIs (DB/API), a subdomain of a crawled site, or the index export. Returns (ok, why)."""
    cls = host_class(url, ingested)
    host = bare(urlsplit(url).hostname or "")
    within = lambda sites: host in sites or any(host.endswith("." + d) for d in sites)
    in_index, in_evidence = within(indexed), within(evidence)
    if cls in ("crawled", "DB/API"):
        return True, ""
    if cls == "subdomain-of-crawled":
        return True, "" if in_index else "subdomain of a crawled site (confirm crawler coverage)"
    if in_index:
        return True, ("in the bot's index export, not in the crawled-site list" if cls != "NOT OFFICIAL" else
                      "in the bot's index export (counted as official), not in the crawled-site list")
    if cls == "NOT OFFICIAL" and not in_evidence:
        return False, "not an official or ingested host"
    why = "in the ground-truth evidence (counted as official)" if cls == "NOT OFFICIAL" else "official"
    return False, why + ", but not available to the bot (not in the crawled list, registry, index export or APIs)"


PASSING = ("timed out", "timeout", "temporar", "connection reset", "connection aborted", "remote end closed",
           "eof occurred", "incomplete read")


def passing_fault(page):
    """The page did not open for a reason that can pass: a timeout, a dropped connection, a busy or failing server
    (HTTP 408, 429, 5xx). A refusal (403), a missing page (404) or an unknown host cannot."""
    error, status = str(page.get("error") or "").lower(), page.get("status") or 0
    return bool(error) and (status in (408, 429) or status >= 500 or any(s in error for s in PASSING))


def get_page(url, tries=1):
    """{"status", "final", "text", "tls", "error"} for a URL; cached under data/page_cache. tries: how often the page
    is asked for when it fails with a passing fault (a short wait between)."""
    config.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = config.CACHE_DIR / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    # Official pages change; a stale cache would hide exactly the freshness problems we test for.
    if path.exists() and time.time() - path.stat().st_mtime < config.PAGE_CACHE_HOURS * 3600:
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:  # a cache file cut short by an interrupted run: fetched again
            cached = {"error": "damaged cache file"}
        if not cached.get("error"):  # a timeout is retried on the next run instead of being served for 12 hours
            return cached
    for attempt in range(1, tries + 1):
        try:
            status, final, text, tls = fetch(url)
            page = {"status": status, "final": final, "text": " ".join(text.split()), "tls": tls.strip(), "error": None}
        except Exception as e:  # unreachable link is a finding, keep it
            page = {"status": getattr(e, "code", None), "final": url, "text": "", "tls": "", "error": str(e)[:300]}
        if attempt == tries or not passing_fault(page):
            break
        time.sleep(3 * attempt)
    config.write_atomic(path, json.dumps(page, ensure_ascii=False))
    return page


def host_class(url, ingested):
    """crawled | DB/API | official-not-crawled | subdomain-of-crawled | NOT OFFICIAL."""
    host = bare(urlsplit(url).hostname or "")
    if host in API_SOURCES:
        return "DB/API"
    if host in ingested:
        return "crawled"
    if any(host.endswith("." + d) for d in ingested):
        return "subdomain-of-crawled"
    return "official-not-crawled" if official(host, ingested) else "NOT OFFICIAL"
