"""Free external evidence checks that complement the ML model.

 1. Google Fact Check Tools  - has a fact-checker already rated this claim?   (free, API key)
 2. Safe Browsing v4         - are links in the text known phishing/malware? (free, non-commercial, API key)
 3. GNews                    - is the claim covered by news outlets?          (free: 100 req/day, API key)
    Google News RSS          - same idea, no key (unofficial feed, fallback)

Every check degrades gracefully: no key / no internet / API error -> the check
reports a status and the app still works with the ML result alone.
Results are cached in memory so repeated checks do not burn your daily quota.
"""
import os
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import requests

TIMEOUT = 8
_cache = {}


# ---------- config ----------
def _load_env():
    """Tiny .env reader (no extra dependency)."""
    env = Path(__file__).resolve().parent.parent / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()


def key(name):
    v = os.environ.get(name, "").strip()
    return v if v and not v.startswith("PASTE_") else ""


def api_status():
    return {"google_key": bool(key("GOOGLE_API_KEY")), "gnews_key": bool(key("GNEWS_API_KEY")),
            "parallel_key": bool(key("PARALLEL_API_KEY"))}


# ---------- helpers ----------
STOP = set("the a an and or of to in on at for with by from is are was were be been this that these those "
           "it its as but not no yes will would can could has have had do does did you your we our they their "
           "he she his her them i me my so if than then there here about after before over under into out up "
           "new says said".split())


def keywords(text, n=8):
    words = re.findall(r"[a-z][a-z'-]{2,}", text.lower())
    seen, out = set(), []
    for w in words:
        if w not in STOP and w not in seen:
            seen.add(w)
            out.append(w)
    return out[:n]


def claim_query(text, max_words=14):
    """Short claim-like query: first sentence/line, capped in length."""
    first = re.split(r"(?<=[.!?])\s+|\n", text.strip(), maxsplit=1)[0]
    first = re.sub(r"https?://\S+", "", first)
    first = re.sub(r"^(subject|breaking|shocking|urgent)\s*:\s*", "", first, flags=re.I)
    return " ".join(first.split()[:max_words]).strip()


def extract_urls(text):
    urls = re.findall(r"(?:https?://|www\.)[^\s<>\"')]+", text, flags=re.I)
    clean = []
    for u in urls:
        u = u.rstrip(".,;:!?)")
        if u.lower().startswith("www."):
            u = "http://" + u
        if u not in clean:
            clean.append(u)
    return clean[:20]


def _cached(k, fn):
    if k not in _cache:
        _cache[k] = fn()
    return _cache[k]


# ---------- 1. Fact Check Tools ----------
FALSE_WORDS = re.compile(r"false|fake|incorrect|misleading|pants|hoax|fabricat|no evidence|baseless|"
                         r"unproven|scam|satire|manipulated|doctored|not true|wrong|mostly false|distorts", re.I)
TRUE_WORDS = re.compile(r"^(true|correct|accurate|mostly true|largely true|verified)\b", re.I)


def fact_check(text):
    k = key("GOOGLE_API_KEY")
    if not k:
        return {"name": "Fact-checkers", "status": "no_key",
                "message": "Add GOOGLE_API_KEY to .env to search Snopes, AFP, BOOM and other fact-checkers."}
    q = claim_query(text)
    if len(q) < 8:
        return {"name": "Fact-checkers", "status": "skipped", "message": "Text too short to search."}

    def call():
        r = requests.get("https://factchecktools.googleapis.com/v1alpha1/claims:search",
                         params={"query": q, "languageCode": "en", "pageSize": 5, "key": k},
                         timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()

    try:
        data = _cached(("fc", q), call)
    except Exception as e:                                # noqa: BLE001
        return {"name": "Fact-checkers", "status": "error", "message": f"Lookup failed: {_short(e)}"}

    results = []
    for c in data.get("claims", []):
        for rv in c.get("claimReview", [])[:1]:
            results.append({
                "claim": c.get("text", ""), "claimant": c.get("claimant", ""),
                "publisher": (rv.get("publisher") or {}).get("name", ""),
                "rating": rv.get("textualRating", ""), "url": rv.get("url", ""),
            })
    if not results:
        return {"name": "Fact-checkers", "status": "none", "query": q,
                "message": "No fact-check found for this claim. That does not make it true."}
    verdict = "mixed"
    ratings = [r["rating"] for r in results]
    if any(FALSE_WORDS.search(x) for x in ratings):
        verdict = "false"
    elif all(TRUE_WORDS.search(x) for x in ratings if x):
        verdict = "true"
    return {"name": "Fact-checkers", "status": "found", "verdict": verdict, "query": q, "results": results,
            "message": {"false": "A fact-checker rated a matching claim as false or misleading.",
                        "true": "Fact-checkers rated a matching claim as true.",
                        "mixed": "Fact-checkers reviewed a similar claim - read the ratings."}[verdict]}


# ---------- 2. Safe Browsing ----------
def link_check(text):
    urls = extract_urls(text)
    if not urls:
        return {"name": "Link safety", "status": "no_links", "message": "No links in the text."}
    k = key("GOOGLE_API_KEY")
    if not k:
        return {"name": "Link safety", "status": "no_key", "urls": urls,
                "message": "Add GOOGLE_API_KEY to .env to check links with Google Safe Browsing."}
    body = {
        "client": {"clientId": "text-detector-student-project", "clientVersion": "1.0"},
        "threatInfo": {
            "threatTypes": ["MALWARE", "SOCIAL_ENGINEERING", "UNWANTED_SOFTWARE", "POTENTIALLY_HARMFUL_APPLICATION"],
            "platformTypes": ["ANY_PLATFORM"], "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": u} for u in urls]},
    }

    def call():
        r = requests.post("https://safebrowsing.googleapis.com/v4/threatMatches:find",
                          params={"key": k}, json=body, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()

    try:
        data = _cached(("sb", tuple(urls)), call)
    except Exception as e:                                # noqa: BLE001
        return {"name": "Link safety", "status": "error", "urls": urls, "message": f"Lookup failed: {_short(e)}"}
    matches = data.get("matches", [])
    if matches:
        flagged = sorted({(m["threat"]["url"], m["threatType"]) for m in matches})
        return {"name": "Link safety", "status": "unsafe", "urls": urls,
                "flagged": [{"url": u, "threat": t.replace("_", " ").lower()} for u, t in flagged],
                "message": "Google Safe Browsing lists a link in this text as potentially unsafe.",
                "attribution": "Advisory provided by Google"}
    return {"name": "Link safety", "status": "clean", "urls": urls,
            "message": "Links are not on Google's unsafe lists. New phishing sites may not be listed yet."}


# ---------- 3. News coverage ----------
def _gnews(q, k):
    r = requests.get("https://gnews.io/api/v4/search",
                     params={"q": q, "lang": "en", "max": 10, "apikey": k}, timeout=TIMEOUT)
    r.raise_for_status()
    return [{"title": a.get("title", ""), "source": (a.get("source") or {}).get("name", ""),
             "url": a.get("url", ""), "published": a.get("publishedAt", "")}
            for a in r.json().get("articles", [])]


def _google_rss(q):
    r = requests.get("https://news.google.com/rss/search",
                     params={"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"},
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=TIMEOUT)
    r.raise_for_status()
    out = []
    for item in ET.fromstring(r.content).iter("item"):
        src = item.find("source")
        out.append({"title": (item.findtext("title") or ""), "source": src.text if src is not None else "",
                    "url": item.findtext("link") or "", "published": item.findtext("pubDate") or ""})
    return out[:15]


def news_coverage(text):
    q = claim_query(text)
    kws = keywords(q)
    if len(kws) < 2:
        return {"name": "News coverage", "status": "skipped", "message": "Text too short to search."}
    query = " ".join(kws[:6])
    k = key("GNEWS_API_KEY")
    source = "GNews" if k else "Google News RSS"
    try:
        arts = _cached(("news", source, query), lambda: _gnews(query, k) if k else _google_rss(query))
    except Exception as e:                                # noqa: BLE001
        return {"name": "News coverage", "status": "error", "message": f"Lookup failed: {_short(e)}"}

    need = max(2, int(len(kws[:6]) * 0.6 + 0.5))          # >=60% of keywords must appear in the headline
    related = [a for a in arts if sum(w in a["title"].lower() for w in kws[:6]) >= need]
    if not related:
        return {"name": "News coverage", "status": "none", "source": source, "query": query,
                "message": "No news outlet headline matches this claim. A real, major story is usually reported widely."}
    return {"name": "News coverage", "status": "found", "source": source, "query": query,
            "articles": related[:5],
            "message": f"{len(related)} related headline(s) found. Read them: related coverage does not prove the claim."}



# ---------- 4. Parallel web search (excerpts from sources) ----------
def web_evidence(text):
    """Parallel Search API: ranked web pages + text excerpts about the claim.
    Shown to the user as evidence to read; it does not by itself decide the verdict."""
    k = key("PARALLEL_API_KEY")
    if not k:
        return {"name": "Web evidence", "status": "no_key",
                "message": "Add PARALLEL_API_KEY to .env to see source excerpts about this claim."}
    claim = claim_query(text, 20)
    kws = keywords(claim)
    if len(kws) < 2:
        return {"name": "Web evidence", "status": "skipped", "message": "Text too short to search."}
    body = {
        "objective": f'Is this claim true? Find reporting or fact-checks that confirm or contradict it: "{claim}"',
        "search_queries": [" ".join(kws[:5]), " ".join(kws[:4]) + " fact check", " ".join(kws[:4]) + " news"],
        "mode": "basic",
        "max_chars_total": 4000,
        "advanced_settings": {"max_results": 6},
    }

    def call():
        r = requests.post("https://api.parallel.ai/v1/search", headers={"x-api-key": k},
                          json=body, timeout=20)
        r.raise_for_status()
        return r.json()

    try:
        data = _cached(("par", claim), call)
    except Exception as e:                                # noqa: BLE001
        return {"name": "Web evidence", "status": "error", "message": f"Lookup failed: {_short(e)}"}
    items = []
    for x in data.get("results", [])[:5]:
        ex = " ".join((x.get("excerpts") or [])[:1]).replace("\n", " ").strip()
        items.append({"title": x.get("title") or x.get("url", ""), "url": x.get("url", ""),
                      "published": x.get("publish_date") or "", "excerpt": ex[:280]})
    if not items:
        return {"name": "Web evidence", "status": "none", "message": "No pages found for this claim."}
    return {"name": "Web evidence", "status": "found", "source": "Parallel", "items": items,
            "message": "Pages found. Read the excerpts: they show what sources say, not a verdict."}


def _short(e):
    s = str(e)
    return re.sub(r"key=[^&\s]+", "key=***", s)[:140]


# ---------- run + combine ----------
def gather(kind, text):
    jobs = {}
    with ThreadPoolExecutor(max_workers=4) as ex:
        if kind == "news":
            jobs["fact"] = ex.submit(fact_check, text)
            jobs["news"] = ex.submit(news_coverage, text)
            jobs["web"] = ex.submit(web_evidence, text)
        jobs["links"] = ex.submit(link_check, text)
        return {k: f.result() for k, f in jobs.items()}


def combine(kind, ml_label, ml_verdict, evidence):
    """Merge ML result with API evidence into one final verdict."""
    status = "bad" if ml_label else "good"
    verdict, reasons = ml_verdict, []
    fc, ln, nw = evidence.get("fact"), evidence.get("links"), evidence.get("news")

    if ln and ln["status"] == "unsafe":
        status, verdict = "bad", ("Spam / phishing - unsafe link" if kind != "news" else "Contains an unsafe link")
        reasons.append("Google Safe Browsing flagged a link.")
    if fc and fc["status"] == "found":
        if fc["verdict"] == "false":
            status, verdict = "bad", "Debunked by fact-checkers"
            reasons.append("A fact-checker rated a matching claim false or misleading.")
        elif fc["verdict"] == "true" and status != "bad":
            status, verdict = "good", "Supported by fact-checkers"
            reasons.append("Fact-checkers rated a matching claim as true.")
    if kind == "news" and status == "good" and not (fc and fc["status"] == "found" and fc["verdict"] == "true"):
        if nw and nw["status"] == "found":
            reasons.append("Related headlines exist, but the text model cannot confirm the claim itself.")
        elif nw and nw["status"] == "none" and not (fc and fc["status"] == "found"):
            status, verdict = "unverified", "Unverified - no news coverage found"
            reasons.append("The writing style looks normal, but no outlet reports this claim.")
        else:
            status, verdict = "unverified", "Not verified - online checks unavailable"
            reasons.append("The writing style looks normal, but the claim could not be checked online.")
    if not reasons:
        reasons.append("Based on the text model alone." if not any(
            e["status"] in ("found", "clean", "none") for e in evidence.values()) else
            "No API evidence changed the text model's result.")
    return {"status": status, "verdict": verdict, "reasons": reasons}
