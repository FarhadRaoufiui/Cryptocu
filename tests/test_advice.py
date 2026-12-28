from wallex_bot.advice import advise
from wallex_bot.candle_patterns import pattern_score
from wallex_bot.consensus import decide
from wallex_bot.fibonacci import analyze as fib, find_leg


def _c(i, p):
    return {"t": i * 86400, "o": p, "h": p * 1.01, "l": p * 0.99, "c": p, "v": 1.0}


def test_latest_leg_is_the_newest_swing_pair():
    sw = [(10, "L", 100.0), (20, "H", 150.0), (30, "L", 135.0)]
    assert find_leg(sw) == ("down", 135.0, 150.0, 30)


def test_find_leg_and_depth_for_up_leg():
    # real pullback: up leg 100 -> 150, price back at 125 (depth 0.5)
    sw2 = [(10, "L", 100.0), (20, "H", 150.0)]
    f2 = fib(sw2, 125.0)
    assert f2["leg"] == "up" and abs(f2["depth"] - 0.5) < 1e-9 and f2["state"] == "zone"
    assert f2["invalidation"] == 100.0
    assert [round(r["price"], 2) for r in f2["retracement"]] == [130.9, 125.0, 119.1, 110.7]


def test_small_leg_is_ignored():
    assert fib([(1, "L", 100.0), (5, "H", 101.0)], 100.5) is None


def test_extension_levels_for_up_leg():
    f = fib([(1, "L", 100.0), (5, "H", 150.0)], 140.0)  # projected from the leg start
    ext = {e["ratio"]: round(e["price"], 2) for e in f["extension"]}
    assert ext == {1.272: 163.6, 1.618: 180.9}


def test_confluence_marks_fib_on_a_pa_level():
    f = fib([(1, "L", 100.0), (5, "H", 150.0)], 140.0, pa_levels=[{"price": 125.2, "touches": 3}])
    assert f["confluence"] and f["confluence"][0]["ratio"] == 0.5


def test_decide_bullish_when_everything_agrees():
    fib_up = {"leg": "up", "depth": 0.5, "state": "zone", "confluence": []}
    d = decide(6, 6, "bullish", fib_up, 1.0, 50)
    assert d["direction"] == "up" and d["agree"] == 4 and d["methods"] == 5


def test_decide_neutral_on_conflict():
    fib_up = {"leg": "up", "depth": 0.5, "state": "zone", "confluence": []}
    d = decide(0, 6, "neutral", fib_up, 0.0, 50)
    assert d["direction"] is None or abs(d["score"]) < 0.5


def test_pattern_score_clipped():
    assert pattern_score([]) == 0.0


def test_advise_returns_all_methods_on_synthetic_series():
    cs = [_c(i, 100 + (i % 20) * 2 + i * 0.3) for i in range(400)]
    out = advise(cs)
    assert set(out["reasons"][i]["method"] for i in range(5)) == {"ichimoku", "price_action", "fibonacci", "patterns", "rsi"}
    assert out["direction"] in ("up", "down", None)
    assert (out["plan"] is None) == (out["direction"] is None)



def test_summary_is_the_short_form_used_by_screen_rows():
    from wallex_bot.advice import summary
    cs = [_c(i, 100 + (i % 20) * 2 + i * 0.3) for i in range(400)]
    s = summary(advise(cs))
    assert set(s) == {"direction", "score", "agree", "methods", "abstain"} and s["methods"] == 5


def test_down_leg_extension_never_projects_a_non_positive_price():
    # leg fell 100 -> 20 (-80%): 1.272 / 1.618 extensions would be below zero
    f = fib([(1, "H", 100.0), (5, "L", 20.0)], 25.0, pa_levels=[{"price": 50.0, "touches": 3}])
    assert f["leg"] == "down"
    assert all(e["price"] > 0 for e in f["extension"])
    assert all(c["price"] > 0 for c in f["confluence"])
    assert f["extension"] == []


def test_down_leg_extension_kept_when_price_positive():
    f = fib([(1, "H", 150.0), (5, "L", 100.0)], 110.0)  # 1.272 -> 86.4, 1.618 -> 69.1
    assert [round(e["price"], 1) for e in f["extension"]] == [86.4, 69.1]


def test_abstain_withholds_direction_and_plan_but_is_reported():
    from wallex_bot.price_action import analyze as pa_analyze
    cs = [_c(i, 100 + (i % 20) * 2 + i * 0.3) for i in range(400)]
    ich = {"score": 6, "max_score": 6, "verdict": "bullish", "abstain": True}
    out = advise(cs, ich=ich, pa=pa_analyze(cs))
    assert out["direction"] is None and out["plan"] is None
    assert out["abstain"] is True and out["ichimoku"]["abstain"] is True


def test_advise_reuses_precomputed_analyses(monkeypatch):
    import wallex_bot.advice as adv
    cs = [_c(i, 100 + (i % 20) * 2 + i * 0.3) for i in range(400)]
    ich, pa = adv.ichimoku_analyze(cs), adv.price_action(cs)

    def boom(*a, **k):
        raise AssertionError("must not recompute")
    monkeypatch.setattr(adv, "ichimoku_analyze", boom)
    monkeypatch.setattr(adv, "price_action", boom)
    assert adv.advise(cs, ich=ich, pa=pa)["price"] == pa["price"]


def test_screen_row_advice_matches_standalone_advise():
    from wallex_bot import upside
    cs = [_c(i, 100 + (i % 20) * 2 + i * 0.3) for i in range(400)]
    row = upside.screen_one("XUSDT", "X", "ایکس", cs, strict=False)
    if row is not None:  # synthetic series may be filtered out; when kept, summaries agree
        from wallex_bot.advice import summary
        assert row["advice"] == summary(advise(cs))

