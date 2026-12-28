"""Market screens: upside / downside coins and hypothetical portfolios."""
import requests
from flask import Blueprint, jsonify, request

from wallex_bot import wallex_client as wallex
from wallex_bot.cache import TTLCache
from wallex_bot.portfolio import build_all as build_portfolios, to_usdt, usdt_rate
from wallex_bot.upside import HORIZONS, INTRADAY_HORIZONS, screen as upside_screen
from wallex_bot.web.common import ApiError

bp = Blueprint("screens", __name__, url_prefix="/api/v1")

SCREEN_TTL = 300  # the screen takes ~15s (candles for every market), so it is reused for 5 minutes
_DRIFTS = ("trend", "none")
_FILTERS = ("strict", "any")
_screen_caches = {"up": TTLCache(SCREEN_TTL), "down": TTLCache(SCREEN_TTL)}
_portfolio_cache = TTLCache(SCREEN_TTL)
_PORTFOLIO_DIRECTIONS = ("long", "short", "both")


def drift_arg():
    drift = request.args.get("drift", "none")
    if drift not in _DRIFTS:
        raise ApiError("مبنای پیش‌بینی نامعتبر است.", 400)
    return drift


def horizon_arg():
    """(days, hours): days from HORIZONS, or hours from INTRADAY_HORIZONS when ?hours= is given."""
    raw = request.args.get("hours")
    if raw is not None:
        try:
            hours = int(raw)
        except ValueError:
            raise ApiError("پارامتر عددی نامعتبر است.", 400)
        if hours not in INTRADAY_HORIZONS:
            raise ApiError("مدت زمان ساعتی باید ۱، ۴، ۶ یا ۱۲ ساعت باشد.", 400)
        return None, hours
    try:
        days = int(request.args.get("days", 7))
    except ValueError:
        raise ApiError("پارامتر عددی نامعتبر است.", 400)
    if days not in HORIZONS:
        raise ApiError("مدت زمان باید ۱، ۳، ۷ یا ۱۴ روز باشد.", 400)
    return days, None


def _screen_response(direction):
    drift = drift_arg()
    filt = request.args.get("filter", "strict")
    if filt not in _FILTERS:
        raise ApiError("نوع غربال نامعتبر است.", 400)
    try:
        limit = max(1, min(50, int(request.args.get("limit", 20))))
    except ValueError:
        raise ApiError("پارامتر عددی نامعتبر است.", 400)
    days, hours = horizon_arg()
    key = (drift, days, hours, filt)
    cache = _screen_caches[direction]
    try:
        rows, skipped, errors = cache.get_or_load(key, lambda: upside_screen(
            wallex.get_markets(), drift=drift, days=days, strict=(filt == "strict"),
            direction=direction, hours=hours))
    except requests.RequestException:
        raise ApiError("دریافت قیمت‌ها از والکس ناموفق بود. دوباره تلاش کنید.", 502)
    return jsonify({"drift": drift, "days": days, "hours": hours, "unit": "hour" if hours else "day",
                    "filter": filt, "horizons": list(HORIZONS),
                    "intraday_horizons": list(INTRADAY_HORIZONS), "total": len(rows),
                    "screened": len(rows) + skipped, "errors": errors, "rows": rows[:limit]})


@bp.get("/upside")
def api_upside():
    """Coins likely to rise over the chosen horizon (1, 3, 7 or 14 days, or 1/4/6/12 hours): Ichimoku-bullish
    with a measured backtest edge at that horizon, ranked by volatility-based potential."""
    return _screen_response("up")


@bp.get("/downside")
def api_downside():
    """Mirror of /api/v1/upside: Ichimoku-bearish coins likely to fall over the chosen horizon."""
    return _screen_response("down")


@bp.get("/portfolio")
def api_portfolio():
    """Three hypothetical portfolios for a Toman or USDT budget.

    Direction selects the existing upside, downside, or both screens. The screen
    is cached by horizon, drift, filter and direction; the budget is not."""
    direction = request.args.get("direction", "long").lower()
    if direction not in _PORTFOLIO_DIRECTIONS:
        raise ApiError("جهت معامله باید long، short یا both باشد.", 400)
    currency = request.args.get("currency", "TMN").upper()
    currency = {"TOMAN": "TMN", "IRT": "TMN", "USD": "USDT"}.get(currency, currency)
    if currency not in ("TMN", "USDT"):
        raise ApiError("واحد پول باید تومان یا دلار (USDT) باشد.", 400)
    drift = drift_arg()
    filt = request.args.get("filter", "any")
    if filt not in _FILTERS:
        raise ApiError("نوع غربال نامعتبر است.", 400)
    days, hours = horizon_arg()
    amount = request.args.get("amount", "")
    try:
        to_usdt(amount, currency, 1)  # fail fast on a bad amount before the slow screen
    except ValueError as e:
        raise ApiError(str(e), 422)

    key = (days, hours, drift, filt, direction)
    try:
        data = _portfolio_cache.get(key)
        if data is None:
            markets = wallex.get_markets()
            dirs = ("up", "down") if direction == "both" else (("down",) if direction == "short" else ("up",))
            def run_screen(d):
                kwargs = dict(drift=drift, days=days, strict=(filt == "strict"), hours=hours)
                if direction != "long":
                    kwargs["direction"] = d
                return upside_screen(markets, **kwargs)
            results = [run_screen(d) for d in dirs]
            rows = results[0][0] if direction != "both" else (results[0][0], results[1][0])
            skipped = sum(x[1] for x in results)
            errors = sum(x[2] if isinstance(x[2], int) else len(x[2]) for x in results)
            mkt = {sym: {"minNotional": m.get("minNotional"), "minQty": m.get("minQty"),
                         "stepSize": m.get("stepSize")}
                   for sym, m in markets.items() if m.get("quoteAsset") == "USDT"}
            data = (rows, skipped, errors, mkt, usdt_rate(markets))
            _portfolio_cache.set(key, data)
        rows, skipped, errors, mkt, rate = data
    except requests.RequestException:
        raise ApiError("دریافت قیمت‌ها از والکس ناموفق بود. دوباره تلاش کنید.", 502)
    try:
        if direction == "long":
            out = build_portfolios(rows, amount, currency, rate, mkt, days=days, hours=hours)
        else:
            out = build_portfolios(rows, amount, currency, rate, mkt, days=days, hours=hours,
                                   direction={"short": "down", "both": "both"}[direction])
    except ValueError as e:
        raise ApiError(str(e), 422)
    out.update(direction=direction, drift=drift, filter=filt,
               total=(sum(len(x) for x in rows) if direction == "both" else len(rows)),
               screened=(sum(len(x) for x in rows) + skipped if direction == "both" else len(rows) + skipped), errors=errors,
               horizons=list(HORIZONS), intraday_horizons=list(INTRADAY_HORIZONS))
    return jsonify(out)
