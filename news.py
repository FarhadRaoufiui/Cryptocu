"""Recent news for a coin: Google News RSS (default) + optional user RSS feeds.

Headline sentiment is a keyword lexicon on titles only. It is rough and has NOT
been backtested.
"""
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import requests

POS = re.compile(
    r"\b(surg\w*|rall(?:y|ies|ied)|soar\w*|jump\w*|gains?|gained|bullish|record high|all-time high|"
    r"breakout|rebound\w*|approv\w*|adopt\w*|inflows?|upgrade\w*|partnership|rises?|rose|climb\w*|"
    r"recover\w*|boost\w*|optimis\w*|optimist\w*)\b", re.I)
NEG = re.compile(
    r"\b(plunge\w*|crash\w*|drops?|dropped|falls?|fell|slump\w*|tumble\w*|bearish|hack\w*|exploit\w*|"
    r"lawsuit|sues?|sued|bans?|banned|banning|sell-?off|outflows?|liquidat\w*|fraud|scam\w*|decline\w*|"
    r"dump\w*|loses?|lost|warns?|warning|fears?|probe|investigat\w*|collapse\w*|sinks?|slides?|"
    r"stolen|theft|delist\w*|downgrade\w*)\b", re.I)

_cache = {}  # key -> (time, items)
HEADERS = {"User-Agent": "Mozilla/5.0"}


def headline_score(title):
    """+1 / -1 / 0 for one headline (net of positive and negative keyword hits)."""
    p, n = len(POS.findall(title)), len(NEG.findall(title))
    return 1 if p > n else -1 if n > p else 0


def _parse(content):
    root = ET.fromstring(content)
    channel_title = (root.findtext("channel/title") or "").strip()
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3].strip()
        if not source:
            source = channel_title
        if not title:
            continue
        try:
            ts = int(parsedate_to_datetime(it.findtext("pubDate")).timestamp())
        except (TypeError, ValueError):
            ts = 0
        link = (it.findtext("link") or "").strip()
        if not link.startswith(("http://", "https://")):
            link = ""
        items.append({"title": title, "source": source, "ts": ts, "link": link,
                      "sentiment": headline_score(title)})
    return items


def _get(url, params=None, timeout=20):
    key = (url, tuple(sorted((params or {}).items())))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    r = requests.get(url, params=params, timeout=timeout, headers=HEADERS)
    r.raise_for_status()
    items = _parse(r.content)
    host = urlparse(url).netloc
    for it in items:
        it["source"] = it["source"] or host
    _cache[key] = (time.time(), items)
    return items


def _collect(name, ticker, feeds=(), timeout=20):
    """All items (Google News + extra feeds), newest first, de-duplicated by title. Returns (items, errors)."""
    query = f'"{name}" OR {ticker} crypto when:7d'
    errors, items = [], []
    try:
        items += _get("https://news.google.com/rss/search",
                      {"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"}, timeout)
    except (requests.RequestException, ET.ParseError):
        errors.append("دریافت اخبار گوگل ناموفق بود.")
    for url in feeds:
        try:
            items += _get(url, None, timeout)
        except (requests.RequestException, ET.ParseError):
            errors.append(f"دریافت فید {urlparse(url).netloc} ناموفق بود.")
    seen, unique = set(), []
    for it in sorted(items, key=lambda x: x["ts"], reverse=True):
        key = re.sub(r"\W+", " ", it["title"].lower())[:80]
        if key not in seen:
            seen.add(key)
            unique.append(it)
    return unique, errors


def fetch_news(name, ticker, limit=15, timeout=20, sources=None, feeds=()):
    """Recent items for the coin, optionally limited to `sources` (outlet names). Returns (items, errors)."""
    items, errors = _collect(name, ticker, feeds, timeout)
    return filter_sources(items, sources)[:limit], errors


def available_sources(name, ticker, timeout=20, feeds=()):
    """Distinct outlets in the recent news, most active first. Returns (sources, errors)."""
    items, errors = _collect(name, ticker, feeds, timeout)
    counts = {}
    for it in items:
        if it["source"]:
            counts[it["source"]] = counts.get(it["source"], 0) + 1
    return [{"name": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))], errors


def filter_sources(items, sources):
    if not sources:
        return items
    wanted = {s.strip().lower() for s in sources if s and s.strip()}
    return [i for i in items if i["source"].lower() in wanted]


def news_summary(items):
    """Mean headline sentiment in [-1, 1] and its label."""
    if not items:
        return {"score": 0.0, "label": "no_news", "pos": 0, "neg": 0, "neutral": 0}
    pos = sum(1 for i in items if i["sentiment"] > 0)
    neg = sum(1 for i in items if i["sentiment"] < 0)
    score = (pos - neg) / len(items)
    label = "positive" if score >= 0.15 else "negative" if score <= -0.15 else "neutral"
    return {"score": score, "label": label, "pos": pos, "neg": neg, "neutral": len(items) - pos - neg}


def combine(ichimoku_score, ichimoku_max, news):
    """Final evaluation = 70% Ichimoku + 30% news sentiment (weights are a judgement call)."""
    ich_norm = ichimoku_score / ichimoku_max
    news_part = news["score"] if news["label"] != "no_news" else 0.0
    final = 0.7 * ich_norm + 0.3 * news_part
    verdict = "bullish" if final >= 0.3 else "bearish" if final <= -0.3 else "neutral"
    agree = None
    if news["label"] not in ("no_news", "neutral") and abs(ich_norm) >= 0.34:
        agree = (ich_norm > 0) == (news["score"] > 0)
    return {"score": final, "verdict": verdict, "agree": agree}
