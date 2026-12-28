"""Probabilistic price forecast from past closes at a consistent interval.

Method: moving-block bootstrap (block=5 candles) of recent log returns,
demeaned (zero drift), so the forecast is a spread around today's price, not a
trend call. Block resampling keeps short-term autocorrelation, which gives
tighter bands at the same ~80% coverage than iid resampling.

Output: percentile bands (p10, p50, p90) for each forecast candle. The
historical ``day`` output key is a one-based candle offset; its default
seven-step horizon represents seven days only when closes are daily.

This is a statistical range, not a prediction of direction. calibrate() checks
whether the bands actually contain the outcome as often as they claim.
"""
import math
import random

HORIZON = 7
BLOCK = 5


def _returns(closes, window):
    cs = closes[-(window + 1):]
    return [math.log(cs[k] / cs[k - 1]) for k in range(1, len(cs))]


def _pct(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def forecast(closes, horizon=HORIZON, window=90, n_sims=2000, seed=0, block=BLOCK):
    rets = _returns(closes, window)
    mu = sum(rets) / len(rets)
    rets = [r - mu for r in rets]  # zero drift
    rng = random.Random(seed)
    paths = [[] for _ in range(horizon)]
    last = closes[-1]
    block = max(1, min(block, len(rets)))
    for _ in range(n_sims):
        p = last
        d = 0
        while d < horizon:
            start = rng.randrange(len(rets) - block + 1)
            for k in range(min(block, horizon - d)):
                p *= math.exp(rets[start + k])
                paths[d].append(p)
                d += 1
    bands = []
    for d in range(horizon):
        s = sorted(paths[d])
        bands.append({"day": d + 1, "p10": _pct(s, 0.10), "p50": _pct(s, 0.50), "p90": _pct(s, 0.90)})
    return bands


def calibrate(closes, window=90, horizon=HORIZON, n_sims=400, step=3, seed=1):
    """Walk-forward check: how often did the realised price fall inside the p10-p90 band?

    Expected ~80% if the bands are honest. Also the share of cases where the
    median was on the right side of today's price (directional accuracy, ~50% = coin flip).
    """
    inside = total = right_side = 0
    for i in range(window + 1, len(closes) - horizon, step):
        b = forecast(closes[: i + 1], horizon, window, n_sims, seed)[-1]
        actual = closes[i + horizon]
        total += 1
        inside += b["p10"] <= actual <= b["p90"]
        right_side += (b["p50"] > closes[i]) == (actual > closes[i])
    return {"n": total, "coverage_pct": 100 * inside / total,
            "direction_pct": 100 * right_side / total}
