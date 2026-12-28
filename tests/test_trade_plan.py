from wallex_bot.trade_plan import plan

PA = {"nearest_support": {"price": 98.0}, "nearest_resistance": {"price": 120.0}}


def test_up_plan_near_support_enters_at_market():
    p = plan(100.0, PA, "up", p90=130.0, p10=90.0)
    assert p["entry"] == 100.0 and p["entry_kind"] == "market"
    assert p["stop"] < p["entry"] < p["target"]
    assert p["target"] == 120.0          # resistance comes before p90
    assert p["target2"] == 130.0
    assert p["rr"] > 1


def test_up_plan_far_from_support_uses_limit_entry():
    pa = {"nearest_support": {"price": 80.0}, "nearest_resistance": {"price": 120.0}}
    p = plan(100.0, pa, "up")
    assert p["entry_kind"] == "limit" and 80.0 < p["entry"] < 81.0
    assert p["stop"] < 80.0


def test_down_plan_mirrors():
    p = plan(100.0, PA, "down", p90=110.0, p10=70.0)
    assert p["target"] < p["entry"] < p["stop"]
    assert p["entry_kind"] == "limit" and p["entry"] > 100.0   # resistance 120 is far: sell at 120
    assert p["target"] == 98.0 and p["stop"] == 120.0 * 1.01


def test_no_levels_falls_back_and_no_room_gives_no_target():
    p = plan(100.0, {}, "up")
    assert p["stop"] == 95.0 and p["target"] is None and p["rr"] is None
