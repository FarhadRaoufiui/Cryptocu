import requests

from wallex_bot.app import app
from wallex_bot.web import coin


def test_landing_summary_keeps_news_without_requesting_wallex(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("Homepage news must not request order-book or market data")
    monkeypatch.setattr(coin.wallex, "get_markets", fail)
    monkeypatch.setattr(coin.wallex.requests, "get", fail)
    monkeypatch.setattr(coin, "fetch_iranian_market_news", lambda **kw: ([{"title": "خبر"}], []))
    response = app.test_client().get("/api/v1/landing-summary")
    assert response.status_code == 200
    assert response.get_json() == {"headlines": [{"title": "خبر"}], "errors": []}


def test_landing_summary_handles_news_failure(monkeypatch):
    def fail(**kwargs):
        raise requests.ConnectionError()
    monkeypatch.setattr(coin, "fetch_iranian_market_news", fail)
    data = app.test_client().get("/api/v1/landing-summary").get_json()
    assert data["headlines"] == []
    assert data["errors"]
    assert "buy_volume" not in data and "sell_volume" not in data
