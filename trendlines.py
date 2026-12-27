"""Automatic trendlines and channels from pivot highs/lows.

A pivot high at i is the highest high in [i-k, i+k]; pivot lows are symmetric.
Only pivots that are fully confirmed (i + k <= last index) are used, so nothing
depends on future candles.

Support trendline  = line through the last two pivot lows.
Resistance line    = line through the last two pivot highs.
Channel            = a parallel line through the opposite extreme that lies
                     between the two anchor pivots and the last candle.
"""


def pivots(highs, lows, k=3):
    n = len(highs)
    ph, pl = [], []
    for i in range(k, n - k):
        win_h = highs[i - k:i + k + 1]
        win_l = lows[i - k:i + k + 1]
        if highs[i] == max(win_h):
            ph.append(i)
        if lows[i] == min(win_l):
            pl.append(i)
    return ph, pl


def _line(i1, p1, i2, p2):
    slope = (p2 - p1) / (i2 - i1)
    return {"i1": i1, "p1": p1, "i2": i2, "p2": p2, "slope": slope}


def _at(line, i):
    return line["p1"] + line["slope"] * (i - line["i1"])


def _broken(line, price, i):
    v = _at(line, i)
    return price > v, price < v  # (above, below)


def detect(candles, k=3, min_gap=5, lookback=120, max_dev=0.3):
    """Return trendlines/channels for the recent part of the series.

    Only the last `lookback` candles are used, and a line is dropped when it sits
    more than `max_dev` (30%) away from the current price: such far-extrapolated
    lines are not useful on a chart.
    """
    start = max(0, len(candles) - lookback)
    candles = candles[start:]
    highs = [c["h"] for c in candles]
    lows = [c["l"] for c in candles]
    closes = [c["c"] for c in candles]
    n = len(candles)
    last = n - 1
    ph, pl = pivots(highs, lows, k)
    ph = [i for i in ph if i + k <= last]
    pl = [i for i in pl if i + k <= last]
    out = []

    if len(pl) >= 2 and pl[-1] - pl[-2] >= min_gap:
        i1, i2 = pl[-2], pl[-1]
        tl = _line(i1, lows[i1], i2, lows[i2])
        # channel top: parallel to tl, touching the highest high after the first anchor
        off = max(highs[j] - _at(tl, j) for j in range(i1, n))
        broken = "below" if closes[last] < _at(tl, last) else None
        out.append({"kind": "support", "trend": tl, "channel_offset": off,
                    "channel_side": "top", "broken": broken})

    if len(ph) >= 2 and ph[-1] - ph[-2] >= min_gap:
        i1, i2 = ph[-2], ph[-1]
        tl = _line(i1, highs[i1], i2, highs[i2])
        off = min(lows[j] - _at(tl, j) for j in range(i1, n))
        broken = "above" if closes[last] > _at(tl, last) else None
        out.append({"kind": "resistance", "trend": tl, "channel_offset": off,
                    "channel_side": "bottom", "broken": broken})

    price = closes[last]
    keep = []
    for item in out:
        tl = item["trend"]
        item["trend_now"] = _at(tl, last)
        item["channel_now"] = _at(tl, last) + item["channel_offset"]
        if abs(item["trend_now"] - price) / price > max_dev:
            continue
        item["slope_pct_per_day"] = 100 * tl["slope"] / tl["p1"] if tl["p1"] else 0.0
        # shift indices back to the full series
        tl["i1"] += start
        tl["i2"] += start
        item["offset_index"] = start
        keep.append(item)
    return keep


def points_for_chart(item, n):
    """Start and end points (index, price) of the trendline and channel line, clipped to the chart.

    Indices are relative to the chart series (the one passed to the caller).
    """
    tl = item["trend"]
    x0 = tl["i1"] - item["offset_index"]
    x1 = n - 1
    trend = [(x0, _at(tl, tl["i1"])), (x1, _at(tl, tl["i1"] + (x1 - x0)))]
    off = item["channel_offset"]
    chan = [(x0, trend[0][1] + off), (x1, trend[1][1] + off)]
    return trend, chan

