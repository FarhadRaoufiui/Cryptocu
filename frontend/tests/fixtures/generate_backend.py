"""Generate offline browser-contract fixtures using the real Flask routes.

Run from the repository root with the project Python environment:
    python frontend/tests/fixtures/generate_backend.py
No network requests are made. Candles, market metadata, and news are synthetic;
the route handlers and their analysis/portfolio algorithms are the actual ones.
"""
import json
import math
from pathlib import Path
from unittest.mock import patch

from wallex_bot.app import create_app
from wallex_bot import upside, wallex_client
from wallex_bot.web import coin, common, macro_routes, news_routes, screens


def candles(falling=False):
    out = []
    for i in range(400):
        price = (200 - i * 0.15 if falling else 100 + i * 0.15) + math.sin(i / 4) * 3
        out.append({"t": i * 86400, "o": price - 0.4, "h": price + 1, "l": price - 1,
                    "c": price, "v": 5})
    return out


symbols = {"BTCUSDT": {"base": "BTC", "quote": "USDT", "fa": "بیت‌کوین", "en": "Bitcoin"}}
markets = {"BTCUSDT": {"baseAsset": "BTC", "quoteAsset": "USDT",
                       "minNotional": 1, "minQty": 0.001, "stepSize": 3}}
up = upside.screen_one("BTCUSDT", "BTC", "بیت‌کوین", candles(), strict=False)
down = upside.screen_one("BTCUSDT", "BTC", "بیت‌کوین", candles(True), strict=False, direction="down")
if not up or not down:
    raise RuntimeError("Synthetic data no longer produces both screen directions")


def fake_screen(_markets, **kwargs):
    return ([down if kwargs.get("direction") == "down" else up], 0, 0)


paths = {
    "ich": "/api/v1/analyze?symbol=BTCUSDT",
    "news": "/api/v1/analyze-news?symbol=BTCUSDT",
    "pat": "/api/v1/patterns?symbol=BTCUSDT",
    "fc": "/api/v1/forecast?symbol=BTCUSDT",
    "tl": "/api/v1/lines?symbol=BTCUSDT",
    "pa": "/api/v1/price-action?symbol=BTCUSDT",
    "adv": "/api/v1/advice?symbol=BTCUSDT",
    "upside": "/api/v1/upside?filter=any",
    "downside": "/api/v1/downside?filter=any",
    "portfolio_no_rate": "/api/v1/portfolio?amount=1000&currency=USDT&filter=any",
    "macro": "/api/v1/macro",
}

common.symbols_cache.clear()
screens._screen_caches["up"].clear()
screens._screen_caches["down"].clear()
screens._portfolio_cache.clear()
macro_routes._macro_cache.clear()
with patch.object(wallex_client, "get_symbols", return_value=symbols), \
     patch.object(wallex_client, "get_candles", side_effect=lambda *args, **kwargs: candles()), \
     patch.object(wallex_client, "get_markets", return_value=markets), \
     patch.object(screens, "upside_screen", side_effect=fake_screen), \
     patch.object(news_routes, "fetch_news", return_value=([], [])), \
     patch.object(macro_routes, "fetch_macro_pool", return_value=([], [])), \
     patch.object(coin, "fetch_iranian_market_news", return_value=([], [])):
    client = create_app().test_client()
    fixtures = {}
    for name, path in paths.items():
        response = client.get(path)
        if response.status_code != 200:
            raise RuntimeError(f"{path}: {response.status_code}: {response.get_data(as_text=True)}")
        fixtures[name] = response.get_json()

destination = Path(__file__).with_name("backend.json")
destination.write_text(json.dumps(fixtures, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
print(f"wrote {destination}")
