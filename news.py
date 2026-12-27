"""Recent news for a coin (Google News RSS, no API key) + a crude headline sentiment.

The sentiment is a keyword lexicon applied to headlines only. It is rough: it
does not understand negation or sarcasm, and it has NOT been backtested.
"""
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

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

_cache = {}  # query -> (time, items)
RAW_LIMIT = 100  # items kept per query so the UI can filter by source and count


def headline_score(title):
    """+1 / -1 / 0 for one headline (net of positive and negative keyword hits)."""
    p, n = len(POS.findall(title)), len(NEG.findall(title))
    return 1 if p > n else -1 if n > p else 0


def _fetch_raw(name, ticker, timeout=20):
    """All recent items (up to RAW_LIMIT) for the coin's Google News query."""
    query = f'"{name}" OR {ticker} crypto when:7d'
    hit = _cache.get(query)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    r = requests.get(
        "https://news.google.com/rss/search",
        params={"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"},
        timeout=timeout, headers={"User-Agent": "Mozilla/5.0"},
    )
    r.raise_for_status()
    root = ET.fromstring(r.content)
    items, seen = [], set()
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src_el = it.find("source")
        source = (src_el.text or "").strip() if src_el is not None else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3].strip()
        key = re.sub(r"\W+", " ", title.lower())[:80]
        if not title or key in seen:
            continue
        seen.add(key)
        try:
            ts = int(parsedate_to_datetime(it.findtext("pubDate")).timestamp())
        except (TypeError, ValueError):
            ts = 0
        link = (it.findtext("link") or "").strip()
        if not link.startswith(("http://", "https://")):
            link = ""
        items.append({"title": title, "source": source, "ts": ts, "link": link,
                      "sentiment": headline_score(title)})
    items.sort(key=lambda x: x["ts"], reverse=True)
    items = items[:RAW_LIMIT]
    _cache[query] = (time.time(), items)
    return items


def fetch_news(name, ticker, limit=15, timeout=20, sources=None):
    """Recent news, optionally filtered to `sources` (outlet names) and capped at `limit`."""
    items = _fetch_raw(name, ticker, timeout)
    if sources:
        wanted = {s.strip().lower() for s in sources if s and s.strip()}
        if wanted:
            items = [i for i in items if i["source"].lower() in wanted]
    return items[:limit]


def available_sources(name, ticker, timeout=20):
    """Distinct outlets in the coin's recent news, most active first."""
    counts = {}
    for it in _fetch_raw(name, ticker, timeout):
        if it["source"]:
            counts[it["source"]] = counts.get(it["source"], 0) + 1
    return [{"name": k, "count": v} for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]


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
