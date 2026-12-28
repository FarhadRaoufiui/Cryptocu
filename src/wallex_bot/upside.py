"""Screen many coins for potential upside over a chosen horizon (1, 3, 7 or 14 days).

For every coin it compares the target to today's price using:
  - Ichimoku verdict + its historical hit rate at the same horizon (signal_engine)
  - a volatility-based range (forecast.py): p90 / p50 / p10 at that day,
    computed with an optional daily drift (trend following)

A coin is only ranked when the Ichimoku verdict is bullish and the signal
showed an edge at this horizon on its own history; everything else is skipped.
This is a screen on past behaviour, not a promise of profit.
"""
from concurrent.futures import ThreadPoolExecutor

from wallex_bot.forecast import forecast
from wallex_bot.price_action import analyze as price_action
from wallex_bot.signal_engine import analyze, verdict_probability
from wallex_bot.trade_plan import plan
from wallex_bot.wallex_client import get_candles

RSI_PERIOD = 14
RSI_RANGE_UP = (40, 70)      # bullish: momentum present but not overbought
RSI_RANGE_DOWN = (30, 60)    # bearish: mirror


def rsi(closes, period=RSI_PERIOD):
    """Wilder's RSI of the last close, or None with too little data."""
    if len(closes) <= period:
        return None
    gains = losses = 0.0
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    gains /= period
    losses /= period
    for i in range(period + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains = (gains * (period - 1) + max(d, 0)) / period
        losses = (losses * (period - 1) + max(-d, 0)) / period
    return 100.0 if losses == 0 else 100 - 100 / (1 + gains / losses)

HORIZONS = (1, 3, 7, 14)        # days
MIN_CANDLES = 200               # forecast needs ~90 days of volatility history
MAX_HORIZON = max(HORIZONS)
# forecast() uses a 90-day return window; horizon must fit inside it.


def drift_pct(closes, days, period):
    """Average daily return over the last max(days, 2*period) candles."""
    start = max(0, len(closes) - 1 - max(days, 2 * period))
    seg = closes[start:]
    return sum(seg[i] / seg[i - 1] - 1 for i in range(1, len(seg))) / max(1, len(seg) - 1)


BAND_SCALE = 1.1   # back-test: raw p10..p90 covered ~77% of outcomes (target 80%)


def is_tradable(closes):
    """False for pegged coins (stablecoins) and coins whose price barely moves.

    Their "signals" are meaningless: a stablecoin cannot rise 7%, and a frozen
    price shows up as a 0% outcome that no screen should rank highly.
    """
    recent = closes[-60:]
    if len(recent) < 31:
        return False
    moved = sum(1 for i in range(len(recent) - 30, len(recent)) if recent[i] != recent[i - 1])
    pegged = max(recent) / min(recent) < 1.02
    return moved >= 20 and not pegged


def screen_one(symbol, base, fa, candles, days=7, drift="none", strict=True, direction="up"):
    """Add forecast-derived fields to the Ichimoku analysis, or return None.

    direction "up" keeps bullish coins; "down" keeps bearish ones (likely to fall).
    drift "none" is the default: in a 13-week rolling back-test, extrapolating the
    recent daily trend made the expected move worse (MAE 7.4 -> 10.3 for bullish coins).
    """
    down = direction == "down"
    closes = [c["c"] for c in candles]
    if len(candles) < MIN_CANDLES or not is_tradable(closes):
        return None
    # Pipeline, broad to narrow: 1) Ichimoku trend, 2) RSI momentum, 3) price action.
    out = analyze(candles)
    if out["verdict"] != ("bearish" if down else "bullish") or out["abstain"]:
        return None
    r = rsi(closes)
    pa_full = price_action(candles)
    pa = pa_full["bias"]
    if strict:
        lo, hi = RSI_RANGE_DOWN if down else RSI_RANGE_UP
        if r is None or not lo <= r <= hi:
            return None  # momentum already exhausted (or too weak) for this direction
        if pa == ("bullish" if down else "bearish"):
            return None  # price structure contradicts the trend
    prob = verdict_probability(candles, horizon=days)
    if prob["probability_up_pct"] is None:
        return None
    hist_up = prob["probability_up_pct"] / 100
    hist = 1 - hist_up if down else hist_up   # historical chance of the expected move
    if strict and hist <= 0.5:
        return None  # strict mode: the signal had no edge on this coin's own history

    # forecast() only gives a symmetric, zero-drift spread (p90 and p10 sit about
    # equally far from p50). To express a trend, shift the whole band up by the
    # recent daily drift times the horizon; with drift "none" the band is left as is.
    d = drift_pct(closes, days, 5) if drift == "trend" else 0.0
    b = forecast(closes, horizon=MAX_HORIZON)[days - 1]
    shift = 1 + d * days
    p90, p50, p10 = b["p90"] * shift, b["p50"] * shift, b["p10"] * shift
    p90, p10 = p50 + (p90 - p50) * BAND_SCALE, p50 - (p50 - p10) * BAND_SCALE
    price = closes[-1]
    return {
        "symbol": symbol, "base": base, "fa": fa, "price": price, "days": days,
        "verdict": out["verdict"], "score": out["score"],
        "rsi": r, "pa_bias": pa,
        "hist_up_pct": prob["probability_up_pct"], "hist_pct": 100 * hist, "hist_n": prob["n"],
        "upside_p90_pct": 100 * (p90 / price - 1),
        "expected_pct": 100 * (p50 / price - 1),
        "downside_p10_pct": 100 * (p10 / price - 1),
        # historical chance of the expected move at this horizon times the room still
        # available (p90 above price for "up", p10 below price for "down"); zero if none
        "potential": hist * max(0.0, (1 - p10 / price) if down else (p90 / price - 1)),
        "plan": plan(price, pa_full, direction, p90=p90, p10=p10),
    }


def screen(markets, fetch=None, n_workers=8, days=7, drift="none", strict=True, direction="up"):
    """Screen USDT markets. `fetch(symbol)` returns candles (default Wallex).

    Returns (rows sorted by potential descending, skipped_count, error_count).
    """
    fetch = fetch or (lambda s: get_candles(s, "1D", count=250))
    coins = [(sym, m.get("baseAsset", ""), m.get("faBaseAsset", ""))
             for sym, m in markets.items() if m.get("quoteAsset") == "USDT"]

    def work(item):
        sym, base, fa = item
        try:
            return screen_one(sym, base, fa, fetch(sym), days, drift, strict, direction) or "skip"
        except (ValueError, RuntimeError, KeyError, IndexError, TypeError):
            return "error"

    rows, skipped, errors = [], 0, 0
    with ThreadPoolExecutor(max_workers=n_workers) as pool:
        for res in pool.map(work, coins):
            if res == "error":
                errors += 1
            elif res == "skip":
                skipped += 1
            else:
                rows.append(res)
    rows.sort(key=lambda r: r["potential"], reverse=True)
    return rows, skipped, errors
