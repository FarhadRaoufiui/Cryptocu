"""Local web app: type a coin, get a 7-day Ichimoku (daily) outlook.

Run:  python app.py   then open http://127.0.0.1:5000
"""
import re
import time

import xml.etree.ElementTree as ET

import requests
from flask import Flask, Response, jsonify, render_template, request

from wallex_bot.advice import advise
from wallex_bot.openapi import SPEC
from wallex_bot.candle_patterns import scan_series
from wallex_bot.forecast import calibrate, forecast
from wallex_bot import macro as macro_assets
from wallex_bot import news as macro_news
from wallex_bot.macro import analyze as macro_analyze, asset_news
from wallex_bot.news import available_sources, combine, fetch_macro_pool, fetch_news, news_summary
from wallex_bot.price_action import analyze as price_action
from wallex_bot.trade_plan import plan as trade_plan
from wallex_bot.trendlines import detect, points_for_chart
from wallex_bot.daily_strategy import analyze_daily, backtest as daily_backtest
from wallex_bot.portfolio import build_all as build_portfolios, to_usdt, usdt_rate
from wallex_bot.upside import screen as upside_screen
from wallex_bot.signal_engine import analyze, parse_params
from wallex_bot.wallex_client import RES_SECONDS, VALID_RESOLUTIONS, get_candles, get_markets, get_symbols

app = Flask(__name__)
_cache = {"symbols": None, "at": 0}
_upside_cache = {"key": None, "at": 0, "data": None}
_downside_cache = {"key": None, "at": 0, "data": None}
_portfolio_cache = {"key": None, "at": 0, "data": None}
_macro_cache = {"at": 0, "fetched": 0, "data": None}
MACRO_REFRESH_COOLDOWN = 15


def res_arg():
    r = request.args.get("resolution", "1D")
    return r if r in VALID_RESOLUTIONS else None


def symbols():
    if not _cache["symbols"] or time.time() - _cache["at"] > 600:
        _cache["symbols"] = get_symbols()
        _cache["at"] = time.time()
    return _cache["symbols"]


def feeds_arg():
    """User RSS links: http(s) only, de-duplicated, at most 3."""
    raw = re.split(r"[,\n]", request.args.get("feeds", ""))
    out = []
    for u in (x.strip() for x in raw):
        if u.startswith(("http://", "https://")) and u not in out:
            out.append(u)
    return out[:3]


def normalize(q):
    q = re.sub(r"[^A-Za-z0-9]", "", q or "").upper()
    if not q:
        return ""
    if q.endswith("USDT") or q.endswith("TMN"):
        return q
    return q + "USDT"


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/openapi.json")
def openapi_spec():
    return jsonify(SPEC)


@app.get("/docs")
def api_docs():
    """Interactive API reference rendered by Scalar (loaded from a CDN)."""
    return Response(_SCALAR_HTML, mimetype="text/html")


_SCALAR_HTML = """<!doctype html>
<html>
<head>
  <title>Wallex Bot API</title>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
</head>
<body>
  <script id="api-reference" data-url="/openapi.json"></script>
  <script src="https://cdn.jsdelivr.net/npm/@scalar/api-reference"></script>
</body>
</html>"""


@app.get("/api/v1/symbols")
def api_symbols():
    try:
        return jsonify([s for s, v in symbols().items() if v["quote"] == "USDT"])
    except requests.RequestException:
        return jsonify([])


@app.get("/api/v1/analyze")
def api_analyze():
    sym = normalize(request.args.get("symbol", ""))
    res = res_arg()
    if res is None:
        return jsonify({"error": "تایم‌فریم نامعتبر است."}), 400
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        params = parse_params(request.args)
        candles = get_candles(sym, res, count=400)
        out = analyze(candles, params)
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    out["symbol"] = sym
    out["name"] = known[sym]["fa"]
    out["plan"] = None
    if out["verdict"] != "neutral":
        try:  # entry / exit from price-action levels of the same candles
            out["plan"] = trade_plan(out["price"], price_action(candles),
                                     "down" if out["verdict"] == "bearish" else "up")
        except ValueError:
            pass
    return jsonify(out)


from wallex_bot.upside import HORIZONS

_DRIFTS = ("trend", "none")
_FILTERS = ("strict", "any")


def _screen_response(direction, cache):
    drift = request.args.get("drift", "none")
    if drift not in _DRIFTS:
        return jsonify({"error": "مبنای پیش‌بینی نامعتبر است."}), 400
    filt =request.args.get("filter", "strict")
    if filt not in _FILTERS:
        return jsonify({"error": "نوع غربال نامعتبر است."}), 400
    try:
        days = int(request.args.get("days", 7))
        limit = max(1, min(50, int(request.args.get("limit", 20))))
    except ValueError:
        return jsonify({"error": "پارامتر عددی نامعتبر است."}), 400
    if days not in HORIZONS:
        return jsonify({"error": "مدت زمان باید ۱، ۳، ۷ یا ۱۴ روز باشد."}), 400
    key = (drift, days, filt)
    try:
        if cache["key"] != key or time.time() - cache["at"] > 300:
            res = upside_screen(get_markets(), drift=drift, days=days, strict=(filt == "strict"), direction=direction)
            cache.update(key=key, at=time.time(), data=res)
        rows, skipped, errors = cache["data"]
    except requests.RequestException:
        return jsonify({"error": "دریافت قیمت‌ها از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    return jsonify({"drift": drift, "days": days, "filter": filt, "horizons": list(HORIZONS), "total": len(rows),
                    "screened": len(rows) + skipped, "errors": errors, "rows": rows[:limit]})


@app.get("/api/v1/upside")
def api_upside():
    """Coins likely to rise over the chosen horizon (1, 3, 7 or 14 days): Ichimoku-bullish
    with a measured backtest edge at that horizon, ranked by volatility-based potential.
    Takes ~15s (candles for every USDT market), so results are cached for 5 minutes per setting."""
    return _screen_response("up", _upside_cache)


@app.get("/api/v1/downside")
def api_downside():
    """Mirror of /api/v1/upside: Ichimoku-bearish coins likely to fall over the chosen horizon."""
    return _screen_response("down", _downside_cache)


@app.get("/api/v1/portfolio")
def api_portfolio():
    """Three buy portfolios (aggressive / balanced / low-risk) for a Toman or USDT budget.

    Uses every Ichimoku-bullish coin (same screen as /api/v1/upside with filter=any) so
    there are enough candidates; quality is reflected in each coin's historical win
    rate and downside. Cached for 5 minutes per (days, drift), like the screens."""
    currency = request.args.get("currency", "TMN").upper()
    currency = {"TOMAN": "TMN", "IRT": "TMN", "USD": "USDT"}.get(currency, currency)
    if currency not in ("TMN", "USDT"):
        return jsonify({"error": "واحد پول باید تومان یا دلار (USDT) باشد."}), 400
    drift = request.args.get("drift", "none")
    if drift not in _DRIFTS:
        return jsonify({"error": "مبنای پیش‌بینی نامعتبر است."}), 400
    try:
        days = int(request.args.get("days", 7))
    except ValueError:
        return jsonify({"error": "پارامتر عددی نامعتبر است."}), 400
    if days not in HORIZONS:
        return jsonify({"error": "مدت زمان باید ۱، ۳، ۷ یا ۱۴ روز باشد."}), 400
    amount = request.args.get("amount", "")
    try:
        to_usdt(amount, currency, 1)  # fail fast on a bad amount before the slow screen
    except ValueError as e:
        return jsonify({"error": str(e)}), 422

    key = (days, drift)
    try:
        if _portfolio_cache["key"] != key or time.time() - _portfolio_cache["at"] > 300:
            markets = get_markets()
            rows, skipped, errors = upside_screen(markets, drift=drift, days=days, strict=False)
            mkt = {sym: {"minNotional": m.get("minNotional"), "minQty": m.get("minQty"),
                         "stepSize": m.get("stepSize")}
                   for sym, m in markets.items() if m.get("quoteAsset") == "USDT"}
            _portfolio_cache.update(key=key, at=time.time(),
                                    data=(rows, skipped, errors, mkt, usdt_rate(markets)))
        rows, skipped, errors, mkt, rate = _portfolio_cache["data"]
    except requests.RequestException:
        return jsonify({"error": "دریافت قیمت‌ها از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    try:
        out = build_portfolios(rows, amount, currency, rate, mkt, days=days)
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    out.update(drift=drift, total=len(rows), screened=len(rows) + skipped, errors=errors,
               horizons=list(HORIZONS))
    return jsonify(out)


@app.get("/api/v1/macro")
def api_macro():
    """Dollar (USDT/TMN) and gold (PAXG) estimates for 1, 3, 6 and 12 months ahead, from price
    history plus up to 100 headlines (world market, Iran and allies, domestic Iran).
    Cached for 10 minutes."""
    # ?refresh=1 (the refresh button) re-reads news and prices, unless the last fetch was under
    # MACRO_REFRESH_COOLDOWN seconds ago (keeps repeated clicks from hammering Google News).
    force = (request.args.get("refresh") == "1" and _macro_cache["data"] is not None
             and time.time() - _macro_cache["fetched"] >= MACRO_REFRESH_COOLDOWN)
    if force:
        macro_news._cache.clear()
    if force or _macro_cache["data"] is None or time.time() - _macro_cache["at"] > 600:
        assets, errors = [], []
        pool, news_err = fetch_macro_pool(limit=100)
        errors += news_err
        for key, cfg in macro_assets.ASSETS.items():
            try:
                candles = get_candles(cfg["symbol"], "1D", 450)
            except requests.RequestException:
                return jsonify({"error": "دریافت قیمت‌ها از والکس ناموفق بود. دوباره تلاش کنید."}), 502
            closes = [c["c"] for c in candles]
            news = asset_news(pool, cfg["weights"])
            try:
                res = macro_analyze(closes, news, times=[c["t"] for c in candles])
            except (ValueError, RuntimeError) as e:
                return jsonify({"error": f"{cfg['title']}: {e}"}), 422
            # Entry / target / stop per horizon: the same trade_plan rules as the coin tabs, with the
            # horizon's own 80% band as the far edge. Bearish -> sell plan; otherwise buy plan.
            pa = price_action(candles)
            for hv in res["horizons"]:
                direction = "down" if hv["verdict"] == "bearish" else "up"
                hv["plan"] = trade_plan(res["price"], pa, direction, p90=hv["high"], p10=hv["low"])
            assets.append({"key": key, "symbol": cfg["symbol"], "title": cfg["title"], "unit": cfg["unit"],
                           "weights": cfg["weights"], **res, "news": news})
        # An incomplete result (a news fetch failed) is kept for 1 minute only, not 10.
        _macro_cache.update(fetched=time.time(), at=time.time() - (540 if errors else 0), data={
            "assets": assets, "errors": sorted(set(errors)),
            "categories": {**{k: label for k, (label, _q) in macro_news.MACRO_CATEGORIES.items()},
                           macro_news.FA_CATEGORY[0]: macro_news.FA_CATEGORY[1]},
            "headlines": pool,
        })
    return jsonify(_macro_cache["data"])


@app.get("/api/v1/daily-strategy")
def api_daily_strategy():
    """EMA200+ADX / Donchian / volume / ATR-stop strategy. Daily timeframe only."""
    sym = normalize(request.args.get("symbol", ""))
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        candles = get_candles(sym, "1D", count=1000)
        out = analyze_daily(candles)
        bt = daily_backtest(candles)
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    out["symbol"] = sym
    out["name"] = known[sym]["fa"]
    out["backtest"] = {k: bt[k] for k in ("n", "win_pct", "total_pct", "max_dd_pct", "buy_hold_pct")}
    return jsonify(out)


@app.get("/api/v1/patterns")
def api_patterns():
    sym = normalize(request.args.get("symbol", ""))
    res = res_arg()
    if res is None:
        return jsonify({"error": "تایم‌فریم نامعتبر است."}), 400
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        candles = get_candles(sym, res, count=170)
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502

    tail = 60
    start = max(0, len(candles) - tail)
    found = scan_series(candles, start)
    n = len(candles)
    patterns = [dict(p, x=p["i"] - start, days_ago=n - 1 - p["i"]) for p in found]
    return jsonify({
        "symbol": sym,
        "name": known[sym]["fa"],
        "price": candles[-1]["c"],
        "candles": candles[start:],
        "patterns": patterns,
    })


@app.get("/api/v1/forecast")
def api_forecast():
    sym = normalize(request.args.get("symbol", ""))
    res = res_arg()
    if res is None:
        return jsonify({"error": "تایم‌فریم نامعتبر است."}), 400
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        candles = get_candles(sym, res, count=170)
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    closes = [c["c"] for c in candles]
    bands = forecast(closes)
    last_t = candles[-1]["t"]
    tail = 60
    return jsonify({
        "symbol": sym,
        "name": known[sym]["fa"],
        "price": closes[-1],
        "history": {"t": [c["t"] for c in candles[-tail:]], "close": closes[-tail:]},
        "bands": [dict(b, t=last_t + RES_SECONDS[res] * b["day"]) for b in bands],
        "calibration": calibrate(closes, n_sims=300, step=5),
    })


@app.get("/api/v1/lines")
def api_lines():
    sym = normalize(request.args.get("symbol", ""))
    res = res_arg()
    if res is None:
        return jsonify({"error": "تایم‌فریم نامعتبر است."}), 400
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        candles = get_candles(sym, res, count=170)
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    chart = candles[-120:]
    items = detect(chart, k=3)
    lines = []
    for it in items:
        trend, chan = points_for_chart(it, len(chart))
        lines.append({"kind": it["kind"], "broken": it["broken"], "slope_pct_per_day": it["slope_pct_per_day"],
                      "trend": trend, "channel": chan})
    return jsonify({
        "symbol": sym,
        "name": known[sym]["fa"],
        "price": candles[-1]["c"],
        "candles": [{"t": c["t"], "o": c["o"], "h": c["h"], "l": c["l"], "c": c["c"]} for c in chart],
        "lines": lines,
    })


@app.get("/api/v1/price-action")
def api_price_action():
    """Market structure (HH/HL, BOS, CHoCH), support/resistance levels and liquidity sweeps."""
    sym = normalize(request.args.get("symbol", ""))
    res = res_arg()
    if res is None:
        return jsonify({"error": "تایم‌فریم نامعتبر است."}), 400
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        out = price_action(get_candles(sym, res, count=170))
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    out["symbol"] = sym
    out["name"] = known[sym]["fa"]
    out["plan"] = None if out["bias"] == "neutral" else trade_plan(
        out["price"], out, "down" if out["bias"] == "bearish" else "up")
    out["candles"] = [{"t": c["t"], "o": c["o"], "h": c["h"], "l": c["l"], "c": c["c"]} for c in out["candles"]]
    return jsonify(out)


@app.get("/api/v1/advice")
def api_advice():
    """One combined verdict: Ichimoku, price action, Fibonacci, candle patterns and RSI."""
    sym = normalize(request.args.get("symbol", ""))
    res = res_arg()
    if res is None:
        return jsonify({"error": "تایم‌فریم نامعتبر است."}), 400
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        out = advise(get_candles(sym, res, count=400))
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502
    out["symbol"] = sym
    out["name"] = known[sym]["fa"]
    return jsonify(out)


@app.get("/api/v1/analyze-news")
def api_analyze_news():
    sym = normalize(request.args.get("symbol", ""))
    res = res_arg()
    if res is None:
        return jsonify({"error": "تایم‌فریم نامعتبر است."}), 400
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        params = parse_params(request.args)
        out = analyze(get_candles(sym, res, count=400), params)
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    except (requests.RequestException, RuntimeError):
        return jsonify({"error": "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."}), 502

    info = known[sym]
    try:
        news_count = int(request.args.get("news_count", 15))
    except (TypeError, ValueError):
        news_count = 15
    news_count = max(1, min(50, news_count))
    sources = [s.strip() for s in request.args.get("sources", "").split(",") if s.strip()]
    feeds = feeds_arg()

    items, errors = fetch_news(info["en"] or info["base"], info["base"], limit=news_count,
                               sources=sources, feeds=feeds)
    news_error = " ".join(errors) + (" نتیجه فقط بر پایه‌ی ایچیموکو است." if not items and errors else "") or None
    summary = news_summary(items)
    out["symbol"] = sym
    out["name"] = info["fa"]
    out["news"] = {"items": items, "summary": summary, "error": news_error,
                   "sources": sources, "feeds": feeds, "count": news_count}
    out["ichimoku_verdict"] = out["verdict"]
    out["final"] = combine(out["score"], out["max_score"], summary)
    return jsonify(out)


@app.get("/api/v1/news-sources")
def api_news_sources():
    sym = normalize(request.args.get("symbol", ""))
    if not sym:
        return jsonify({"error": "نماد را وارد کنید."}), 400
    try:
        known = symbols()
        if sym not in known:
            return jsonify({"error": f"نماد «{sym}» در والکس پیدا نشد."}), 404
        info = known[sym]
        sources, _errors = available_sources(info["en"] or info["base"], info["base"], feeds=feeds_arg())
        return jsonify(sources)
    except requests.RequestException:
        return jsonify({"error": "دریافت فهرست منابع خبری ناموفق بود."}), 502


def main():
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
