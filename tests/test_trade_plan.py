import pytest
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


def test_horizon_plan_targets_differ_by_horizon():
    from wallex_bot.trade_plan import horizon_plan
    p = 100.0
    short = horizon_plan(p, expected=103, low=97, high=108, direction="up")
    long = horizon_plan(p, expected=144, low=71, high=190, direction="up")
    assert short["target"] == 103 and long["target"] == 144
    assert short["stop"] == 97 and long["stop"] == 71
    assert short["target2"] == 108 and long["target2"] == 190
    assert short["entry"] == p and short["entry_kind"] == "market"
    assert short["rr"] == pytest.approx(1.0) and long["rr"] == pytest.approx(44 / 29)


def test_horizon_plan_down_mirrors():
    from wallex_bot.trade_plan import horizon_plan
    out = horizon_plan(100.0, expected=90, low=85, high=110, direction="down")
    assert out["target"] == 90 and out["target2"] == 85 and out["stop"] == 110


def test_horizon_plan_no_room_and_wrong_side_stop():
    from wallex_bot.trade_plan import horizon_plan
    flat = horizon_plan(100.0, expected=100.5, low=95, high=105, direction="up")
    assert flat["target"] is None and flat["rr"] is None
    bad = horizon_plan(100.0, expected=110, low=101, high=120, direction="up")  # stale band above price
    assert bad["stop"] == pytest.approx(95.0)
