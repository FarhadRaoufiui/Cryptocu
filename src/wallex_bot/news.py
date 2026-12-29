"""Recent news for a coin: Google News RSS (default) + optional user RSS feeds.

Headline sentiment is a keyword lexicon on titles only. It is rough and has NOT
been backtested.
"""
import http.client
import ipaddress
import re
import socket
import ssl
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote, urljoin, urlparse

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

# Persian headlines, read as price direction (up = positive). Stems are matched anywhere in a word.
POS_FA = re.compile(r"(افزایش|افزود|صعود|جهش|رشد|گران|رکورد|اوج|بالا رفت|بالارفت|پرواز|سقف)")
NEG_FA = re.compile(r"(کاهش|کاست|نزول|ریزش|افت|ارزان|سقوط|پایین آمد|ریخت|کم شد)")
RELEVANT_FA = re.compile(r"(دلار|(?<![\u0600-\u06FF])ارز(?![\u0600-\u06FF])|طلا|سکه|ریال|تورم|بانک مرکزی|تحریم|نرخ|برجام|مذاکره|هسته|نقدینگی|بورس)")

# Direct RSS feeds that worked (tasnim, fars, jamaran, ecoiran, econa, eghtesadnews did not).
PERSIAN_FEEDS = (
    "https://www.irna.ir/rss", "https://www.isna.ir/rss", "https://www.mehrnews.com/rss",
    "https://www.ilna.ir/rss", "https://www.khabaronline.ir/rss", "https://www.entekhab.ir/fa/rss/allnews",
    "https://donya-e-eqtesad.com/fa/rss/allnews", "https://tejaratnews.com/rss",
    "https://www.boursenews.ir/fa/rss/allnews", "https://www.eghtesadonline.com/rss",
)
PERSIAN_SOURCES = {"irna.ir": "ایرنا", "isna.ir": "ایسنا", "mehrnews.com": "مهر", "ilna.ir": "ایلنا",
                   "khabaronline.ir": "خبرآنلاین", "entekhab.ir": "انتخاب", "donya-e-eqtesad.com": "دنیای اقتصاد",
                   "tejaratnews.com": "تجارت‌نیوز", "boursenews.ir": "بورس‌نیوز", "eghtesadonline.com": "اقتصادآنلاین"}


def headline_score(title):
    """+1 / -1 / 0 for one headline (net of positive and negative keyword hits)."""
    p = len(POS.findall(title)) + len(POS_FA.findall(title))
    n = len(NEG.findall(title)) + len(NEG_FA.findall(title))
    return 1 if p > n else -1 if n > p else 0


def fetch_persian_news(limit=40, timeout=10):
    """Recent Persian headlines about dollar, gold, currency and the economy from the feeds above.
    Returns (items, errors); a feed that fails is reported and skipped."""
    from concurrent.futures import ThreadPoolExecutor

    def one(url):
        try:
            host = urlparse(url).netloc.removeprefix("www.")
            return PERSIAN_SOURCES.get(host, host), _get(url, None, timeout), None
        except (requests.RequestException, ET.ParseError):
            return None, [], f"دریافت فید {urlparse(url).netloc} ناموفق بود."

    with ThreadPoolExecutor(max_workers=len(PERSIAN_FEEDS)) as ex:
        results = list(ex.map(one, PERSIAN_FEEDS))
    errors = [e for _n, _i, e in results if e]
    seen, items = set(), []
    for name, got, _e in results:
        for it in got:
            if not RELEVANT_FA.search(it["title"]):
                continue
            key = re.sub(r"\W+", " ", it["title"])[:80]
            if key not in seen:
                seen.add(key)
                items.append({**it, "source": name})
    items.sort(key=lambda x: x["ts"], reverse=True)
    return items[:limit], errors


def fetch_iranian_market_news(limit=4, timeout=10):
    """Homepage dollar/gold headlines exclusively from Iranian news feeds.

    Filter before limiting; never substitute international headlines when the
    domestic feeds have no relevant news.
    """
    items, errors = fetch_persian_news(limit=200, timeout=timeout)
    topic = re.compile(r"(?<![\u0600-\u06FF])(دلار|طلا|طلای|سکه)(?![\u0600-\u06FF])|نرخ ارز|بازار ارز")
    selected, seen = [], set()
    for item in sorted(items, key=lambda x: x["ts"], reverse=True):
        host = (urlparse(item.get("link", "")).hostname or "").lower()
        if not any(host == source or host.endswith("." + source) for source in PERSIAN_SOURCES):
            continue
        if not topic.search(item["title"]):
            continue
        key = re.sub(r"\W+", " ", item["title"]).strip()
        if key not in seen:
            seen.add(key)
            selected.append(item)
    return selected[:limit], errors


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


_USER_MAX_BYTES = 2 * 1024 * 1024
_USER_MAX_REDIRECTS = 5
_NAT64 = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))
_SPECIAL_V6 = (ipaddress.ip_network("2002::/16"), ipaddress.ip_network("2001::/32"))


def _public_addresses(host, port):
    """Resolve once and reject every address that is not genuinely public."""
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        addresses = [literal]
    else:
        try:
            addresses = [ipaddress.ip_address(row[4][0])
                         for row in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
        except (OSError, ValueError):
            raise requests.RequestException("feed DNS lookup failed")
    def safe(address):
        return (
            address.is_global and not address.is_reserved and not address.is_multicast
            and not getattr(address, "is_site_local", False)
            and not any(address.version == 6 and address in network
                        for network in _NAT64 + _SPECIAL_V6)
            and not (address.version == 6 and address.ipv4_mapped
                     and not safe(address.ipv4_mapped))
        )
    if not addresses or any(not safe(address) for address in addresses):
        raise requests.RequestException("feed address is not public")
    return addresses


def _user_request(url, timeout):
    """Make one request without proxies, connecting to the already checked IP."""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in url) or any(ch.isspace() for ch in url):
        raise requests.RequestException("invalid feed URL")
    try:
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port
    except (ValueError, UnicodeError) as exc:
        raise requests.RequestException("invalid feed URL") from exc
    if parsed.scheme not in ("http", "https") or not host or "@" in parsed.netloc:
        raise requests.RequestException("invalid feed URL")
    try:
        host_ascii = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise requests.RequestException("invalid feed host") from exc
    port = port or (443 if parsed.scheme == "https" else 80)
    addresses = _public_addresses(host_ascii, port)
    address = addresses[0]
    try:
        sock = socket.create_connection((str(address), port), timeout=timeout)
    except OSError as exc:
        raise requests.RequestException(str(exc)) from exc
    try:
        if parsed.scheme == "https":
            context = ssl.create_default_context()
            sock = context.wrap_socket(sock, server_hostname=host_ascii)
        target = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
        if parsed.query:
            target += "?" + quote(parsed.query, safe="=&%:@!$'()*+,;/-._~")
        sock.sendall(("GET " + target + " HTTP/1.1\r\nHost: " +
                      ("[" + host_ascii + "]" if ":" in host_ascii else host_ascii) +
                      (f":{port}" if parsed.port else "") +
                      "\r\nConnection: close\r\nUser-Agent: " +
                      HEADERS["User-Agent"] + "\r\n\r\n").encode("ascii"))
        response = http.client.HTTPResponse(sock)
        response.begin()
        body = response.read(_USER_MAX_BYTES + 1)
        if len(body) > _USER_MAX_BYTES:
            raise requests.RequestException("feed response too large")
        return response.status, {k.lower(): v for k, v in response.getheaders()}, body
    except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
        raise requests.RequestException(str(exc)) from exc
    finally:
        sock.close()


def _get_user_feed(url, timeout=20):
    current = url
    for _ in range(_USER_MAX_REDIRECTS + 1):
        status, headers, body = _user_request(current, timeout)
        if status in (301, 302, 303, 307, 308):
            location = headers.get("location")
            if not location:
                raise requests.RequestException("feed redirect missing location")
            try:
                next_url = urljoin(current, location)
            except (ValueError, UnicodeError) as exc:
                raise requests.RequestException("invalid feed redirect") from exc
            if urlparse(current).scheme == "https" and urlparse(next_url).scheme != "https":
                raise requests.RequestException("insecure feed redirect")
            current = next_url
            continue
        if status < 200 or status >= 300:
            raise requests.RequestException(f"feed returned HTTP {status}")
        items = _parse(body)
        host = urlparse(current).netloc
        for item in items:
            item["source"] = item["source"] or host
        return items
    raise requests.RequestException("too many feed redirects")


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
            items += _get_user_feed(url, timeout)
        except (requests.RequestException, ET.ParseError, ValueError, UnicodeError):
            try:
                host = urlparse(url).netloc
            except (ValueError, UnicodeError):
                host = url
            errors.append(f"دریافت فید {host} ناموفق بود.")
    seen, unique = set(), []
    for it in sorted(items, key=lambda x: x["ts"], reverse=True):
        key = re.sub(r"\W+", " ", it["title"].lower())[:80]
        if key not in seen:
            seen.add(key)
            unique.append(it)
    return unique, errors


def fetch_topic_news(query, limit=12, timeout=20):
    """Google News items for a free-form query (e.g. the dollar or gold). Returns (items, errors)."""
    items = None
    for attempt in range(2):  # one retry: Google News fails now and then
        try:
            items = _get("https://news.google.com/rss/search",
                         {"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"}, timeout)
            break
        except (requests.RequestException, ET.ParseError):
            time.sleep(1)
    if items is None:
        return [], ["دریافت اخبار گوگل ناموفق بود."]
    seen, unique = set(), []
    for it in sorted(items, key=lambda x: x["ts"], reverse=True):
        key = re.sub(r"\W+", " ", it["title"].lower())[:80]
        if key not in seen:
            seen.add(key)
            unique.append(it)
    return unique[:limit], []


MACRO_CATEGORIES = {
    "market": ("بازار جهانی", '("gold price" OR "gold futures" OR "US dollar index" OR "dollar" forex) when:30d'),
    "region": ("ایران و متحدان", '(Iran OR Hezbollah OR Houthi OR Hamas OR Iraq OR Syria OR Russia OR China) '
                                 '(sanctions OR oil OR Hormuz OR war OR economy) when:30d'),
    "domestic": ("داخل ایران", '(Iran rial OR Iran inflation OR "Iran central bank" OR Tehran economy OR Iran sanctions) when:30d'),
}


FA_CATEGORY = ("fa", "منابع خبری فارسی")


def fetch_macro_pool(per_category=34, limit=100, timeout=20, fa_limit=40):
    """Up to `limit` English headlines split across market, regional and domestic Iran categories,
    plus up to `fa_limit` Persian headlines from Iranian news sites (category "fa").
    Each item gets a `category` key. Returns (items, errors)."""
    seen, pool, errors = set(), [], []
    for key, (_label, query) in MACRO_CATEGORIES.items():
        items, errs = fetch_topic_news(query, limit=per_category, timeout=timeout)
        errors += errs
        for it in items:
            dedupe = re.sub(r"\W+", " ", it["title"].lower())[:80]
            if dedupe not in seen:
                seen.add(dedupe)
                pool.append({**it, "category": key})
    pool.sort(key=lambda x: x["ts"], reverse=True)
    pool = pool[:limit]
    fa_items, fa_errors = fetch_persian_news(fa_limit)
    errors += fa_errors
    pool += [{**it, "category": FA_CATEGORY[0]} for it in fa_items]
    return pool, sorted(set(errors))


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
