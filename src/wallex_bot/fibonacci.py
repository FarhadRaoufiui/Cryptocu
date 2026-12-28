"""Fibonacci retracement and extension from the last significant swing leg.

The leg is the most recent pair of consecutive confirmed swings (see price_action.swings,
so no look-ahead) that moved at least MIN_LEG. An up leg (low -> high) is retraced downward
and extended upward; a down leg is the mirror image.

Extensions are projected from the leg's start (lo + r*range for an up leg). The classic
ABC projection starts from the pullback low instead; this simpler form is a rough target.

Retracement levels answer "where might the pullback end" (entry), extension levels answer
"how far can the next wave go" (targets). Levels that coincide with a price-action
support / resistance are reported as confluence: those are the more trustworthy ones.
"""

RETRACE = (0.382, 0.5, 0.618, 0.786)
EXTEND = (1.272, 1.618)
MIN_LEG = 0.05        # a leg smaller than 5% is noise
CONFLUENCE = 0.01     # a fib level within 1% of a price-action level is a confluence


def find_leg(swings):
    """Latest leg as (kind, lo, hi, end_index) or None. `swings` is [(i, 'H'|'L', price)]."""
    for j in range(len(swings) - 1, 0, -1):
        (_, ka, pa), (ib, kb, pb) = swings[j - 1], swings[j]
        if ka == kb or min(pa, pb) <= 0:
            continue
        if abs(pb - pa) / min(pa, pb) >= MIN_LEG:
            return ("up" if kb == "H" else "down"), min(pa, pb), max(pa, pb), ib
    return None


def analyze(swings, price, pa_levels=()):
    """Fib read of the latest leg, or None when there is no usable leg."""
    leg = find_leg(swings)
    if leg is None:
        return None
    kind, lo, hi, end = leg
    rng = hi - lo
    up = kind == "up"
    # depth: share of the leg the price has given back (0 = at the leg end, 1 = at its start)
    depth = (hi - price) / rng if up else (price - lo) / rng
    state = ("extension" if depth < 0 else "shallow" if depth < 0.382 else
             "zone" if depth <= 0.786 else "deep" if depth <= 1 else "invalid")
    ret = [{"ratio": r, "price": hi - r * rng if up else lo + r * rng} for r in RETRACE]
    # a down-leg extension can project to zero or below (leg fell >~62%): not a usable price
    ext = [{"ratio": e, "price": lo + e * rng if up else hi - e * rng} for e in EXTEND]
    ext = [e for e in ext if e["price"] > 0]
    conf = []
    for f in ret + ext:
        for lv in pa_levels:
            if abs(f["price"] - lv["price"]) / f["price"] <= CONFLUENCE:
                conf.append({"ratio": f["ratio"], "price": f["price"], "touches": lv["touches"]})
                break
    return {"leg": kind, "low": lo, "high": hi, "end_i": end, "depth": depth, "state": state,
            "retracement": ret, "extension": ext, "confluence": conf,
            "invalidation": lo if up else hi}
