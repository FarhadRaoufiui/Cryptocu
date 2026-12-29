import math

import pytest

from wallex_bot.portfolio import (
    PROFILES,
    build_all,
    capped_weights,
    min_buy_usdt,
    to_usdt,
    usdt_rate,
)


def row(symbol, base=None, fa="ایکس", price=10.0, potential=0.5, hist_pct=60.0, hist_n=30,
        expected_pct=5.0, upside_p90_pct=12.0, downside_p10_pct=-4.0):
    return {
        "symbol": symbol + "USDT", "base": base or symbol, "fa": fa, "price": price, "days": 7,
        "verdict": "bullish", "score": 5, "hist_up_pct": hist_pct, "hist_pct": hist_pct,
        "hist_n": hist_n, "upside_p90_pct": upside_p90_pct, "expected_pct": expected_pct,
        "downside_p10_pct": downside_p10_pct, "potential": potential,
    }


def mk(symbol, **kw):
    m = {"minNotional": 1, "minQty": 1e-6, "stepSize": 6, "quoteAsset": "USDT"}
    m.update(kw)
    return symbol + "USDT", m


ROWS = [
    row("A", potential=0.90, hist_pct=80, expected_pct=12, upside_p90_pct=30, downside_p10_pct=-15, price=2.0),
    row("B", potential=0.70, hist_pct=70, expected_pct=9, upside_p90_pct=22, downside_p10_pct=-9, price=5.0),
    row("C", potential=0.55, hist_pct=66, expected_pct=7, upside_p90_pct=18, downside_p10_pct=-6, price=20.0),
    row("D", potential=0.40, hist_pct=60, expected_pct=5, upside_p90_pct=14, downside_p10_pct=-5, price=100.0),
    row("E", potential=0.30, hist_pct=58, expected_pct=4, upside_p90_pct=11, downside_p10_pct=-4, price=50.0),
    row("F", potential=0.25, hist_pct=55, expected_pct=3, upside_p90_pct=10, downside_p10_pct=-3, price=1.0),
    row("G", potential=0.20, hist_pct=54, expected_pct=2, upside_p90_pct=8, downside_p10_pct=-3, price=3.0),
    row("H", potential=0.15, hist_pct=52, expected_pct=2, upside_p90_pct=7, downside_p10_pct=-2, price=4.0),
    row("I", potential=0.10, hist_pct=51, expected_pct=1, upside_p90_pct=6, downside_p10_pct=-2, price=6.0),
    row("Z", potential=0.0, hist_pct=50, expected_pct=0, upside_p90_pct=0, downside_p10_pct=-5, price=8.0),
]
MARKETS = dict(mk(r["base"], minNotional=1, minQty=1e-6, stepSize=6) for r in ROWS)
RATE = 300000.0


# --- conversion -------------------------------------------------------------

def test_to_usdt_converts_toman_and_keeps_usdt():
    assert to_usdt("3000000", "TMN", RATE) == pytest.approx(10.0)
    assert to_usdt("25", "USDT", RATE) == pytest.approx(25.0)
    assert to_usdt(25, "USDT", None) == pytest.approx(25.0)


@pytest.mark.parametrize("amount,currency,rate", [
    ("", "TMN", RATE), ("abc", "TMN", RATE), ("0", "TMN", RATE), ("-5", "USDT", RATE),
    ("nan", "USDT", RATE), ("inf", "USDT", RATE), ("100", "EUR", RATE),
    ("1000", "TMN", None), ("1000", "TMN", 0),
])
def test_to_usdt_rejects_bad_input(amount, currency, rate):
    with pytest.raises(ValueError):
        to_usdt(amount, currency, rate)


def test_usdt_rate_reads_usdttmn_last_price():
    markets = {"USDTTMN": {"stats": {"lastPrice": "290399.0"}}}
    assert usdt_rate(markets) == pytest.approx(290399.0)
    assert usdt_rate({}) is None
    assert usdt_rate({"USDTTMN": {"stats": {"lastPrice": "0"}}}) is None


# --- weights ----------------------------------------------------------------

def test_capped_weights_sum_to_one_and_respect_cap():
    w = capped_weights([10, 1, 1], 0.5)
    assert sum(w) == pytest.approx(1.0)
    assert w[0] == pytest.approx(0.5)
    assert w[1] == pytest.approx(0.25) and w[2] == pytest.approx(0.25)


def test_capped_weights_equal_when_cap_is_impossible():
    w = capped_weights([10, 1], 0.3)
    assert w == pytest.approx([0.5, 0.5])


def test_capped_weights_empty():
    assert capped_weights([], 0.5) == []


def test_min_buy_respects_step_size_and_min_qty():
    m = {"minNotional": 1, "minQty": 0.1, "stepSize": 0}
    assert min_buy_usdt(20.0, m) == pytest.approx(20.0)  # whole units only
    assert min_buy_usdt(0.05, {"minNotional": 1, "minQty": 1e-8, "stepSize": 8}) == pytest.approx(1.0)


# --- portfolios -------------------------------------------------------------

def build(rows=ROWS, amount="30000000", currency="TMN", markets=MARKETS, rate=RATE):
    return build_all(rows, amount, currency, rate, markets)


def test_build_all_has_three_profiles():
    out = build()
    assert set(out["portfolios"]) == set(PROFILES)
    assert out["budget_usdt"] == pytest.approx(100.0)
    assert out["budget_tmn"] == pytest.approx(30000000.0)
    assert out["days"] == 7 and out["hours"] is None


def test_build_all_hour_horizon():
    out = build_all(ROWS, "100", "USDT", RATE, MARKETS, hours=4)
    assert out["hours"] == 4 and out["days"] is None


def test_each_portfolio_respects_budget_and_weights():
    out = build()
    for name, p in out["portfolios"].items():
        total = p["reserve_usdt"] + sum(x["amount_usdt"] for x in p["positions"])
        assert total == pytest.approx(100.0, abs=0.02), name
        for x in p["positions"]:
            assert x["amount_usdt"] >= 1.0 - 1e-9
            assert x["amount_usdt"] <= x["price"] * x["quantity"] + 1e-6
            assert x["quantity"] > 0
            assert x["weight_pct"] == pytest.approx(100 * x["amount_usdt"] / 100.0, abs=1e-6)


def test_aggressive_is_most_concentrated_and_low_risk_most_diversified():
    p = build()["portfolios"]
    agg, bal, low = p["aggressive"], p["balanced"], p["low_risk"]
    assert len(agg["positions"]) <= len(bal["positions"]) <= len(low["positions"])
    assert max(x["weight_pct"] for x in agg["positions"]) > max(x["weight_pct"] for x in bal["positions"])
    assert max(x["weight_pct"] for x in bal["positions"]) > max(x["weight_pct"] for x in low["positions"])


def test_reserve_ordering():
    p = build()["portfolios"]
    assert p["aggressive"]["reserve_pct"] == pytest.approx(0, abs=0.01)
    assert 0 < p["balanced"]["reserve_pct"] < p["low_risk"]["reserve_pct"]


def test_low_risk_prefers_high_win_rate_and_small_drawdown():
    p = build()["portfolios"]
    low = {x["base"] for x in p["low_risk"]["positions"]}
    agg = {x["base"] for x in p["aggressive"]["positions"]}
    # "A" has the biggest potential but the deepest downside: top of aggressive, not of low-risk
    assert "A" in agg and "A" not in low


def test_zero_potential_coins_are_never_bought():
    p = build()["portfolios"]
    for prof in p.values():
        assert all(x["base"] != "Z" for x in prof["positions"])


def test_quantity_is_rounded_down_to_step_size():
    out = build(rows=[row("D", base="D", price=100.0, potential=0.5)], amount="1000", currency="USDT",
                markets=dict([mk("D", minNotional=1, minQty=1e-6, stepSize=2)]))
    pos = out["portfolios"]["aggressive"]["positions"]
    assert len(pos) == 1
    x = pos[0]
    assert x["quantity"] == pytest.approx(math.floor(1000 / 100.0 * 100) / 100)
    assert x["amount_usdt"] == pytest.approx(x["quantity"] * 100.0)


def test_small_budget_below_min_notional_goes_to_reserve():
    out = build(rows=ROWS[:2], amount="1.5", currency="USDT")
    for p in out["portfolios"].values():
        assert p["positions"] == []
        assert p["reserve_usdt"] == pytest.approx(1.5)
        assert p["reserve_pct"] == pytest.approx(100.0)


def test_no_candidates_returns_empty_portfolios():
    out = build(rows=[], amount="100", currency="USDT")
    assert set(out["portfolios"]) == set(PROFILES)
    for p in out["portfolios"].values():
        assert p["positions"] == []
        assert p["reserve_usdt"] == pytest.approx(100.0)


def test_expected_returns_are_weighted_by_amount():
    out = build(rows=ROWS[:1], amount="100", currency="USDT")
    p = out["portfolios"]["aggressive"]
    x = p["positions"][0]
    frac = x["amount_usdt"] / 100.0
    assert p["expected_pct"] == pytest.approx(frac * x["expected_pct"])
    assert p["worst_pct"] == pytest.approx(frac * x["downside_p10_pct"])
    assert p["best_pct"] == pytest.approx(frac * x["upside_p90_pct"])
    assert p["expected_profit_usdt"] == pytest.approx(p["expected_pct"])


def test_single_coin_aggressive_is_all_in_but_balanced_keeps_reserve():
    out = build(rows=ROWS[:1], amount="100", currency="USDT")
    agg = out["portfolios"]["aggressive"]
    bal = out["portfolios"]["balanced"]
    low = out["portfolios"]["low_risk"]
    assert agg["reserve_pct"] == 0 and agg["positions"][0]["weight_pct"] > 99
    assert bal["reserve_pct"] > 50  # cap 25% on a single coin
    assert low["reserve_pct"] >= bal["reserve_pct"]


def test_toman_and_usdt_amounts_agree():
    a = build(amount="30000000", currency="TMN")
    b = build(amount="100", currency="USDT")
    for k in PROFILES:
        pa, pb = a["portfolios"][k], b["portfolios"][k]
        assert [x["base"] for x in pa["positions"]] == [x["base"] for x in pb["positions"]]
        for xa, xb in zip(pa["positions"], pb["positions"]):
            assert xa["amount_usdt"] == pytest.approx(xb["amount_usdt"])
            assert xa["amount_tmn"] == pytest.approx(xb["amount_tmn"])


def test_pool_excludes_overbought_and_bearish_price_action():
    from wallex_bot.portfolio import _pick
    base = {"potential": 0.5, "expected_pct": 3, "hist_pct": 60, "downside_p10_pct": -2}
    rows = [
        dict(base, symbol="OK1USDT", rsi=55, pa_bias="neutral"),
        dict(base, symbol="OK2USDT", rsi=None, pa_bias="bullish"),
        dict(base, symbol="HOT", rsi=75, pa_bias="neutral"),
        dict(base, symbol="BEAR", rsi=50, pa_bias="bearish"),
    ]
    for profile in ("aggressive", "balanced", "low_risk"):
        syms = {r["symbol"] for r, _ in _pick(rows, profile)}
        assert syms <= {"OK1USDT", "OK2USDT"}, profile


def test_positions_carry_pick_reason_and_explain():
    from wallex_bot.portfolio import pick_reason
    row = {"potential": 0.1, "downside_p10_pct": -5.0, "hist_pct": 60.0}
    for p in ("aggressive", "balanced", "low_risk"):
        assert pick_reason(row, p, 1, 3)


def test_short_portfolio_reverses_price_moves_and_excludes_opposing_signals():
    short = dict(row("S", expected_pct=-5, upside_p90_pct=8, downside_p10_pct=-15),
                 rsi=45, pa_bias="bearish")
    oversold = dict(row("O"), rsi=25, pa_bias="bearish")
    opposing = dict(row("P"), rsi=45, pa_bias="bullish")
    out = build_all([short, oversold, opposing], 100, "USDT", None, direction="down")
    for p in out["portfolios"].values():
        assert [x["base"] for x in p["positions"]] == ["S"]
        pos = p["positions"][0]
        assert pos["direction"] == "short"
        assert p["expected_pct"] == pytest.approx(pos["weight_pct"] * 5 / 100)
        assert p["best_pct"] == pytest.approx(pos["weight_pct"] * 15 / 100)
        assert p["worst_pct"] == pytest.approx(pos["weight_pct"] * -8 / 100)


def test_both_directions_share_budget_and_use_short_risk_in_explanations():
    long = dict(row("L", expected_pct=5, upside_p90_pct=12, downside_p10_pct=-4),
                rsi=50, pa_bias="neutral")
    short = dict(row("S", expected_pct=-6, upside_p90_pct=8, downside_p10_pct=-14),
                 rsi=50, pa_bias="neutral")
    out = build_all(([long], [short]), 100, "USDT", None, direction="both")
    for p in out["portfolios"].values():
        positions = {x["direction"]: x for x in p["positions"]}
        assert set(positions) == {"long", "short"}
        assert sum(x["amount_usdt"] for x in positions.values()) + p["reserve_usdt"] == pytest.approx(100)
        l, s = positions["long"], positions["short"]
        assert p["expected_pct"] == pytest.approx((l["amount_usdt"] * 5 + s["amount_usdt"] * 6) / 100)
        assert p["best_pct"] == pytest.approx((l["amount_usdt"] * 12 + s["amount_usdt"] * 14) / 100)
        assert p["worst_pct"] == pytest.approx((l["amount_usdt"] * -4 - s["amount_usdt"] * 8) / 100)
        if p["profile"] != "aggressive":
            assert "p90" in s["pick_reason"]


def test_balanced_short_prefers_positive_position_returns():
    from wallex_bot.portfolio import _pick
    rows = [row(str(i), expected_pct=-1) for i in range(3)]
    rows.append(row("wrong", potential=100, expected_pct=1))
    picked = _pick(rows, "balanced", "down")
    assert {r["base"] for r, _ in picked} == {"0", "1", "2"}


@pytest.mark.parametrize("profile,cap", [("balanced", 25), ("low_risk", 15)])
def test_non_aggressive_cap_is_relative_to_total_budget_after_minimum_filtering(profile, cap):
    rows = [
        row("A", potential=0.9, price=1),
        row("B", potential=0.8, price=1),
        row("C", potential=0.7, price=1),
    ]
    markets = dict(mk(r["base"], minNotional=1) for r in rows)
    markets["CUSDT"]["minNotional"] = 31
    portfolio = build(rows=rows, amount=100, currency="USDT", markets=markets)["portfolios"][profile]

    assert portfolio["positions"]
    assert "C" not in {p["base"] for p in portfolio["positions"]}
    assert all(p["amount_usdt"] <= cap + 1e-9 for p in portfolio["positions"])


def test_minimums_are_checked_again_after_quantity_rounding():
    rows = [row("A", price=1, potential=0.9)]
    markets = dict([mk("A", minNotional=1.05, minQty=1e-6, stepSize=0)])
    portfolio = build(rows=rows, amount=1.1, currency="USDT", markets=markets)["portfolios"]["aggressive"]

    assert portfolio["positions"] == []


def test_min_qty_is_checked_after_quantity_rounding():
    rows = [row("A", price=1, potential=0.9)]
    markets = dict([mk("A", minNotional=1, minQty=2.5, stepSize=0)])
    portfolio = build(rows=rows, amount=2.5, currency="USDT", markets=markets)["portfolios"]["aggressive"]

    assert portfolio["positions"] == []


def test_malformed_step_size_uses_default_in_output():
    rows = [row("A", price=1, potential=0.9)]
    markets = dict([mk("A", stepSize="not-an-int")])
    position = build(rows=rows, amount=10, currency="USDT", markets=markets)["portfolios"]["aggressive"]["positions"][0]

    assert position["step"] == 8


def test_decimal_order_sizing_does_not_lose_exact_quantity_to_float_division():
    rows = [row("A", price=0.1, potential=0.9)]
    markets = dict([mk("A", minNotional=0.3, minQty=1, stepSize=0)])
    position = build(rows=rows, amount=0.3, currency="USDT", markets=markets)["portfolios"]["aggressive"]["positions"][0]

    assert position["quantity"] == 3
    assert position["amount_usdt"] == pytest.approx(0.3)


@pytest.mark.parametrize("profile,cap", [("balanced", 25), ("low_risk", 15)])
def test_both_directions_share_the_per_coin_cap(profile, cap):
    long = row("A", potential=0.9, price=1)
    short = row("A", potential=0.8, price=1, expected_pct=-1)
    out = build_all(([long], [short]), 100, "USDT", None, direction="both")
    positions = out["portfolios"][profile]["positions"]

    assert {p["direction"] for p in positions} == {"long", "short"}
    assert sum(p["amount_usdt"] for p in positions) <= cap + 1e-9
