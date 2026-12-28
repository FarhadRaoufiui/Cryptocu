import pytest

from wallex_bot import macro
from wallex_bot.news import news_summary


def series(n, f):
    return [f(i) for i in range(n)]


def test_uptrend_is_bullish_and_expects_higher_price():
    closes = series(400, lambda i: 100 * 1.003 ** i + (i % 3))
    res = macro.analyze(closes)
    assert [h["days"] for h in res["horizons"]] == [30, 90, 180, 365]
    assert all(h["verdict"] == "bullish" and h["expected"] > closes[-1] for h in res["horizons"])


def test_downtrend_is_bearish_and_expects_lower_price():
    closes = series(400, lambda i: 1000 * 0.997 ** i + (i % 3))
    res = macro.analyze(closes)
    assert all(h["verdict"] == "bearish" and h["expected"] < closes[-1] for h in res["horizons"])


def test_range_brackets_expected_and_is_flagged_when_history_short():
    res = macro.analyze(series(200, lambda i: 100 + (i % 7)))
    h365 = res["horizons"][-1]
    assert not h365["enough_data"]
    for h in res["horizons"]:
        assert h["low"] <= h["expected"] <= h["high"]


def test_news_moves_score_more_on_short_horizon():
    closes = series(400, lambda i: 100 + (i % 7))
    pos = news_summary([{"sentiment": 1}] * 5)
    base = macro.analyze(closes)["horizons"]
    with_news = macro.analyze(closes, pos)["horizons"]
    d30 = with_news[0]["score"] - base[0]["score"]
    d365 = with_news[3]["score"] - base[3]["score"]
    assert d30 == pytest.approx(0.25 * macro.TILT_SCALE) and d365 == pytest.approx(0.05 * macro.TILT_SCALE)


def test_too_little_data_raises():
    with pytest.raises(ValueError):
        macro.analyze([1.0] * 10)


def test_target_dates_are_in_the_future_from_last_candle():
    day = 86400
    times = [1_700_000_000 + i * day for i in range(400)]
    res = macro.analyze(series(400, lambda i: 100 + (i % 7)), times=times)
    last = times[-1]
    h30 = res["horizons"][0]
    assert h30["target_date"] == "2025-01-16"  # last candle 2024-12-17 + 30 days
    assert res["horizons"][3]["target_date"] is not None and last < last + 365 * day


def _items(cat, sentiments):
    return [{"title": f"{cat}{i}", "category": cat, "sentiment": s} for i, s in enumerate(sentiments)]


def test_asset_news_weights_categories_per_asset():
    pool = (_items("market", [1] * 5) + _items("region", [-1] * 5)
            + _items("domestic", [-1] * 5) + _items("fa", [1] * 5))
    gold = macro.asset_news(pool, macro.ASSETS["gold_usd"]["weights"])  # fa has weight 0 here
    dollar = macro.asset_news(pool, macro.ASSETS["dollar"]["weights"])
    assert gold["score"] == pytest.approx(0.5 - 0.4 - 0.1)
    assert dollar["score"] == pytest.approx(0.2 - 0.2 - 0.2 + 0.4)
    assert dollar["label"] == "positive" and set(dollar["categories"]) == {"market", "region", "domestic", "fa"}


def test_asset_news_skips_empty_categories_and_handles_no_news():
    only_domestic = macro.asset_news(_items("domestic", [1, 1]), macro.ASSETS["dollar"]["weights"])
    assert only_domestic["score"] == pytest.approx(1.0)
    assert macro.asset_news([], macro.ASSETS["dollar"]["weights"])["label"] == "no_news"


def test_expected_price_follows_trend_and_sits_inside_range():
    closes = series(400, lambda i: 100 * 1.004 ** i + (i % 5))  # roughly +330% per year
    for h in macro.analyze(closes)["horizons"]:
        assert closes[-1] < h["expected"]
        assert h["low"] < h["expected"] < h["high"]
    h365 = macro.analyze(closes)["horizons"][-1]
    assert h365["expected_change_pct"] > 100  # half-strength trend is still large for a strong uptrend


def test_intraday_horizons_are_4_6_12_hours_and_use_hourly_bars():
    closes = series(720, lambda i: 100 * 1.001 ** i + (i % 4))
    res = macro.analyze_intraday(closes)
    assert [h["hours"] for h in res["horizons"]] == [4, 6, 12]
    assert all(h["period"] == "hour" and h["days"] is None for h in res["horizons"])
    assert res["horizons"][0]["label"] == "۴ ساعت"
    for h in res["horizons"]:
        assert h["low"] <= h["expected"] <= h["high"] and h["expected"] > closes[-1]


def test_intraday_too_little_data_raises():
    with pytest.raises(ValueError):
        macro.analyze_intraday([1.0] * 10)


def test_daily_horizon_labels_and_period():
    res = macro.analyze(series(400, lambda i: 100 + (i % 7)))
    assert [h["label"] for h in res["horizons"]] == ["۱ ماه", "۳ ماه", "۶ ماه", "۱۲ ماه"]
    assert all(h["period"] == "day" for h in res["horizons"])
