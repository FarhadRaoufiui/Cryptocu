"""Turn Ichimoku values (daily) into a bullish / bearish / neutral outlook."""
from ichimoku import ichimoku, position_vs_cloud

SHIFT = 26
MIN_CANDLES = 52 + SHIFT  # need a full cloud at the latest candle
HORIZON = 7
CLOUD_DIST_MAX = 0.30  # beyond this distance the directional verdict showed no edge
CALIB_PRIOR = 5.0      # pseudo-counts pulling a thin sample toward 50%


def cloud_distance(price, span_a, span_b):
    """Fractional distance outside the cloud; 0 when price is inside it."""
    if span_a is None or span_b is None:
        return None
    top, bottom = max(span_a, span_b), min(span_a, span_b)
    if price > top:
        return (price - top) / top
    if price < bottom:
        return (bottom - price) / bottom
    return 0.0


def verdict_probability(candles, ich=None, horizon=HORIZON):
    """Walk-forward probability that price is higher in `horizon` days.

    Counts, over the available history and without look-ahead, how often the
    same verdict as today was followed by a higher close, smoothed toward 50%.
    """
    cl = [c["c"] for c in candles]
    if len(cl) < MIN_CANDLES + horizon + 1:
        return {"probability_up_pct": None, "n": 0, "up_count": 0}
    if ich is None:
        ich = ichimoku([c["h"] for c in candles], [c["l"] for c in candles], cl)
    today = verdict_of(score_at(ich, cl, len(cl) - 1)[0])
    n = up = 0
    for i in range(MIN_CANDLES - 1, len(cl) - horizon):
        if verdict_of(score_at(ich, cl, i)[0]) != today:
            continue
        n += 1
        up += cl[i + horizon] > cl[i]
    p = (up + CALIB_PRIOR * 0.5) / (n + CALIB_PRIOR)
    return {"probability_up_pct": 100 * p, "n": n, "up_count": up}


def score_at(ich, cl, i):
    """Score candle i using only data up to i (no look-ahead). Returns (score, checks)."""
    price = cl[i]
    ten, kij = ich["tenkan"][i], ich["kijun"][i]
    sa, sb = ich["span_a"][i], ich["span_b"][i]
    fa, fb = ich["raw_a"][i], ich["raw_b"][i]  # cloud ahead (26 candles into future)
    pos = position_vs_cloud(price, sa, sb)

    checks = []  # (points, text)
    checks.append({"above": (2, "قیمت بالای ابر است"), "below": (-2, "قیمت زیر ابر است"),
                   "inside": (0, "قیمت داخل ابر است (بدون روند مشخص)")}[pos])
    checks.append((1, "تنکان بالای کیجون است") if ten > kij else (-1, "تنکان زیر کیجون است"))
    checks.append((1, "قیمت بالای کیجون است") if price > kij else (-1, "قیمت زیر کیجون است"))
    checks.append((1, "ابر آینده صعودی است (سنکو A بالای B)") if fa > fb
                  else (-1, "ابر آینده نزولی است (سنکو A زیر B)"))
    past = cl[i - SHIFT]
    checks.append((1, "چیکو اسپن بالای قیمت ۲۶ روز قبل است") if price > past
                  else (-1, "چیکو اسپن زیر قیمت ۲۶ روز قبل است"))
    return sum(p for p, _ in checks), checks


def verdict_of(score):
    return "bullish" if score >= 3 else "bearish" if score <= -3 else "neutral"


def analyze(candles):
    if len(candles) < MIN_CANDLES:
        raise ValueError(f"فقط {len(candles)} کندل روزانه موجود است؛ حداقل {MIN_CANDLES} لازم است.")
    h = [c["h"] for c in candles]
    l = [c["l"] for c in candles]
    cl = [c["c"] for c in candles]
    ich = ichimoku(h, l, cl)
    i = len(cl) - 1
    price = cl[i]
    ten, kij = ich["tenkan"][i], ich["kijun"][i]
    sa, sb = ich["span_a"][i], ich["span_b"][i]
    score, checks = score_at(ich, cl, i)
    verdict = verdict_of(score)
    out = _build(candles, ich, cl, price, ten, kij, sa, sb, score, checks, verdict)
    dist = cloud_distance(price, sa, sb)
    out["cloud_distance_pct"] = None if dist is None else 100 * dist
    out["abstain"] = bool(dist is not None and dist > CLOUD_DIST_MAX)
    out["probability_up"] = verdict_probability(candles, ich)
    return out


def _build(candles, ich, cl, price, ten, kij, sa, sb, score, checks, verdict):
    tail = 90
    def cut(a):
        return a[-tail:]
    return {
        "verdict": verdict,
        "score": score,
        "max_score": 6,
        "price": price,
        "levels": {"tenkan": ten, "kijun": kij, "cloud_top": max(sa, sb), "cloud_bottom": min(sa, sb)},
        "reasons": [{"points": p, "text": t} for p, t in checks],
        "chart": {
            "t": cut([c["t"] for c in candles]),
            "close": cut(cl),
            "tenkan": cut(ich["tenkan"]),
            "kijun": cut(ich["kijun"]),
            "span_a": cut(ich["span_a"]),
            "span_b": cut(ich["span_b"]),
        },
    }
