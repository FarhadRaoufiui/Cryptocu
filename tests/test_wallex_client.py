import pytest
import requests

from wallex_bot import wallex_client as wc


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


MARKETS = {"result": {"symbols": {
    "BTCUSDT": {"baseAsset": "BTC", "quoteAsset": "USDT", "faBaseAsset": "بیت‌کوین", "enBaseAsset": "Bitcoin"},
    "XYZTMN": {"baseAsset": "XYZ", "quoteAsset": "TMN"},
}}}


def test_get_markets_returns_symbols_map(monkeypatch):
    calls = []
    monkeypatch.setattr(wc.requests, "get", lambda url, **kw: calls.append((url, kw)) or FakeResponse(MARKETS))
    out = wc.get_markets()
    assert set(out) == {"BTCUSDT", "XYZTMN"}
    assert calls[0][0] == "https://api.wallex.ir/v1/markets"


def test_get_markets_propagates_http_errors(monkeypatch):
    monkeypatch.setattr(wc.requests, "get", lambda url, **kw: FakeResponse({}, status=500))
    with pytest.raises(requests.HTTPError):
        wc.get_markets()


def test_get_symbols_maps_names_and_defaults_missing_to_empty(monkeypatch):
    monkeypatch.setattr(wc.requests, "get", lambda url, **kw: FakeResponse(MARKETS))
    out = wc.get_symbols()
    assert out["BTCUSDT"] == {"base": "BTC", "quote": "USDT", "fa": "بیت‌کوین", "en": "Bitcoin"}
    assert out["XYZTMN"]["fa"] == "" and out["XYZTMN"]["en"] == ""


def test_get_candles_rejects_unknown_resolution_without_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network must not be touched")
    monkeypatch.setattr(wc.requests, "get", boom)
    with pytest.raises(ValueError):
        wc.get_candles("BTCUSDT", "5")


def test_get_candles_parses_floats_oldest_first_and_builds_window(monkeypatch):
    seen = {}

    def fake_get(url, params=None, **kw):
        seen.update(url=url, params=params)
        return FakeResponse({"s": "ok", "t": [1, 2], "o": ["1", "2"], "h": ["2", "3"],
                             "l": ["0.5", "1.5"], "c": ["1.5", "2.5"], "v": ["10", "20"]})

    monkeypatch.setattr(wc.requests, "get", fake_get)
    monkeypatch.setattr(wc.time, "time", lambda: 1_000_000)
    out = wc.get_candles("BTCUSDT", "1D", count=10)

    assert out == [
        {"t": 1, "o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5, "v": 10.0},
        {"t": 2, "o": 2.0, "h": 3.0, "l": 1.5, "c": 2.5, "v": 20.0},
    ]
    assert seen["url"].endswith("/v1/udf/history")
    assert seen["params"]["to"] == 1_000_000
    assert seen["params"]["from"] == 1_000_000 - 10 * 86400
    assert seen["params"]["symbol"] == "BTCUSDT" and seen["params"]["resolution"] == "1D"


def test_get_candles_raises_when_status_not_ok(monkeypatch):
    monkeypatch.setattr(wc.requests, "get", lambda url, **kw: FakeResponse({"s": "no_data"}))
    with pytest.raises(RuntimeError, match="no_data"):
        wc.get_candles("BTCUSDT", "1D")


def test_every_valid_resolution_has_a_duration():
    assert set(wc.RES_SECONDS) == wc.VALID_RESOLUTIONS


def test_get_all_depth_uses_public_all_markets_endpoint(monkeypatch):
    seen = []
    monkeypatch.setattr(wc.requests, "get", lambda url, **kw: seen.append((url, kw)) or
                        FakeResponse({"result": {"BTCUSDT": {"bid": [], "ask": []}}}))
    assert wc.get_all_depth()["BTCUSDT"] == {"bid": [], "ask": []}
    assert seen[0][0] == "https://api.wallex.ir/v2/depth/all"
