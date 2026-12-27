"""Candlestick pattern detection (the 12 patterns from docs/patterns.jpg).

Candles are dicts with o/h/l/c. "bull" = close > open, "bear" = close < open.
Reversal patterns require a preceding trend in the opposite direction (>1% over
the 5 candles before the pattern); thresholds are common textbook rules of thumb.
"""

PATTERNS = {
    "hammer":            ("چکش", "Hammer", "bullish"),
    "inverted_hammer":   ("چکش معکوس", "Inverted Hammer", "bullish"),
    "shooting_star":     ("ستاره ثاقب", "Shooting Star", "bearish"),
    "doji":              ("دوجی", "Doji", "neutral"),
    "bullish_engulfing": ("پوشاننده صعودی", "Bullish Engulfing", "bullish"),
    "bearish_engulfing": ("پوشاننده نزولی", "Bearish Engulfing", "bearish"),
    "bullish_harami":    ("هارامی صعودی", "Bullish Harami", "bullish"),
    "bearish_harami":    ("هارامی نزولی", "Bearish Harami", "bearish"),
    "piercing":          ("رسوخگر", "Piercing Line", "bullish"),
    "morning_star":      ("ستاره صبحگاهی", "Morning Star", "bullish"),
    "evening_star":      ("ستاره عصرگاهی", "Evening Star", "bearish"),
    "rising_three":      ("سه واحد ترقی‌یافته", "Rising Three Methods", "bullish"),
    "falling_three":     ("سه واحد ردشده", "Falling Three Methods", "bearish"),
}


def _body(c): return abs(c["c"] - c["o"])
def _rng(c): return c["h"] - c["l"]
def _upper(c): return c["h"] - max(c["o"], c["c"])
def _lower(c): return min(c["o"], c["c"]) - c["l"]
def _bull(c): return c["c"] > c["o"]
def _bear(c): return c["c"] < c["o"]
def _top(c): return max(c["o"], c["c"])
def _bot(c): return min(c["o"], c["c"])


def _trend(cs, first, n=5, thr=0.01):
    """Trend over the n candles before index `first`: 'up' / 'down' / 'flat'."""
    if first - 1 - n < 0:
        return "flat"
    ch = cs[first - 1]["c"] / cs[first - 1 - n]["c"] - 1
    return "down" if ch < -thr else "up" if ch > thr else "flat"


def detect_at(cs, i):
    """Keys of the patterns that END at candle i (uses only candles <= i)."""
    found = []
    c = cs[i]
    r = _rng(c)
    if r > 0:
        t = _trend(cs, i)
        if _lower(c) >= 0.6 * r and _upper(c) <= 0.1 * r and t == "down":
            found.append("hammer")
        if _upper(c) >= 0.6 * r and _lower(c) <= 0.1 * r:
            if t == "down":
                found.append("inverted_hammer")
            elif t == "up":
                found.append("shooting_star")
        if _body(c) <= 0.1 * r and _upper(c) >= 0.25 * r and _lower(c) >= 0.25 * r:
            found.append("doji")

    if i >= 1:
        p = cs[i - 1]
        t = _trend(cs, i - 1)
        pb = _body(p)
        if pb > 0 and _rng(p) > 0:
            if _bear(p) and _bull(c) and c["o"] <= p["c"] and c["c"] >= p["o"] and _body(c) > pb and t == "down":
                found.append("bullish_engulfing")
            if _bull(p) and _bear(c) and c["o"] >= p["c"] and c["c"] <= p["o"] and _body(c) > pb and t == "up":
                found.append("bearish_engulfing")
            inside = _top(c) <= _top(p) and _bot(c) >= _bot(p)
            if pb >= 0.5 * _rng(p) and inside and 0 < _body(c) <= 0.5 * pb:
                if _bear(p) and _bull(c) and t == "down":
                    found.append("bullish_harami")
                if _bull(p) and _bear(c) and t == "up":
                    found.append("bearish_harami")
            if (_bear(p) and pb >= 0.5 * _rng(p) and _bull(c) and c["o"] <= p["c"]
                    and (p["o"] + p["c"]) / 2 < c["c"] < p["o"] and t == "down"):
                found.append("piercing")

    if i >= 2:
        a, b = cs[i - 2], cs[i - 1]
        t = _trend(cs, i - 2)
        ab = _body(a)
        if ab > 0 and ab >= 0.5 * _rng(a) and _body(b) <= 0.5 * ab:
            mid = (a["o"] + a["c"]) / 2
            if _bear(a) and _bot(b) <= a["c"] and _bull(c) and c["c"] > mid and t == "down":
                found.append("morning_star")
            if _bull(a) and _top(b) >= a["c"] and _bear(c) and c["c"] < mid and t == "up":
                found.append("evening_star")

    if i >= 4:
        f, m, l = cs[i - 4], cs[i - 3:i], c
        t = _trend(cs, i - 4)
        fb = _body(f)
        small = fb > 0 and all(_body(x) <= 0.6 * fb for x in m)
        inside = all(x["h"] <= f["h"] and x["l"] >= f["l"] for x in m)
        if small and inside and fb >= 0.5 * _rng(f):
            if _bull(f) and _bull(l) and l["c"] > f["c"] and m[2]["c"] < m[0]["c"] and t != "down":
                found.append("rising_three")
            if _bear(f) and _bear(l) and l["c"] < f["c"] and m[2]["c"] > m[0]["c"] and t != "up":
                found.append("falling_three")
    return found


def scan_recent(cs, lookback=3):
    """Patterns ending in the last `lookback` candles (newest first)."""
    out = []
    n = len(cs)
    for k in range(lookback):
        i = n - 1 - k
        if i < 0:
            break
        for key in detect_at(cs, i):
            fa, en, bias = PATTERNS[key]
            out.append({"key": key, "fa": fa, "en": en, "bias": bias, "days_ago": k, "t": cs[i]["t"]})
    return out


def pattern_score(found):
    """Net bias of recent patterns clipped to [-1, 1]; newer patterns count more."""
    w = {0: 1.0, 1: 0.6, 2: 0.3}
    s = sum((1 if f["bias"] == "bullish" else -1 if f["bias"] == "bearish" else 0) * w.get(f["days_ago"], 0.3)
            for f in found)
    return max(-1.0, min(1.0, s))


def scan_series(cs, start=0):
    """Every pattern ending at candle index i >= start, across the whole series."""
    out = []
    for i in range(max(start, 0), len(cs)):
        for key in detect_at(cs, i):
            fa, en, bias = PATTERNS[key]
            out.append({"key": key, "fa": fa, "en": en, "bias": bias, "i": i, "t": cs[i]["t"]})
    return out
