import pytest

from wallex_bot.signal_engine import analyze, cloud_distance, verdict_probability


def make(n, f):
    return [{"t": i * 86400, "o": f(i), "h": f(i) * 1.01, "l": f(i) * 0.99, "c": f(i), "v": 1.0}
            for i in range(n)]


def test_cloud_distance():
    assert cloud_distance(110, 100, 95) == pytest.approx(0.10)
    assert cloud_distance(80, 100, 95) == pytest.approx(15 / 95)
    assert cloud_distance(97, 100, 95) == 0.0
    assert cloud_distance(100, None, 95) is None


def test_analyze_reports_probability_and_abstain():
    out = analyze(make(300, lambda i: 100 + i))
    assert out["verdict"] == "bullish"
    assert out["abstain"] is False
    p = out["probability_up"]
    assert p["n"] > 0 and 0 <= p["probability_up_pct"] <= 100
    assert p["probability_up_pct"] > 50  # rising series: same verdict was always followed by up


def test_abstain_when_price_far_from_cloud():
    # long uptrend followed by a deep drop: price ends far below the cloud
    def f(i):
        if i < 250:
            return 100 + i * 2
        return 600 - (i - 250) * 12
    out = analyze(make(300, f))
    assert out["cloud_distance_pct"] > 30
    assert out["abstain"] is True


def test_probability_insufficient_history():
    assert verdict_probability(make(80, lambda i: 100 + i))["probability_up_pct"] is None
