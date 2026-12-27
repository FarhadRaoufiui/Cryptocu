"""Ichimoku Cloud. Lists are aligned to the candle index; None = not enough data."""


def _mid(highs, lows, i, n):
    if i + 1 < n:
        return None
    return (max(highs[i - n + 1:i + 1]) + min(lows[i - n + 1:i + 1])) / 2


def ichimoku(highs, lows, closes, tenkan=9, kijun=26, senkou_b=52, shift=26):
    n = len(closes)
    ten = [_mid(highs, lows, i, tenkan) for i in range(n)]
    kij = [_mid(highs, lows, i, kijun) for i in range(n)]
    spb_raw = [_mid(highs, lows, i, senkou_b) for i in range(n)]
    spa_raw = [(a + b) / 2 if a is not None and b is not None else None
               for a, b in zip(ten, kij)]
    # Cloud as drawn on the chart: values computed `shift` candles ago.
    span_a = [None] * shift + spa_raw[:n - shift] if n > shift else [None] * n
    span_b = [None] * shift + spb_raw[:n - shift] if n > shift else [None] * n
    # Chikou at index i is the close `shift` candles ahead (plotted back).
    chikou = closes[shift:] + [None] * min(shift, n)
    return {"tenkan": ten, "kijun": kij, "span_a": span_a, "span_b": span_b,
            "chikou": chikou[:n], "raw_a": spa_raw, "raw_b": spb_raw}


def position_vs_cloud(price, span_a, span_b):
    if span_a is None or span_b is None:
        return "unknown"
    if price > max(span_a, span_b):
        return "above"
    if price < min(span_a, span_b):
        return "below"
    return "inside"
