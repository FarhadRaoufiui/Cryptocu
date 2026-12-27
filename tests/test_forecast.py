from wallex_bot.forecast import calibrate, forecast


def test_bands_are_ordered_and_have_7_days():
    closes = [100 + (i % 7) for i in range(200)]
    b = forecast(closes, n_sims=300)
    assert len(b) == 7
    for d in b:
        assert d["p10"] <= d["p50"] <= d["p90"]


def test_band_widens_over_time():
    closes = [100 * (1.01 if i % 2 else 0.99) ** 1 + i * 0 for i in range(200)]
    closes = [100 + ((i * 37) % 11 - 5) for i in range(200)]
    b = forecast(closes, n_sims=500)
    w1 = b[0]["p90"] - b[0]["p10"]
    w7 = b[-1]["p90"] - b[-1]["p10"]
    assert w7 > w1


def test_zero_volatility_gives_no_spread():
    closes = [100.0] * 200
    b = forecast(closes, n_sims=50)
    assert all(abs(d["p10"] - 100) < 1e-9 and abs(d["p90"] - 100) < 1e-9 for d in b)


def test_calibrate_runs():
    closes = [100 + ((i * 37) % 11 - 5) + i * 0.1 for i in range(260)]
    r = calibrate(closes, n_sims=100, step=20)
    assert r["n"] > 0 and 0 <= r["coverage_pct"] <= 100


def test_block_bootstrap_is_deterministic_and_valid():
    closes = [100 + ((i * 37) % 11 - 5) + i * 0.1 for i in range(200)]
    a = forecast(closes, n_sims=200, seed=3, block=5)
    b = forecast(closes, n_sims=200, seed=3, block=5)
    assert a == b
    assert len(a) == 7 and all(d["p10"] <= d["p50"] <= d["p90"] for d in a)


def test_block_bootstrap_handles_short_history():
    closes = [100.0 + k for k in range(10)]
    b = forecast(closes, n_sims=50, block=5)
    assert len(b) == 7 and all(d["p10"] <= d["p50"] <= d["p90"] for d in b)

