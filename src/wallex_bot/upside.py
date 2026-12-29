"""Screen many coins for potential upside over a chosen horizon (1, 3, 7 or 14 days,
or 1, 4, 6 or 12 hours for intraday screens).

For every coin it compares the target to today's price using:
  - Ichimoku verdict + its historical hit rate at the same horizon (signal_engine)
  - a volatility-based range (forecast.py): p90 / p50 / p10 at that day,
    computed with an optional daily drift (trend following)

A coin is only ranked when the Ichimoku verdict is bullish and the signal
showed an edge at this horizon on its own history; everything else is skipped.
This is a screen on past behaviour, not a promise of profit.
"""
from concurrent.futures import ThreadPoolExecutor
import math

import requests

from wallex_bot.advice import advise, summary as advice_summary
from wallex_bot.forecast import forecast
from wallex_bot.indicators import RSI_PERIOD, rsi  # noqa: F401 (rsi is re-exported)
from wallex_bot.price_action import analyze as price_action
from wallex_bot.signal_engine import analyze, verdict_probability
from wallex_bot.trade_plan import plan
from wallex_bot.wallex_client import get_candles

RSI_RANGE_UP = (40, 70)      # bullish: momentum present but not overbought
RSI_RANGE_DOWN = (30, 60)    # bearish: mirror


HORIZONS = (1, 3, 7, 14)        # days
INTRADAY_HORIZONS = (1, 4, 6, 12)  # hours, from hourly candles
INTRADAY_CANDLES = 720          # hourly candles fetched (30 days)
MIN_CANDLES = 200               # forecast uses up to 90 bars of volatility history
MAX_HORIZON = max(HORIZONS + INTRADAY_HORIZONS)
# forecast() uses a 90-bar return window; horizon must fit inside it.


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


def screen_one(symbol, base, fa, candles, days=7, drift="none", strict=True, direction="up", hours=None):
    """Add forecast-derived fields to the Ichimoku analysis, or return None.

    direction "up" keeps bullish coins; "down" keeps bearish ones (likely to fall).
    drift "none" is the default: in a 13-week rolling back-test, extrapolating the
    recent daily trend made the expected move worse (MAE 7.4 -> 10.3 for bullish coins).
    When `hours` is given (1, 4, 6 or 12), `candles` are hourly bars and the horizon is
    measured in hours instead of days.
    """
    down = direction == "down"
    bars = hours if hours is not None else days
    closes = [c["c"] for c in candles]
    if any(not isinstance(close, (int, float)) or not math.isfinite(close) or close <= 0
           for close in closes):
        raise ValueError("candle closes must be finite and positive")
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
    prob = verdict_probability(candles, horizon=bars)
    if prob["probability_up_pct"] is None:
        return None
    hist_up = prob["probability_up_pct"] / 100
    hist = 1 - hist_up if down else hist_up   # historical chance of the expected move
    if strict and hist <= 0.5:
        return None  # strict mode: the signal had no edge on this coin's own history

    # forecast() only gives a symmetric, zero-drift spread (p90 and p10 sit about
    # equally far from p50). To express a trend, shift the whole band up by the
    # recent daily drift times the horizon; with drift "none" the band is left as is.
    d = drift_pct(closes, bars, 5) if drift == "trend" else 0.0
    b = forecast(closes, horizon=MAX_HORIZON)[bars - 1]
    shift = 1 + d * bars
    p90, p50, p10 = b["p90"] * shift, b["p50"] * shift, b["p10"] * shift
    p90, p10 = p50 + (p90 - p50) * BAND_SCALE, p50 - (p50 - p10) * BAND_SCALE
    price = closes[-1]
    adv_full = advise(candles, ich=out, pa=pa_full)
    potential = hist * max(0.0, (1 - p10 / price) if down else (p90 / price - 1))
    trade_plan_data = plan(price, pa_full, direction, p90=p90, p10=p10)
    stop_pct = abs(float((trade_plan_data or {}).get("stop_pct") or 0))
    # Size leverage from the same downside estimate used by the trade plan. Keep a
    # minimum risk cushion and cap it at 10x; this is sizing guidance, not a promise.
    leverage = max(1, min(10, int(1 / max(0.10, 2 * stop_pct / 100))))
    return {
        "symbol": symbol, "base": base, "fa": fa, "price": price,
        "days": None if hours is not None else days, "hours": hours,
        "verdict": out["verdict"], "score": out["score"],
        "rsi": r, "pa_bias": pa,
        "hist_up_pct": prob["probability_up_pct"], "hist_pct": 100 * hist, "hist_n": prob["n"],
        "upside_p90_pct": 100 * (p90 / price - 1),
        "expected_pct": 100 * (p50 / price - 1),
        "downside_p10_pct": 100 * (p10 / price - 1),
        # historical chance of the expected move at this horizon times the room still
        # available (p90 above price for "up", p10 below price for "down"); zero if none
        "potential": potential,
        "plan": trade_plan_data,
        "leverage": leverage,
        "leverage_label": f"{leverage}x (بر پایه‌ی فاصله‌ی حدضرر و نوسان برآوردی)",
        "advice": advice_summary(adv_full),
        "explain": explain(out, r, pa, prob, hist, adv_full, potential, down, strict, bars, hours is not None),
    }


def explain(ich, r, pa, prob, hist, adv, potential, down, strict, bars, intraday):
    """Why a coin is in the list: one entry per filter plus the raw reasons behind them.

    Built from the numbers screen_one already computed, so what the user reads is exactly
    what the screen applied. `steps` is the filter pipeline in order; each has `ok`
    (True/False) and `applied` (False when the "any" filter skips that condition).
    """
    unit = "ساعت" if intraday else "روز"
    word = "نزولی" if down else "صعودی"
    lo, hi = RSI_RANGE_DOWN if down else RSI_RANGE_UP
    pa_fa = {"bullish": "صعودی", "bearish": "نزولی", "neutral": "خنثی"}.get(pa, "خنثی")
    against = "bullish" if down else "bearish"
    steps = [{
        "title": "۱. ایچیموکو (روند)", "ok": True, "applied": True,
        "text": f"حکم ایچیموکو {word} است (امتیاز {ich['score']:+d} از {ich['max_score']}) و قیمت آن‌قدر از ابر دور نیست که حکم کنار گذاشته شود. "
                f"این شرط همیشه اعمال می‌شود.",
    }, {
        "title": "۲. RSI (شتاب)", "applied": strict,
        "ok": r is not None and lo <= r <= hi,
        "text": (f"RSI برابر {r:.0f} است؛ بازه‌ی قابل‌قبول {lo} تا {hi} است تا شتاب نه تمام‌شده باشد نه ضعیف."
                 if r is not None else "RSI قابل محاسبه نبود.")
                + ("" if strict else " (در حالت «همه‌ی ارزها» این شرط اعمال نشد.)"),
    }, {
        "title": "۳. پرایس‌اکشن (ساختار قیمت)", "applied": strict, "ok": pa != against,
        "text": f"سوگیری ساختار قیمت {pa_fa} است؛ " +
                ("خلاف جهت حکم ایچیموکو نیست." if pa != against else "خلاف جهت حکم ایچیموکو است.") +
                ("" if strict else " (در حالت «همه‌ی ارزها» این شرط اعمال نشد.)"),
    }]
    chance = f"{100 * hist:.0f}٪"
    steps.append({
        "title": "۴. سابقه‌ی همین حکم روی همین ارز", "applied": strict, "ok": hist > 0.5,
        "text": f"در گذشته‌ی خود این ارز، وقتی ایچیموکو همین حکم را داده، در {bars} {unit} بعد در {chance} از {prob['n']} نمونه "
                f"قیمت در جهت {'نزول' if down else 'صعود'} رفته؛ " +
                ("بیش از ۵۰٪ است، یعنی حکم روی این ارز لبه داشته." if hist > 0.5 else "۵۰٪ یا کمتر است، یعنی لبه‌ای نداشته.") +
                ("" if strict else " (در حالت «همه‌ی ارزها» این شرط اعمال نشد.)"),
    })
    room = "کف محتمل (p10)" if down else "سقف محتمل (p90)"
    return {
        "steps": steps,
        "ichimoku": ich["reasons"],
        "advice": {"direction": adv["direction"], "agree": adv["agree"], "methods": adv["methods"],
                   "score": round(adv["score"], 3), "reasons": adv["reasons"]},
        "rank": f"رتبه بر اساس «پتانسیل» = سابقه ({chance}) × فاصله‌ی {room} تا قیمت امروز = {100 * potential:.0f}. "
                "هرچه بیشتر، بالاتر در فهرست.",
    }


def screen(markets, fetch=None, n_workers=8, days=7, drift="none", strict=True, direction="up", hours=None):
    """Screen USDT markets. `fetch(symbol)` returns candles (default Wallex).

    When `hours` is given, hourly candles ("60") are fetched and the horizon is in hours;
    `days` is then ignored.

    Returns (rows sorted by potential descending, skipped_count, error_count).
    """
    if fetch is None:
        if hours is not None:
            fetch = lambda s: get_candles(s, "60", count=INTRADAY_CANDLES)
        else:
            fetch = lambda s: get_candles(s, "1D", count=250)
    coins = [(sym, m.get("baseAsset", ""), m.get("faBaseAsset", ""))
             for sym, m in markets.items() if m.get("quoteAsset") == "USDT"]

    def work(item):
        sym, base, fa = item
        try:
            return screen_one(sym, base, fa, fetch(sym), days, drift, strict, direction, hours) or "skip"
        except (requests.RequestException, ValueError, RuntimeError, KeyError, IndexError, TypeError):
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
