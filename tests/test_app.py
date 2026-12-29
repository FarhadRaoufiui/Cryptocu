

import pytest
import requests

from wallex_bot import app as appmod
from wallex_bot import cache as cache_mod
from wallex_bot import wallex_client as wc
from wallex_bot.web import common, coin, macro_routes as mr, news_routes as nr, screens as sc

SYMBOLS = {
    "BTCUSDT": {"base": "BTC", "quote": "USDT", "fa": "بیت‌کوین", "en": "Bitcoin"},
    "ETHUSDT": {"base": "ETH", "quote": "USDT", "fa": "اتریوم", "en": "Ethereum"},
    "USDTTMN": {"base": "USDT", "quote": "TMN", "fa": "تتر", "en": "Tether"},
}


def make_candles(n, f=lambda i: 100 + i):
    return [{"t": i * 86400, "o": f(i), "h": f(i) * 1.01, "l": f(i) * 0.99, "c": f(i), "v": 1.0}
            for i in range(n)]


class FakeClock:
    """Replaces the cache clock so a test can make time pass instantly."""

    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


clock = FakeClock()


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    """Empty module caches and no network: every test starts clean."""
    for c in (*sc._screen_caches.values(), sc._portfolio_cache, common.symbols_cache, mr._macro_cache):
        c.clear()
    monkeypatch.setattr(cache_mod, "now", clock)

    def no_network(*a, **k):
        raise AssertionError("unexpected network call")

    monkeypatch.setattr(wc, "get_symbols", lambda: SYMBOLS)
    monkeypatch.setattr(wc, "get_candles", lambda *a, **k: make_candles(400))
    monkeypatch.setattr(wc, "get_markets", no_network)
    monkeypatch.setattr(nr, "fetch_news", no_network)
    monkeypatch.setattr(nr, "available_sources", no_network)


@pytest.fixture
def client():
    return appmod.app.test_client()


# --- helpers ----------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("btc", "BTCUSDT"),
    (" b-t c ", "BTCUSDT"),
    ("ethusdt", "ETHUSDT"),
    ("usdttmn", "USDTTMN"),
    ("", ""),
    (None, ""),
    ("!!!", ""),
])
def test_normalize(raw, expected):
    assert common.normalize(raw) == expected


def test_feeds_arg_keeps_http_only_dedupes_and_caps_at_three(client):
    q = "a.com,https://a.com/x,http://b.com/y,https://a.com/x\nhttps://c.com/z,https://d.com/w"
    with appmod.app.test_request_context("/", query_string={"feeds": q}):
        assert common.feeds_arg() == ["https://a.com/x", "http://b.com/y", "https://c.com/z"]


def test_symbols_cache_is_reused_within_ttl(monkeypatch):
    calls = []
    monkeypatch.setattr(wc, "get_symbols", lambda: calls.append(1) or SYMBOLS)
    common.symbols()
    common.symbols()
    assert len(calls) == 1


# --- index and symbols ------------------------------------------------------

def test_index_serves_page(client):
    r = client.get("/")
    assert r.status_code == 200 and b"<html" in r.data.lower()


def test_react_ui_is_opt_in_and_reports_missing_build(monkeypatch, tmp_path, client):
    monkeypatch.setenv("WALLEX_REACT_UI", "1")
    monkeypatch.setattr(appmod.app, "static_folder", str(tmp_path))
    r = client.get("/")
    assert r.status_code == 503
    assert "رابط کاربری React" in r.get_data(as_text=True)


def test_react_ui_serves_entrypoint_and_hashed_assets(monkeypatch, tmp_path, client):
    spa = tmp_path / "spa"
    assets = spa / "assets"
    assets.mkdir(parents=True)
    (spa / "index.html").write_text(
        '<script type="module" src="/static/spa/assets/app-123.js"></script>'
        '<link rel="stylesheet" href="/static/spa/assets/app-123.css">',
        encoding="utf-8",
    )
    (assets / "app-123.js").write_text("console.log('fixture');", encoding="utf-8")
    (assets / "app-123.css").write_text("body{color:green}", encoding="utf-8")
    monkeypatch.setenv("WALLEX_REACT_UI", "1")
    monkeypatch.setattr(appmod.app, "static_folder", str(tmp_path))

    assert client.get("/").status_code == 200
    assert client.get("/static/spa/assets/app-123.js").data == b"console.log('fixture');"
    assert client.get("/static/spa/assets/app-123.css").content_type.startswith("text/css")
    assert client.get("/static/spa/assets/missing-999.js").status_code == 404


def test_legacy_ui_wins_when_react_build_exists(monkeypatch, tmp_path, client):
    spa = tmp_path / "spa"
    spa.mkdir()
    (spa / "index.html").write_text("REACT FIXTURE", encoding="utf-8")
    monkeypatch.setattr(appmod.app, "static_folder", str(tmp_path))
    monkeypatch.delenv("WALLEX_REACT_UI", raising=False)
    assert b"REACT FIXTURE" not in client.get("/").data


def test_react_flag_is_evaluated_per_request(monkeypatch, tmp_path, client):
    spa = tmp_path / "spa"
    spa.mkdir()
    (spa / "index.html").write_text("REACT FIXTURE", encoding="utf-8")
    monkeypatch.setattr(appmod.app, "static_folder", str(tmp_path))
    monkeypatch.setenv("WALLEX_REACT_UI", "0")
    assert b"REACT FIXTURE" not in client.get("/").data
    monkeypatch.setenv("WALLEX_REACT_UI", "on")
    assert client.get("/").data == b"REACT FIXTURE"


def test_react_ui_does_not_change_api_or_docs(monkeypatch, client):
    monkeypatch.setenv("WALLEX_REACT_UI", "1")
    assert client.get("/api/v1/symbols").status_code == 200
    assert client.get("/docs").status_code == 200


def test_frontend_assets_are_served_without_falling_through_to_an_api_route(client):
    """The SPA entrypoint and its bundled assets are separate HTTP contracts.

    Keep this coverage close to the route tests: a frontend migration must not
    accidentally turn missing/static assets into JSON API responses (or vice
    versa).
    """
    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/js/app.js").status_code == 200
    assert client.get("/static/css/style.css").content_type.startswith("text/css")
    assert client.get("/static/js/app.js").content_type.startswith("text/javascript")


def test_api_documentation_routes_remain_available_during_frontend_migration(client):
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert docs.content_type.startswith("text/html")
    assert b"/openapi.json" in docs.data

    spec = client.get("/openapi.json")
    assert spec.status_code == 200
    assert spec.is_json
    assert spec.get_json()["openapi"].startswith("3.")


def test_unknown_frontend_path_does_not_mask_api_not_found(client):
    response = client.get("/api/v1/not-a-route")
    assert response.status_code == 404


def test_static_font_is_served(client):
    assert client.get("/static/fonts/BYekan.woff").status_code == 200


def test_old_unversioned_routes_are_gone(client):
    assert client.get("/api/symbols").status_code == 404


def test_symbols_lists_only_usdt_quotes(client):
    assert client.get("/api/v1/symbols").get_json() == ["BTCUSDT", "ETHUSDT"]


def test_symbols_returns_empty_list_when_wallex_is_down(client, monkeypatch):
    def down():
        raise requests.ConnectionError()
    monkeypatch.setattr(wc, "get_symbols", down)
    assert client.get("/api/v1/symbols").get_json() == []


# --- shared validation across the per-symbol endpoints ----------------------

SYMBOL_ENDPOINTS = ["analyze", "analyze-news", "patterns", "forecast", "lines", "price-action"]


@pytest.mark.parametrize("ep", SYMBOL_ENDPOINTS)
def test_missing_symbol_is_400(client, ep):
    r = client.get(f"/api/v1/{ep}")
    assert r.status_code == 400 and "error" in r.get_json()


@pytest.mark.parametrize("ep", SYMBOL_ENDPOINTS)
def test_bad_resolution_is_400(client, ep):
    r = client.get(f"/api/v1/{ep}?symbol=btc&resolution=7")
    assert r.status_code == 400


@pytest.mark.parametrize("ep", SYMBOL_ENDPOINTS + ["daily-strategy", "news-sources"])
def test_unknown_symbol_is_404(client, ep):
    r = client.get(f"/api/v1/{ep}?symbol=nope")
    assert r.status_code == 404 and "NOPEUSDT" in r.get_json()["error"]


@pytest.mark.parametrize("ep", SYMBOL_ENDPOINTS + ["daily-strategy"])
@pytest.mark.parametrize("exc", [requests.ConnectionError(), RuntimeError("bad status")])
def test_wallex_failure_is_502(client, monkeypatch, ep, exc):
    def fail(*a, **k):
        raise exc
    monkeypatch.setattr(wc, "get_candles", fail)
    assert client.get(f"/api/v1/{ep}?symbol=btc").status_code == 502


# --- analyze ----------------------------------------------------------------

def test_analyze_ok_normalizes_symbol_and_adds_name(client):
    d = client.get("/api/v1/analyze?symbol=btc").get_json()
    assert d["symbol"] == "BTCUSDT" and d["name"] == "بیت‌کوین"
    assert d["verdict"] == "bullish"


def test_analyze_passes_resolution_to_wallex(client, monkeypatch):
    seen = []
    monkeypatch.setattr(wc, "get_candles",
                        lambda sym, res, count: seen.append((sym, res, count)) or make_candles(400))
    client.get("/api/v1/analyze?symbol=eth&resolution=240")
    assert seen == [("ETHUSDT", "240", 400)]


@pytest.mark.parametrize("qs", ["tenkan=abc", "tenkan=1", "tenkan=30&kijun=20", "senkou_b=9999"])
def test_analyze_invalid_ichimoku_params_is_422(client, qs):
    r = client.get(f"/api/v1/analyze?symbol=btc&{qs}")
    assert r.status_code == 422 and "error" in r.get_json()


def test_analyze_with_too_few_candles_is_422(client, monkeypatch):
    monkeypatch.setattr(wc, "get_candles", lambda *a, **k: make_candles(10))
    assert client.get("/api/v1/analyze?symbol=btc").status_code == 422


# --- candle-based views -----------------------------------------------------

def test_patterns_returns_recent_candles_and_pattern_positions(client):
    d = client.get("/api/v1/patterns?symbol=btc").get_json()
    assert d["symbol"] == "BTCUSDT" and len(d["candles"]) == 60
    assert d["price"] == d["candles"][-1]["c"]
    for p in d["patterns"]:
        assert 0 <= p["x"] < 60 and p["days_ago"] >= 0


def test_forecast_has_one_band_per_day_and_future_timestamps(client, monkeypatch):
    monkeypatch.setattr(wc, "get_candles", lambda *a, **k: make_candles(170, lambda i: 100 + (i % 7)))
    d = client.get("/api/v1/forecast?symbol=btc").get_json()
    last_t = d["history"]["t"][-1]
    assert [b["day"] for b in d["bands"]] == list(range(1, len(d["bands"]) + 1))
    assert all(b["t"] == last_t + 86400 * b["day"] for b in d["bands"])
    assert len(d["history"]["t"]) == len(d["history"]["close"]) == 60
    assert "calibration" in d


def test_lines_returns_trimmed_candles(client, monkeypatch):
    monkeypatch.setattr(wc, "get_candles",
                        lambda *a, **k: make_candles(170, lambda i: 100 + 10 * ((i // 5) % 2) + i * 0.1))
    d = client.get("/api/v1/lines?symbol=btc").get_json()
    assert len(d["candles"]) == 120
    assert set(d["candles"][0]) == {"t", "o", "h", "l", "c"}
    assert isinstance(d["lines"], list)


def test_price_action_returns_candles_without_volume(client, monkeypatch):
    monkeypatch.setattr(wc, "get_candles",
                        lambda *a, **k: make_candles(170, lambda i: 100 + 10 * ((i // 5) % 2)))
    d = client.get("/api/v1/price-action?symbol=btc").get_json()
    assert d["symbol"] == "BTCUSDT" and d["candles"]
    assert all("v" not in c for c in d["candles"])


def test_daily_strategy_includes_backtest_summary(client, monkeypatch):
    monkeypatch.setattr(wc, "get_candles", lambda *a, **k: make_candles(400))
    d = client.get("/api/v1/daily-strategy?symbol=btc").get_json()
    assert set(d["backtest"]) == {"n", "win_pct", "total_pct", "max_dd_pct", "buy_hold_pct"}
    assert d["symbol"] == "BTCUSDT"


def test_daily_strategy_requires_symbol(client):
    assert client.get("/api/v1/daily-strategy").status_code == 400


# --- news -------------------------------------------------------------------

def test_analyze_news_combines_news_with_ichimoku(client, monkeypatch):
    seen = {}

    def fake_fetch(name, base, limit, sources, feeds):
        seen.update(name=name, base=base, limit=limit, sources=sources, feeds=feeds)
        return [{"title": "Bitcoin surges to record high", "source": "x", "link": "u", "sentiment": 1}], []

    monkeypatch.setattr(nr, "fetch_news", fake_fetch)
    d = client.get("/api/v1/analyze-news?symbol=btc&news_count=500&sources=a, b&feeds=https://f.com/rss").get_json()

    assert seen == {"name": "Bitcoin", "base": "BTC", "limit": 50, "sources": ["a", "b"],
                    "feeds": ["https://f.com/rss"]}
    assert d["news"]["count"] == 50 and d["news"]["error"] is None
    assert d["ichimoku_verdict"] == d["verdict"]
    assert "final" in d


def test_analyze_news_bad_count_falls_back_to_default(client, monkeypatch):
    monkeypatch.setattr(nr, "fetch_news", lambda *a, **k: ([], []))
    d = client.get("/api/v1/analyze-news?symbol=btc&news_count=abc").get_json()
    assert d["news"]["count"] == 15


def test_analyze_news_reports_feed_errors_but_still_answers(client, monkeypatch):
    monkeypatch.setattr(nr, "fetch_news", lambda *a, **k: ([], ["منبع خراب است."]))
    r = client.get("/api/v1/analyze-news?symbol=btc")
    d = r.get_json()
    assert r.status_code == 200
    assert "منبع خراب است." in d["news"]["error"] and "ایچیموکو" in d["news"]["error"]


def test_news_sources_ok_and_failure(client, monkeypatch):
    monkeypatch.setattr(nr, "available_sources", lambda *a, **k: ([{"id": "g"}], []))
    assert client.get("/api/v1/news-sources?symbol=btc").get_json() == [{"id": "g"}]

    def down(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(nr, "available_sources", down)
    assert client.get("/api/v1/news-sources?symbol=btc").status_code == 502


def test_news_sources_requires_symbol(client):
    assert client.get("/api/v1/news-sources").status_code == 400


# --- upside / downside screens ---------------------------------------------

@pytest.fixture
def screen(monkeypatch):
    calls = []

    def fake(markets, drift, days, strict, direction, hours=None):
        calls.append(dict(drift=drift, days=days, hours=hours, strict=strict, direction=direction))
        return [{"symbol": f"C{i}USDT"} for i in range(30)], 5, []

    monkeypatch.setattr(wc, "get_markets", lambda: {})
    monkeypatch.setattr(sc, "upside_screen", fake)
    return calls


@pytest.mark.parametrize("ep,direction", [("upside", "up"), ("downside", "down")])
def test_screen_passes_direction_and_defaults(client, screen, ep, direction):
    d = client.get(f"/api/v1/{ep}").get_json()
    assert screen == [dict(drift="none", days=7, hours=None, strict=True, direction=direction)]
    assert d["total"] == 30 and d["screened"] == 35 and len(d["rows"]) == 20
    assert d["horizons"] == [1, 3, 7, 14]
    assert d["intraday_horizons"] == [1, 4, 6, 12]
    assert d["days"] == 7 and d["hours"] is None and d["unit"] == "day"


@pytest.mark.parametrize("ep,direction", [("upside", "up"), ("downside", "down")])
@pytest.mark.parametrize("hours", [1, 4, 6, 12])
def test_screen_accepts_hour_horizons(client, screen, ep, direction, hours):
    d = client.get(f"/api/v1/{ep}?hours={hours}").get_json()
    assert screen == [dict(drift="none", days=None, hours=hours, strict=True, direction=direction)]
    assert d["days"] is None and d["hours"] == hours and d["unit"] == "hour"


def test_screen_limit_is_clamped(client, screen):
    assert len(client.get("/api/v1/upside?limit=1000").get_json()["rows"]) == 30
    assert len(client.get("/api/v1/upside?limit=0").get_json()["rows"]) == 1


def test_screen_filter_any_is_not_strict(client, screen):
    client.get("/api/v1/upside?filter=any")
    assert screen[0]["strict"] is False


@pytest.mark.parametrize("qs", ["drift=up", "filter=weird", "days=2", "days=abc", "limit=abc",
                                "hours=5", "hours=abc", "hours=24"])
def test_screen_bad_params_are_400(client, screen, qs):
    assert client.get(f"/api/v1/upside?{qs}").status_code == 400
    assert screen == []


def test_screen_is_cached_per_settings(client, screen):
    client.get("/api/v1/upside?days=7")
    client.get("/api/v1/upside?days=7&limit=5")
    assert len(screen) == 1
    client.get("/api/v1/upside?days=3")
    assert len(screen) == 2
    client.get("/api/v1/upside?hours=1")
    assert len(screen) == 3
    client.get("/api/v1/upside?hours=1")
    assert len(screen) == 3
    client.get("/api/v1/upside?hours=12")
    assert len(screen) == 4
    client.get("/api/v1/upside?hours=4")
    client.get("/api/v1/upside?days=1")
    assert len(screen) == 6


def test_screen_cache_expires_after_five_minutes(client, screen, monkeypatch):
    client.get("/api/v1/upside")
    clock.advance(301)
    client.get("/api/v1/upside")
    assert len(screen) == 2


def test_upside_and_downside_use_separate_caches(client, screen):
    client.get("/api/v1/upside")
    client.get("/api/v1/downside")
    assert [c["direction"] for c in screen] == ["up", "down"]


def test_screen_wallex_failure_is_502(client, monkeypatch):
    def down():
        raise requests.ConnectionError()
    monkeypatch.setattr(wc, "get_markets", down)
    assert client.get("/api/v1/upside").status_code == 502


# --- portfolio ---------------------------------------------------------------

@pytest.fixture
def portfolio(monkeypatch):
    calls = {"screen": 0, "build": []}
    markets = {"USDTTMN": {"stats": {"lastPrice": "100000"}, "quoteAsset": "TMN"},
               "BTCUSDT": {"quoteAsset": "USDT", "minNotional": "5", "minQty": "0.0001", "stepSize": "0.0001"}}

    def fake_screen(m, drift, days, strict, hours=None):
        calls["screen"] += 1
        calls.setdefault("screen_args", []).append((drift, days, hours, strict))
        return [{"symbol": "BTCUSDT"}], 2, []

    def fake_build(rows, amount, currency, rate, mkt, days, hours=None):
        calls["build"].append((amount, currency, rate, sorted(mkt), days, hours))
        return {"portfolios": [], "days": days, "hours": hours}

    monkeypatch.setattr(wc, "get_markets", lambda: markets)
    monkeypatch.setattr(sc, "upside_screen", fake_screen)
    monkeypatch.setattr(sc, "build_portfolios", fake_build)
    return calls


def test_portfolio_ok_converts_rate_and_keeps_only_usdt_markets(client, portfolio):
    r = client.get("/api/v1/portfolio?amount=1000000&currency=toman")
    d = r.get_json()
    assert r.status_code == 200
    assert portfolio["build"] == [("1000000", "TMN", 100000.0, ["BTCUSDT"], 7, None)]
    assert d["total"] == 1 and d["screened"] == 3 and d["drift"] == "none"
    assert d["horizons"] == [1, 3, 7, 14] and d["intraday_horizons"] == [1, 4, 6, 12]


@pytest.mark.parametrize("hours", [1, 4, 6, 12])
def test_portfolio_accepts_hour_horizons(client, portfolio, hours):
    r = client.get(f"/api/v1/portfolio?amount=100&currency=usdt&hours={hours}")
    d = r.get_json()
    assert r.status_code == 200
    assert portfolio["screen_args"] == [("none", None, hours, False)]
    assert portfolio["build"] == [("100", "USDT", 100000.0, ["BTCUSDT"], None, hours)]
    assert d["hours"] == hours and d["days"] is None


def test_portfolio_currency_aliases(client, portfolio):
    client.get("/api/v1/portfolio?amount=100&currency=usd")
    assert portfolio["build"][0][1] == "USDT"


@pytest.mark.parametrize("qs,status", [
    ("amount=100&currency=eur", 400),
    ("amount=100&drift=up", 400),
    ("amount=100&days=abc", 400),
    ("amount=100&days=5", 400),
    ("amount=100&hours=5", 400),
    ("amount=100&hours=abc", 400),
    ("amount=", 422),
    ("amount=abc", 422),
    ("amount=-5&currency=usdt", 422),
    ("amount=0&currency=usdt", 422),
])
def test_portfolio_validation_runs_before_the_slow_screen(client, portfolio, qs, status):
    assert client.get(f"/api/v1/portfolio?{qs}").status_code == status
    assert portfolio["screen"] == 0


def test_portfolio_screen_is_cached_but_budget_is_not(client, portfolio):
    client.get("/api/v1/portfolio?amount=100&currency=usdt")
    client.get("/api/v1/portfolio?amount=200&currency=usdt")
    assert portfolio["screen"] == 1
    assert [b[0] for b in portfolio["build"]] == ["100", "200"]
    client.get("/api/v1/portfolio?amount=200&currency=usdt&days=3")
    assert portfolio["screen"] == 2


def test_portfolio_direction_validation_and_cache_isolation(client, monkeypatch):
    calls = []
    monkeypatch.setattr(wc, "get_markets", lambda: {})

    def fake_screen(markets, **kwargs):
        calls.append(kwargs.get("direction", "up"))
        return [], 1, 2

    monkeypatch.setattr(sc, "upside_screen", fake_screen)
    assert client.get("/api/v1/portfolio?amount=100&currency=USDT&direction=invalid").status_code == 400
    assert calls == []
    for direction in ("long", "short", "both", "both"):
        response = client.get(f"/api/v1/portfolio?amount=100&currency=USDT&direction={direction}")
        assert response.status_code == 200
        data = response.get_json()
        assert data["direction"] == direction
        assert data["errors"] == (4 if direction == "both" else 2)
    assert calls == ["up", "down", "up", "down"]


@pytest.mark.parametrize("direction,expected", [
    ("long", ["up"]), ("short", ["down"]), ("both", ["up", "down"]),
])
def test_portfolio_one_hour_respects_direction_and_cache(client, monkeypatch, direction, expected):
    calls = []
    monkeypatch.setattr(wc, "get_markets", lambda: {})

    def fake_screen(markets, **kwargs):
        calls.append((kwargs.get("direction", "up"), kwargs["hours"], kwargs["days"]))
        return [], 0, 0

    monkeypatch.setattr(sc, "upside_screen", fake_screen)
    for _ in range(2):
        response = client.get(f"/api/v1/portfolio?amount=100&currency=USDT&hours=1&direction={direction}")
        assert response.status_code == 200
        assert response.get_json()["hours"] == 1
        assert response.get_json()["days"] is None
    assert calls == [(d, 1, None) for d in expected]


def test_portfolio_both_returns_long_and_short_with_one_budget(client, monkeypatch):
    monkeypatch.setattr(wc, "get_markets", lambda: {})

    def fake_screen(markets, **kwargs):
        down = kwargs.get("direction") == "down"
        base = "ETH" if down else "BTC"
        item = {"symbol": base + "USDT", "base": base, "fa": "", "price": 10,
                "potential": 1, "hist_pct": 60, "hist_n": 20, "rsi": 50, "pa_bias": "neutral",
                "expected_pct": -5 if down else 5, "upside_p90_pct": 10, "downside_p10_pct": -10}
        return [item], 0, 0

    monkeypatch.setattr(sc, "upside_screen", fake_screen)
    data = client.get("/api/v1/portfolio?amount=100&currency=USDT&direction=both").get_json()
    p = data["portfolios"]["aggressive"]
    assert {x["direction"] for x in p["positions"]} == {"long", "short"}
    assert sum(x["amount_usdt"] for x in p["positions"]) + p["reserve_usdt"] == pytest.approx(100)


def test_portfolio_build_value_error_is_422(client, portfolio, monkeypatch):
    def bad(*a, **k):
        raise ValueError("بودجه کافی نیست.")
    monkeypatch.setattr(sc, "build_portfolios", bad)
    r = client.get("/api/v1/portfolio?amount=1&currency=usdt")
    assert r.status_code == 422 and r.get_json()["error"] == "بودجه کافی نیست."


def test_portfolio_wallex_failure_is_502(client, monkeypatch):
    def down():
        raise requests.ConnectionError()
    monkeypatch.setattr(wc, "get_markets", down)
    assert client.get("/api/v1/portfolio?amount=100&currency=usdt").status_code == 502


def test_advice_endpoint_returns_reasons_and_name(client):
    d = client.get("/api/v1/advice?symbol=btc").get_json()
    assert d["symbol"] == "BTCUSDT" and d["name"] == "بیت‌کوین"
    assert {r["method"] for r in d["reasons"]} == {"ichimoku", "price_action", "fibonacci", "patterns", "rsi"}
    assert d["direction"] in ("up", "down", None)


def test_advice_unknown_symbol_is_404(client):
    assert client.get("/api/v1/advice?symbol=zzz").status_code == 404


def test_macro_returns_dollar_and_gold_with_four_horizons(client, monkeypatch):
    mr.reset_cache()
    pool = [{"title": f"Headline {c} {i}", "source": "X", "ts": i, "link": "", "sentiment": 1, "category": c}
            for c in ("market", "region", "domestic") for i in range(3)]
    monkeypatch.setattr(mr, "fetch_macro_pool", lambda **k: (pool, []))
    d = client.get("/api/v1/macro").get_json()
    assert [a["key"] for a in d["assets"]] == ["dollar", "gold_usd", "gold_tmn"]
    assert all(len(a["horizons"]) == 7 and a["news"]["label"] == "positive" for a in d["assets"])
    assert [h["hours"] for h in d["assets"][0]["horizons"][:3]] == [4, 6, 12]
    assert len(d["headlines"]) == 9 and set(d["categories"]) == {"market", "region", "domestic", "fa"}


def test_macro_wallex_down_is_502(client, monkeypatch):
    mr.reset_cache()
    monkeypatch.setattr(mr, "fetch_macro_pool", lambda **k: ([], []))
    def boom(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(wc, "get_candles", boom)
    assert client.get("/api/v1/macro").status_code == 502


def test_macro_incomplete_news_is_cached_briefly(client, monkeypatch):
    mr.reset_cache()
    monkeypatch.setattr(mr, "fetch_macro_pool", lambda **k: ([], ["دریافت اخبار گوگل ناموفق بود."]))
    assert client.get("/api/v1/macro").status_code == 200
    assert mr._macro_cache.remaining("macro") <= mr.INCOMPLETE_TTL  # about a minute, not ten


def test_macro_refresh_rechecks_news_but_respects_cooldown(client, monkeypatch):
    mr.reset_cache()
    calls = []

    def pool(**k):
        calls.append(1)
        return [], []
    monkeypatch.setattr(mr, "fetch_macro_pool", pool)
    client.get("/api/v1/macro")
    client.get("/api/v1/macro")                      # cached: no new fetch
    assert len(calls) == 1
    client.get("/api/v1/macro?refresh=1")            # inside the cooldown: still cached
    assert len(calls) == 1
    clock.advance(mr.MACRO_REFRESH_COOLDOWN + 1)
    mr.macro_news._cache[("k",)] = (clock(), [])
    client.get("/api/v1/macro?refresh=1")            # after the cooldown: news re-read, cache emptied
    assert len(calls) == 2 and ("k",) not in mr.macro_news._cache


def test_macro_each_horizon_has_entry_target_and_stop(client, monkeypatch):
    mr.reset_cache()
    monkeypatch.setattr(mr, "fetch_macro_pool", lambda **k: ([], []))
    d = client.get("/api/v1/macro").get_json()
    for a in d["assets"]:
        for h in a["horizons"]:
            p = h["plan"]
            assert p["entry"] > 0 and p["stop"] > 0 and p["direction"] in ("up", "down")
            assert (p["stop"] < p["entry"]) if p["direction"] == "up" else (p["stop"] > p["entry"])
