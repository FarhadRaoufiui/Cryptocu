"""Entry / exit plan for a coin: where to enter, where to take profit, where to stop.

Built from price-action levels (nearest support / resistance, see price_action.py)
and, when given, the forecast band (p90 / p10). Uses only past candles, so there is
no look-ahead. It is a statistical aid, not financial advice.

direction "up"   (buy):  entry near support, target at resistance / p90, stop under support.
direction "down" (sell): mirror image: sell near resistance, target at support / p10,
                         stop above resistance.
"""

NEAR = 0.03          # price within 3% of the level: enter at market, otherwise at the level
EDGE = 0.002         # limit entry sits 0.2% inside the level so the order actually fills
STOP_BUFFER = 0.01   # stop 1% beyond the level
FALLBACK_STOP = 0.05  # no level and no band: 5% stop
MIN_ROOM = 0.01      # a target closer than 1% to the entry is not worth a trade


def _level(pa, key):
    lv = (pa or {}).get(key)
    return lv["price"] if lv else None


def horizon_plan(price, expected, low, high, direction="up"):
    """Plan for a forecast horizon (macro tab). Unlike `plan`, the target and stop come from
    that horizon's own estimate, so they differ between 1, 3, 6 and 12 months:
    up:   target = expected price (median), second target = p90, stop = p10.
    down: target = expected price, second target = p10, stop = p90.
    Entry is at market (the current price). Target is None when the expected move is
    smaller than MIN_ROOM or on the wrong side."""
    down = direction == "down"
    entry, kind = price, "market"
    stop = high if down else low
    if down:
        target = expected if expected < entry * (1 - MIN_ROOM) else None
        target2 = low if target is not None and low < target else None
        valid_stop = stop > entry
    else:
        target = expected if expected > entry * (1 + MIN_ROOM) else None
        target2 = high if target is not None and high > target else None
        valid_stop = stop < entry
    if not valid_stop:
        stop = entry * (1 + FALLBACK_STOP) if down else entry * (1 - FALLBACK_STOP)

    def pct(x):
        return None if x is None else 100 * (x / entry - 1)

    risk = abs(entry - stop)
    rr = abs(target - entry) / risk if target is not None and risk > 0 else None
    return {
        "direction": direction, "entry": entry, "entry_kind": kind,
        "stop": stop, "stop_pct": pct(stop),
        "target": target, "target_pct": pct(target),
        "target2": target2, "target2_pct": pct(target2),
        "rr": rr,
    }


def plan(price, pa, direction="up", p90=None, p10=None):
    """Entry / target / stop prices. Never raises; target is None when there is no room."""
    down = direction == "down"
    sup = _level(pa, "nearest_support")
    res = _level(pa, "nearest_resistance")
    base, far = (res, sup) if down else (sup, res)   # base: where we enter; far: first obstacle

    # entry: at market if already close to the base level, else a limit order at it
    if base is not None and abs(price - base) / price > NEAR:
        entry = base * (1 - EDGE) if down else base * (1 + EDGE)
        kind = "limit"
    else:
        entry, kind = price, "market"

    # stop: beyond the base level; else the band edge; else a fixed distance
    if base is not None:
        stop = base * (1 + STOP_BUFFER) if down else base * (1 - STOP_BUFFER)
    elif (p90 if down else p10) is not None:
        stop = p90 if down else p10
    else:
        stop = entry * (1 + FALLBACK_STOP) if down else entry * (1 - FALLBACK_STOP)
    # a stop on the wrong side of the entry (stale band) falls back to a fixed distance
    if (stop <= entry) if down else (stop >= entry):
        stop = entry * (1 + FALLBACK_STOP) if down else entry * (1 - FALLBACK_STOP)

    # target: first obstacle ahead, limited by the band edge; second target is the band edge
    band = p10 if down else p90
    room = (lambda t: t is not None and t < entry * (1 - MIN_ROOM)) if down \
        else (lambda t: t is not None and t > entry * (1 + MIN_ROOM))
    if room(far) and room(band):
        target = max(far, band) if down else min(far, band)
    else:
        target = far if room(far) else band if room(band) else None
    target2 = band if room(band) and target is not None and (band < target if down else band > target) else None

    def pct(x):
        return None if x is None else 100 * (x / entry - 1)

    risk = abs(entry - stop)
    rr = abs(target - entry) / risk if target is not None and risk > 0 else None
    return {
        "direction": direction, "entry": entry, "entry_kind": kind,
        "stop": stop, "stop_pct": pct(stop),
        "target": target, "target_pct": pct(target),
        "target2": target2, "target2_pct": pct(target2),
        "rr": rr,
    }
