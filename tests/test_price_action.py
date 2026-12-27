from wallex_bot.price_action import analyze, levels, structure, swings, sweeps


def C(h, l, c=None):
    c = (h + l) / 2 if c is None else c
    return {"o": c, "h": h, "l": l, "c": c, "t": 0}


def wave(base, step, n=60, amp=4, period=8):
    """Zigzag with a drift of `step` per candle."""
    cs = []
    for i in range(n):
        mid = base + step * i + (amp if (i % period) < period // 2 else -amp)
        cs.append(C(mid + 1, mid - 1))
    return cs


def test_uptrend_structure():
    cs = wave(100, 1.0)
    st = structure(cs, swings(cs))
    assert st["trend"] == "up" and st["hh"] and st["hl"]


def test_downtrend_structure():
    cs = wave(200, -1.0)
    st = structure(cs, swings(cs))
    assert st["trend"] == "down"


def test_levels_cluster_and_kind():
    sw = [(1, "H", 100.0), (5, "H", 100.4), (9, "L", 80.0)]
    lv = levels(sw, price=90.0)
    top = [x for x in lv if x["kind"] == "resistance"]
    assert len(top) == 1 and top[0]["touches"] == 2
    assert [x for x in lv if x["kind"] == "support"][0]["price"] == 80.0


def test_bullish_sweep():
    cs = wave(100, 0.0, n=40)
    low = min(c["l"] for c in cs)
    cs.append(C(low + 3, low - 2, low + 2))  # wick below prior lows, closes back above
    out = sweeps(cs, swings(cs))
    assert any(s["kind"] == "bullish" and s["i"] == len(cs) - 1 for s in out)


def test_analyze_shape_and_too_short():
    out = analyze(wave(100, 1.0))
    assert out["bias"] in ("bullish", "bearish", "neutral")
    assert out["nearest_support"] is None or out["nearest_support"]["price"] < out["price"]
    try:
        analyze(wave(100, 1.0, n=10))
    except ValueError:
        return
    raise AssertionError("expected ValueError")
