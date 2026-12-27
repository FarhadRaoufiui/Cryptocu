import pytest

from wallex_bot.daily_strategy import (MIN_CANDLES, analyze_daily, atr_adx, backtest, ema,
                            position_size)


def make(n, f, vol=lambda i: 100.0, rng=0.01):
    out = []
    for i in range(n):
        p = f(i)
        out.append({"t": i * 86400, "o": p, "h": p * (1 + rng), "l": p * (1 - rng), "c": p, "v": vol(i)})
    return out


def test_ema_constant():
    e = ema([5.0] * 30, 10)
    assert e[8] is None and e[9] == pytest.approx(5.0) and e[-1] == pytest.approx(5.0)


def test_adx_high_in_steady_trend():
    c = [100 + i for i in range(80)]
    h = [x + 0.5 for x in c]
    l = [x - 0.5 for x in c]
    _, adx = atr_adx(h, l, c)
    assert adx[-1] > 50


def test_position_size_caps_and_risk():
    assert position_size(100, 90) == pytest.approx(0.15)
    assert position_size(100, 99.9) == 1.0
    assert position_size(100, 100) == 0.0


def test_too_few_candles():
    with pytest.raises(ValueError):
        analyze_daily(make(MIN_CANDLES - 1, lambda i: 100))


def test_buy_on_breakout_with_volume():
    candles = make(260, lambda i: 100 + i * 0.5)
    candles[-1].update(c=candles[-1]["c"] + 8, h=candles[-1]["c"] + 9, v=500.0)
    out = analyze_daily(candles)
    assert out["signal"] == "buy"
    assert all(x["ok"] for x in out["checks"])
    assert out["stop"] < out["price"] and 0 < out["size_pct"] <= 100


def test_flat_market_waits():
    out = analyze_daily(make(260, lambda i: 100.0))
    assert out["signal"] in ("wait", "exit")


def test_backtest_runs_and_wins_in_uptrend():
    candles = make(400, lambda i: 100 * 1.004 ** i, vol=lambda i: 100 + (i % 7) * 20, rng=0.001)
    res = backtest(candles)
    assert res["max_dd_pct"] >= 0
    assert res["total_pct"] > 0
