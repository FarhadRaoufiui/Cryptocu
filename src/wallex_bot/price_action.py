"""Price action: market structure, support/resistance levels and liquidity sweeps.

Built on confirmed swing points (same pivot rule as trendlines.py: a swing high is
the highest high in [i-k, i+k]), so nothing depends on future candles.

Structure : last two swing highs / lows -> HH+HL (up), LH+LL (down) or range.
BOS       : a close beyond the last swing in the direction of the trend (continuation).
CHoCH     : a close beyond the last opposite swing (first sign of a reversal).
Levels    : swing prices clustered within a tolerance; more touches = stronger level.
Sweep     : a wick pokes through a prior swing but the candle closes back inside
            (stop hunt / fake breakout).
"""
from wallex_bot.trendlines import pivots

K = 3            # swing half-width
TOL = 0.008      # swing prices within 0.8% belong to the same level


def swings(cs, k=K):
    """Confirmed swing points as [(index, 'H'|'L', price)] in time order."""
    ph, pl = pivots([c["h"] for c in cs], [c["l"] for c in cs], k)
    pts = [(i, "H", cs[i]["h"]) for i in ph] + [(i, "L", cs[i]["l"]) for i in pl]
    return sorted(pts)


def structure(cs, sw):
    """Trend from the last two swing highs and lows, plus a BOS / CHoCH on the last close."""
    hs = [p for p in sw if p[1] == "H"]
    ls = [p for p in sw if p[1] == "L"]
    if len(hs) < 2 or len(ls) < 2:
        return {"trend": "range", "hh": None, "hl": None, "bos": None, "choch": None}
    hh = hs[-1][2] > hs[-2][2]
    hl = ls[-1][2] > ls[-2][2]
    trend = "up" if hh and hl else "down" if not hh and not hl else "range"
    close = cs[-1]["c"]
    bos = choch = None
    if trend == "up":
        if close > hs[-1][2]:
            bos = {"dir": "up", "level": hs[-1][2]}
        if close < ls[-1][2]:
            choch = {"dir": "down", "level": ls[-1][2]}
    elif trend == "down":
        if close < ls[-1][2]:
            bos = {"dir": "down", "level": ls[-1][2]}
        if close > hs[-1][2]:
            choch = {"dir": "up", "level": hs[-1][2]}
    return {"trend": trend, "hh": hh, "hl": hl, "bos": bos, "choch": choch,
            "last_high": hs[-1][2], "last_low": ls[-1][2]}


def levels(sw, price, tol=TOL):
    """Cluster swing prices into horizontal levels, with touch counts."""
    clusters = []
    for i, _kind, p in sorted(sw, key=lambda s: s[2]):
        if clusters and abs(p - clusters[-1]["sum"] / clusters[-1]["n"]) / p <= tol:
            c = clusters[-1]
            c["sum"] += p
            c["n"] += 1
            c["last"] = max(c["last"], i)
        else:
            clusters.append({"sum": p, "n": 1, "last": i})
    out = [{"price": c["sum"] / c["n"], "touches": c["n"], "last_i": c["last"]} for c in clusters]
    for lv in out:
        lv["kind"] = "support" if lv["price"] < price else "resistance"
    return out


def sweeps(cs, sw, lookback=15):
    """Wicks through a prior swing that close back inside, in the last `lookback` candles."""
    out = []
    n = len(cs)
    for i in range(max(0, n - lookback), n):
        c = cs[i]
        # only swings confirmed before this candle can be "taken"
        highs = [p for p in sw if p[1] == "H" and p[0] + K < i]
        lows = [p for p in sw if p[1] == "L" and p[0] + K < i]
        if highs:
            ref = max(highs[-3:], key=lambda p: p[2])
            if c["h"] > ref[2] and c["c"] < ref[2]:
                out.append({"i": i, "kind": "bearish", "level": ref[2], "t": c["t"]})
                continue
        if lows:
            ref = min(lows[-3:], key=lambda p: p[2])
            if c["l"] < ref[2] and c["c"] > ref[2]:
                out.append({"i": i, "kind": "bullish", "level": ref[2], "t": c["t"]})
    return out


def analyze(cs, tail=120):
    """Full price-action read of the series; indices in the result are relative to the last `tail` candles."""
    if len(cs) < 20:
        raise ValueError("داده‌ی کافی برای تحلیل پرایس‌اکشن نیست.")
    cs = cs[-tail:]
    price = cs[-1]["c"]
    sw = swings(cs)
    st = structure(cs, sw)
    lv = levels(sw, price)
    sup = [x for x in lv if x["kind"] == "support"]
    res = [x for x in lv if x["kind"] == "resistance"]
    near_s = max(sup, key=lambda x: x["price"]) if sup else None
    near_r = min(res, key=lambda x: x["price"]) if res else None
    sw_list = sweeps(cs, sw)

    # bias: structure first; a fresh CHoCH or recent sweep nudges it
    score = {"up": 1, "down": -1, "range": 0}[st["trend"]]
    if st["choch"]:
        score = -1 if st["choch"]["dir"] == "down" else 1
    for s in sw_list:
        if len(cs) - 1 - s["i"] <= 3:
            score += 1 if s["kind"] == "bullish" else -1
    bias = "bullish" if score > 0 else "bearish" if score < 0 else "neutral"
    return {"price": price, "structure": st, "bias": bias,
            "swings": [{"i": i, "kind": k, "price": p} for i, k, p in sw],
            "levels": sorted(lv, key=lambda x: -x["touches"])[:8],
            "nearest_support": near_s, "nearest_resistance": near_r,
            "sweeps": sw_list, "candles": cs}
