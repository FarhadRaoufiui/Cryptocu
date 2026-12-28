import requests

from wallex_bot.app import app
from wallex_bot.landing import order_book_leaders
from wallex_bot.web import coin


MARKETS = {
    "AAAUSDT": {"baseAsset": "AAA", "quoteAsset": "USDT", "faBaseAsset": "الف"},
    "BBBUSDT": {"baseAsset": "BBB", "quoteAsset": "USDT"},
    "CCCTMN": {"baseAsset": "CCC", "quoteAsset": "TMN"},
    "BADUSDT": {"baseAsset": "BAD", "quoteAsset": "USDT"},
}
BOOKS = {
    "AAAUSDT": {"bid": [{"sum": "10.25"}, {"sum": "9.75"}], "ask": [{"sum": "5"}]},
    "BBBUSDT": {"bid": [{"sum": "3"}], "ask": [{"sum": "100"}]},
    "CCCTMN": {"bid": [{"sum": "10000"}], "ask": [{"sum": "10000"}]},
    "BADUSDT": {"bid": [{"sum": "NaN"}], "ask": [{"sum": "-"}]},
}


def test_order_book_rankings_are_separate_comparable_and_ignore_bad_data():
    leaders = order_book_leaders(MARKETS, BOOKS)
    assert [(r["symbol"], r["volume"]) for r in leaders["buy_volume"]] == [
        ("AAAUSDT", 20), ("BBBUSDT", 3)]
    assert [(r["symbol"], r["volume"]) for r in leaders["sell_volume"]] == [
        ("BBBUSDT", 100), ("AAAUSDT", 5)]


def test_landing_summary_uses_depth_and_caches_it(monkeypatch):
    coin._landing_volume_cache.clear()
    calls = []
    monkeypatch.setattr(coin.wallex, "get_markets", lambda: MARKETS)
    monkeypatch.setattr(coin.wallex, "get_all_depth", lambda: calls.append(1) or BOOKS)
    monkeypatch.setattr(coin, "fetch_macro_pool", lambda **kw: ([{"title": "خبر"}], []))
    client = app.test_client()
    first = client.get("/api/v1/landing-summary").get_json()
    second = client.get("/api/v1/landing-summary").get_json()
    assert first == second
    assert first["buy_volume"][0]["symbol"] == "AAAUSDT"
    assert first["sell_volume"][0]["symbol"] == "BBBUSDT"
    assert first["headlines"][0]["title"] == "خبر"
    assert first["volume_error"] is None
    assert len(calls) == 1
    coin._landing_volume_cache.clear()


def test_failed_depth_does_not_hide_news_or_create_fake_zero_volumes(monkeypatch):
    coin._landing_volume_cache.clear()
    monkeypatch.setattr(coin.wallex, "get_markets", lambda: MARKETS)
    def fail():
        raise requests.ConnectionError()
    monkeypatch.setattr(coin.wallex, "get_all_depth", fail)
    monkeypatch.setattr(coin, "fetch_macro_pool", lambda **kw: ([{"title": "خبر"}], []))
    data = app.test_client().get("/api/v1/landing-summary").get_json()
    assert data["buy_volume"] == data["sell_volume"] == []
    assert data["volume_error"]
    assert data["headlines"][0]["title"] == "خبر"
    assert coin._landing_volume_cache.get("leaders") is None


def test_news_failure_does_not_hide_order_book(monkeypatch):
    coin._landing_volume_cache.clear()
    monkeypatch.setattr(coin.wallex, "get_markets", lambda: MARKETS)
    monkeypatch.setattr(coin.wallex, "get_all_depth", lambda: BOOKS)
    def fail(**kwargs):
        raise requests.ConnectionError()
    monkeypatch.setattr(coin, "fetch_macro_pool", fail)
    data = app.test_client().get("/api/v1/landing-summary").get_json()
    assert data["buy_volume"] and data["sell_volume"]
    assert not data["headlines"] and data["errors"]
    coin._landing_volume_cache.clear()
