"""Dollar and gold outlook (USDT/TMN and PAXG) for 1, 3, 6 and 12 months."""
import requests
from flask import Blueprint, jsonify, request

from wallex_bot import macro as macro_assets
from wallex_bot import news as macro_news
from wallex_bot import wallex_client as wallex
from wallex_bot import cache as clock
from wallex_bot.cache import TTLCache
from wallex_bot.macro import analyze as macro_analyze, analyze_intraday as macro_intraday, asset_news
from wallex_bot.news import fetch_macro_pool
from wallex_bot.trade_plan import horizon_plan
from wallex_bot.web.common import MSG_WALLEX_DOWN, ApiError

bp = Blueprint("macro", __name__, url_prefix="/api/v1")

MACRO_TTL = 600
INCOMPLETE_TTL = 60          # a result with failed news fetches is kept only briefly
MACRO_REFRESH_COOLDOWN = 15  # seconds between forced refreshes (keeps repeated clicks off Google News)
_macro_cache = TTLCache(MACRO_TTL)  # value: {"fetched": seconds, "data": payload}


def _plan(price, hv):
    direction = "down" if hv["verdict"] == "bearish" else "up"
    return horizon_plan(price, hv["expected"], hv["low"], hv["high"], direction)


def _build():
    assets, errors = [], []
    pool, news_err = fetch_macro_pool(limit=100)
    errors += news_err
    for key, cfg in macro_assets.ASSETS.items():
        try:
            candles = wallex.get_candles(cfg["symbol"], "1D", 450)
        except requests.RequestException:
            raise ApiError(MSG_WALLEX_DOWN, 502)
        closes = [c["c"] for c in candles]
        try:
            hourly = wallex.get_candles(cfg["symbol"], "60", macro_assets.INTRADAY_BARS)
        except requests.RequestException:
            raise ApiError(MSG_WALLEX_DOWN, 502)
        news = asset_news(pool, cfg["weights"])
        try:
            res = macro_analyze(closes, news, times=[c["t"] for c in candles])
        except (ValueError, RuntimeError) as e:
            raise ApiError(f"{cfg['title']}: {e}", 422)
        # Hourly horizons (4, 6, 12 hours) are optional: without enough hourly data they are left out.
        try:
            intra = macro_intraday(hourly and [c["c"] for c in hourly], news,
                                   times=[c["t"] for c in hourly])
        except (ValueError, RuntimeError):
            intra = {"price": None, "horizons": []}
            errors.append(f"داده‌ی ساعتی {cfg['title']} کافی نبود؛ بازه‌های ساعتی نمایش داده نمی‌شوند.")
        # Entry / target / stop per horizon from that horizon's own estimate (expected price as
        # target, 80% band as stop and second target). Bearish -> sell plan; otherwise buy plan.
        for hv in intra["horizons"]:
            hv["plan"] = _plan(intra["price"], hv)
        for hv in res["horizons"]:
            hv["plan"] = _plan(res["price"], hv)
        res["horizons"] = intra["horizons"] + res["horizons"]
        assets.append({"key": key, "symbol": cfg["symbol"], "title": cfg["title"], "unit": cfg["unit"],
                       "weights": cfg["weights"], **res, "news": news})
    return {
        "assets": assets, "errors": sorted(set(errors)),
        "categories": {**{k: label for k, (label, _q) in macro_news.MACRO_CATEGORIES.items()},
                       macro_news.FA_CATEGORY[0]: macro_news.FA_CATEGORY[1]},
        "headlines": pool,
    }


@bp.get("/macro")
def api_macro():
    """Dollar (USDT/TMN) and gold (PAXG) estimates for 1, 3, 6 and 12 months ahead, from price
    history plus up to 100 headlines (world market, Iran and allies, domestic Iran).
    Cached for 10 minutes."""
    # ?refresh=1 (the refresh button) re-reads news and prices, unless the last fetch was under
    # MACRO_REFRESH_COOLDOWN seconds ago.
    cached = _macro_cache.get("macro")
    if cached is not None and request.args.get("refresh") == "1" \
            and clock.now() - cached["fetched"] >= MACRO_REFRESH_COOLDOWN:
        macro_news._cache.clear()
        cached = None
    if cached is None:
        data = _build()
        ttl = INCOMPLETE_TTL if data["errors"] else MACRO_TTL
        cached = {"fetched": clock.now(), "data": data}
        _macro_cache.set("macro", cached, ttl=ttl)
    return jsonify(cached["data"])


def reset_cache():
    _macro_cache.clear()
