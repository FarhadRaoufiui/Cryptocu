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


def _lines(ten, kij, ra=None, rb=None, n=None):
    n = n or len(ten)
    none = [None] * n
    return {"tenkan": ten, "kijun": kij, "span_a": ra or none, "span_b": rb or none,
            "raw_a": ra or none, "raw_b": rb or none}


def test_tk_cross_event_strength_by_cloud_side():
    from wallex_bot.signal_engine import ichimoku_events
    ich = _lines([9, 11], [10, 10], ra=[5, 5], rb=[4, 4])  # bullish cross, price above cloud
    ev = ichimoku_events(ich, [20, 20], 1, shift=1)
    cross = [e for e in ev if e["type"] == "tk_cross"][0]
    assert cross["direction"] == "bullish" and cross["strength"] == "strong"
    ich = _lines([9, 11], [10, 10], ra=[50, 50], rb=[40, 40])  # same cross, price below cloud
    cross = [e for e in ichimoku_events(ich, [20, 20], 1, shift=1) if e["type"] == "tk_cross"][0]
    assert cross["strength"] == "weak"


def test_no_events_without_cross_or_twist():
    from wallex_bot.signal_engine import ichimoku_events
    ich = _lines([11, 12, 13], [10, 10, 10], ra=[5, 5, 5], rb=[4, 4, 4])
    types = {e["type"] for e in ichimoku_events(ich, [20, 20, 20], 2, shift=1)}
    assert "tk_cross" not in types and "kumo_twist" not in types


def test_kumo_twist_event():
    from wallex_bot.signal_engine import ichimoku_events
    ich = _lines([1, 1, 1], [1, 1, 1], ra=[4, 5, 7], rb=[6, 6, 6])
    twist = [e for e in ichimoku_events(ich, [10, 10, 10], 2, shift=1) if e["type"] == "kumo_twist"]
    assert twist and twist[0]["direction"] == "bullish"


def test_chikou_status():
    from wallex_bot.signal_engine import chikou_status
    ich = _lines([10] * 4, [10] * 4, ra=[None, 8, 8, 8], rb=[None, 6, 6, 6])
    assert chikou_status(ich, [10, 10, 10, 20], 3, shift=2) == "bull"
    assert chikou_status(ich, [10, 10, 10, 1], 3, shift=2) == "bear"
    assert chikou_status(ich, [10, 10, 10, 10], 3, shift=2) == "blocked"
    assert chikou_status(ich, [10, 10, 10, 10], 1, shift=2) == "unknown"


def test_analyze_exposes_events_and_keeps_score():
    out = analyze(make(300, lambda i: 100 + i))
    assert {e["type"] for e in out["events"]} >= {"chikou", "cloud_thickness"}
    assert out["max_score"] == 6 and out["score"] == 6
