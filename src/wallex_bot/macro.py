"""Dollar and gold price estimates for 1, 3, 6 and 12 months ahead.

Assets (all from Wallex public candles):
- dollar: USDT/TMN, the free-market dollar price in Toman (USDT is a proxy for USD).
- gold_usd: PAXG/USDT, one troy ounce of gold in dollars (global gold price).
- gold_tmn: PAXG/TMN, the same ounce in Toman (gold and dollar effects combined).

For each horizon h (30, 90, 180, 365 days):
- the expected price continues the past trend at half strength: the mean daily log return over
  the last year (or all available history) times DRIFT_SHRINK, times h days. RSI at the
  extremes and news tone (weight shrinks for longer horizons) nudge it by a fraction of the
  horizon's volatility (TILT_SCALE);
- the range (p10 / p90) is the spread of a moving-block bootstrap of recent daily returns
  (forecast.py), placed around the expected price, so the expected price is always inside it;
- the verdict follows the expected move measured in volatilities (z).

DRIFT_SHRINK, TILT_SCALE, the news weights and the thresholds are judgement calls and have
NOT been backtested. These are statistical estimates, not predictions and not financial advice.
"""
import math
from datetime import datetime, timezone

from wallex_bot.forecast import forecast
from wallex_bot.indicators import rsi
from wallex_bot.news import news_summary

HORIZONS = (30, 90, 180, 365)         # days, from daily candles
DAY_LABEL = {30: "۱ ماه", 90: "۳ ماه", 180: "۶ ماه", 365: "۱۲ ماه"}
INTRADAY_HOURS = (4, 6, 12)           # hours, from hourly candles
INTRADAY_BARS = 720                   # hourly candles fetched (30 days): drift and volatility window
INTRADAY_NEWS_WEIGHT = 0.25           # headlines weigh as much as the 1-month horizon
NEWS_WEIGHT = {30: 0.25, 90: 0.15, 180: 0.10, 365: 0.05}
DRIFT_SHRINK = 0.5
DRIFT_WINDOW = 365
TILT_SCALE = 0.5
THRESHOLD = 0.25

ASSETS = {
    "dollar": {"symbol": "USDTTMN", "title": "دلار (تتر به تومان)", "unit": "تومان",
               "weights": {"market": 0.2, "region": 0.2, "domestic": 0.2, "fa": 0.4}},
    "gold_usd": {"symbol": "PAXGUSDT", "title": "طلا (اونس جهانی به دلار)", "unit": "دلار",
                 "weights": {"market": 0.5, "region": 0.4, "domestic": 0.1, "fa": 0.0}},
    "gold_tmn": {"symbol": "PAXGTMN", "title": "طلا (اونس به تومان)", "unit": "تومان",
                 "weights": {"market": 0.2, "region": 0.2, "domestic": 0.2, "fa": 0.4}},
}


def asset_news(items, weights):
    """Headline sentiment per category, combined with the asset's category weights.
    Categories with no headlines are left out of the weighting."""
    cats = {k: news_summary([i for i in items if i.get("category") == k]) for k in weights}
    usable = {k: w for k, w in weights.items() if cats[k]["label"] != "no_news"}
    total = sum(usable.values())
    base = news_summary(items)
    if not total:
        return {**base, "score": 0.0, "label": "no_news", "categories": cats}
    score = sum(cats[k]["score"] * w for k, w in usable.items()) / total
    label = "positive" if score >= 0.15 else "negative" if score <= -0.15 else "neutral"
    return {**base, "score": score, "label": label, "categories": cats}


def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


def _daily_vol(closes):
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    if len(rets) < 2:
        return 0.0
    m = sum(rets) / len(rets)
    return math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1))


def _date(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat() if ts else None


def _fa(n):
    return str(n).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def horizon_view(closes, h, news=None, n_sims=800, times=None, bar_seconds=86400,
                 drift_bars=DRIFT_WINDOW, unit="day"):
    """Estimate for the price h bars after the last candle (bars = days or hours)."""
    n = len(closes)
    last = closes[-1]
    span = min(h, n - 1)
    hist = closes[-(min(drift_bars, n - 1) + 1):]
    mu = math.log(hist[-1] / hist[0]) / (len(hist) - 1)  # mean daily log return
    vol = _daily_vol(closes[-(max(span, 30) + 1):])
    sigma_h = vol * math.sqrt(h) if vol else 0.0
    r = rsi(closes)
    tilt = -0.15 if r is not None and r > 70 else 0.15 if r is not None and r < 30 else 0.0
    news_part = 0.0
    if news and news.get("label") != "no_news":
        weight = NEWS_WEIGHT[h] if unit == "day" else INTRADAY_NEWS_WEIGHT
        news_part = weight * news["score"]
    log_move = DRIFT_SHRINK * mu * h + (tilt + news_part) * TILT_SCALE * sigma_h
    z = log_move / sigma_h if sigma_h else 0.0
    score = _clip(z)
    verdict = "bullish" if z >= THRESHOLD else "bearish" if z <= -THRESHOLD else "neutral"

    band = forecast(closes, horizon=h, window=min(180, n - 1), n_sims=n_sims)[-1]
    factor = math.exp(log_move)
    expected = last * factor
    spread_lo = band["p10"] / band["p50"]
    spread_hi = band["p90"] / band["p50"]
    end_ts = times[-1] + h * bar_seconds if times else None
    label = DAY_LABEL[h] if unit == "day" else f"{_fa(h)} ساعت"
    return {
        "period": unit,
        "label": label,
        "days": h if unit == "day" else None,
        "hours": h if unit == "hour" else None,
        "covered_days": span,
        "enough_data": span >= h,
        "target_date": _date(end_ts),
        "expected": expected,
        "expected_change_pct": (factor - 1) * 100,
        "low": expected * spread_lo,
        "high": expected * spread_hi,
        "volatility_pct": sigma_h * 100,
        "score": score,
        "verdict": verdict,
    }


def analyze(closes, news=None, horizons=HORIZONS, times=None):
    """Estimates of one asset for every horizon. `closes` are daily closes, oldest first;
    `times` (unix seconds, same length) gives the target dates."""
    if len(closes) < 40:
        raise ValueError("داده‌ی کافی برای بررسی وجود ندارد.")
    return {
        "price": closes[-1],
        "rsi": rsi(closes),
        "horizons": [horizon_view(closes, h, news, times=times) for h in horizons],
    }


def analyze_intraday(closes, news=None, hours=INTRADAY_HOURS, times=None):
    """Estimates for 4, 6 and 12 hours ahead. `closes` are hourly closes, oldest first."""
    if len(closes) < 40:
        raise ValueError("داده‌ی ساعتی کافی برای بررسی وجود ندارد.")
    return {
        "price": closes[-1],
        "rsi": rsi(closes),
        "horizons": [horizon_view(closes, h, news, times=times, bar_seconds=3600,
                                  drift_bars=INTRADAY_BARS, unit="hour") for h in hours],
    }
