"""Per-coin endpoints: one symbol, one timeframe, one analysis each."""
import requests
from flask import Blueprint, jsonify, request

from wallex_bot import wallex_client as wallex
from wallex_bot.advice import advise
from wallex_bot.candle_patterns import scan_series
from wallex_bot.daily_strategy import analyze_daily, backtest as daily_backtest
from wallex_bot.forecast import calibrate, forecast
from wallex_bot.price_action import analyze as price_action
from wallex_bot.signal_engine import analyze, parse_params
from wallex_bot.trade_plan import plan as trade_plan
from wallex_bot.trendlines import detect, points_for_chart
from wallex_bot.web.common import (MSG_WALLEX_DOWN, UPSTREAM_ERRORS, ApiError, known_symbols, symbol_and_resolution,
                                   symbol_arg, symbols)

bp = Blueprint("coin", __name__, url_prefix="/api/v1")


def _candle_view(c):
    return {"t": c["t"], "o": c["o"], "h": c["h"], "l": c["l"], "c": c["c"]}


@bp.get("/symbols")
def api_symbols():
    try:
        return jsonify([s for s, v in symbols().items() if v["quote"] == "USDT"])
    except requests.RequestException:
        return jsonify([])


@bp.get("/symbols-meta")
def api_symbols_meta():
    try:
        return jsonify([
            {"symbol": s, "base": v["base"], "fa": v["fa"]}
            for s, v in symbols().items() if v["quote"] == "USDT"
        ])
    except requests.RequestException:
        return jsonify([])


@bp.get("/landing-summary")
def api_landing_summary():
    """Small, cached-friendly homepage report: volume leaders and macro headlines."""
    try:
        markets = wallex.get_markets()
        rows = []
        for symbol, market in markets.items():
            if market.get("quoteAsset") != "USDT":
                continue
            volume = next((market.get(k) for k in ("quoteVolume", "volume24h", "volume")
                           if market.get(k) is not None), 0)
            try:
                volume = float(volume)
            except (TypeError, ValueError):
                volume = 0
            rows.append({"symbol": symbol, "base": market.get("baseAsset", symbol),
                         "fa": market.get("faBaseAsset", ""), "volume": volume})
        rows.sort(key=lambda x: x["volume"], reverse=True)
        from wallex_bot.news import fetch_macro_pool
        headlines, errors = fetch_macro_pool(limit=4)
        return jsonify({"buy_volume": rows[:5], "sell_volume": rows[:5],
                        "headlines": headlines[:4], "errors": errors})
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)


@bp.get("/analyze")
def api_analyze():
    sym, res = symbol_and_resolution()
    try:
        known = known_symbols(sym)
        params = parse_params(request.args)
        candles = wallex.get_candles(sym, res, count=400)
        out = analyze(candles, params)
    except ValueError as e:
        raise ApiError(str(e), 422)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)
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


@bp.get("/patterns")
def api_patterns():
    sym, res = symbol_and_resolution()
    try:
        known = known_symbols(sym)
        candles = wallex.get_candles(sym, res, count=170)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)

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


@bp.get("/forecast")
def api_forecast():
    sym, res = symbol_and_resolution()
    try:
        known = known_symbols(sym)
        candles = wallex.get_candles(sym, res, count=170)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)
    closes = [c["c"] for c in candles]
    bands = forecast(closes)
    last_t = candles[-1]["t"]
    tail = 60
    return jsonify({
        "symbol": sym,
        "name": known[sym]["fa"],
        "price": closes[-1],
        "history": {"t": [c["t"] for c in candles[-tail:]], "close": closes[-tail:]},
        "bands": [dict(b, t=last_t + wallex.RES_SECONDS[res] * b["day"]) for b in bands],
        "calibration": calibrate(closes, n_sims=300, step=5),
    })


@bp.get("/lines")
def api_lines():
    sym, res = symbol_and_resolution()
    try:
        known = known_symbols(sym)
        candles = wallex.get_candles(sym, res, count=170)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)
    chart = candles[-120:]
    lines = []
    for it in detect(chart, k=3):
        trend, chan = points_for_chart(it, len(chart))
        lines.append({"kind": it["kind"], "broken": it["broken"], "slope_pct_per_day": it["slope_pct_per_day"],
                      "trend": trend, "channel": chan})
    return jsonify({
        "symbol": sym,
        "name": known[sym]["fa"],
        "price": candles[-1]["c"],
        "candles": [_candle_view(c) for c in chart],
        "lines": lines,
    })


@bp.get("/price-action")
def api_price_action():
    """Market structure (HH/HL, BOS, CHoCH), support/resistance levels and liquidity sweeps."""
    sym, res = symbol_and_resolution()
    try:
        known = known_symbols(sym)
        out = price_action(wallex.get_candles(sym, res, count=170))
    except ValueError as e:
        raise ApiError(str(e), 422)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)
    out["symbol"] = sym
    out["name"] = known[sym]["fa"]
    out["plan"] = None if out["bias"] == "neutral" else trade_plan(
        out["price"], out, "down" if out["bias"] == "bearish" else "up")
    out["candles"] = [_candle_view(c) for c in out["candles"]]
    return jsonify(out)


@bp.get("/advice")
def api_advice():
    """One combined verdict: Ichimoku, price action, Fibonacci, candle patterns and RSI."""
    sym, res = symbol_and_resolution()
    try:
        known = known_symbols(sym)
        out = advise(wallex.get_candles(sym, res, count=400))
    except ValueError as e:
        raise ApiError(str(e), 422)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)
    out["symbol"] = sym
    out["name"] = known[sym]["fa"]
    return jsonify(out)


@bp.get("/daily-strategy")
def api_daily_strategy():
    """EMA200+ADX / Donchian / volume / ATR-stop strategy. Daily timeframe only."""
    sym = symbol_arg()
    try:
        known = known_symbols(sym)
        candles = wallex.get_candles(sym, "1D", count=1000)
        out = analyze_daily(candles)
        bt = daily_backtest(candles)
    except ValueError as e:
        raise ApiError(str(e), 422)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)
    out["symbol"] = sym
    out["name"] = known[sym]["fa"]
    out["backtest"] = {k: bt[k] for k in ("n", "win_pct", "total_pct", "max_dd_pct", "buy_hold_pct")}
    return jsonify(out)
