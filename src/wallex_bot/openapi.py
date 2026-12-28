"""OpenAPI 3.1 description of the HTTP API, rendered by Scalar at /docs."""

_SYMBOL = {"name": "symbol", "in": "query", "required": True,
           "description": "Coin or market symbol; `btc` becomes `BTCUSDT`.",
           "schema": {"type": "string", "examples": ["btc", "ETHUSDT"]}}
_RESOLUTION = {"name": "resolution", "in": "query", "required": False,
               "description": "Candle timeframe.",
               "schema": {"type": "string", "default": "1D",
                           "enum": ["10", "1", "15", "60", "240", "480", "720", "1D", "2D", "3D"]}}


def _ichimoku(name, lo, hi, default):
    return {"name": name, "in": "query", "required": False,
            "description": f"Ichimoku period `{name}` (must satisfy tenkan < kijun < senkou_b).",
            "schema": {"type": "integer", "minimum": lo, "maximum": hi, "default": default}}


_ICHIMOKU = [_ichimoku("tenkan", 2, 100, 9), _ichimoku("kijun", 3, 150, 26),
             _ichimoku("senkou_b", 4, 200, 52), _ichimoku("shift", 1, 100, 26)]

_DAYS = {"name": "days", "in": "query", "required": False, "description": "Horizon in days.",
         "schema": {"type": "integer", "enum": [1, 3, 7, 14], "default": 7}}
_HOURS = {"name": "hours", "in": "query", "required": False,
          "description": "Horizon in hours, from hourly candles (takes precedence over `days`).",
          "schema": {"type": "integer", "enum": [1, 4, 6, 12]}}
_DRIFT = {"name": "drift", "in": "query", "required": False,
          "description": "Forecast basis: `trend` keeps the recent drift, `none` assumes zero drift.",
          "schema": {"type": "string", "enum": ["trend", "none"], "default": "none"}}


def _err(desc):
    return {"description": desc,
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}}}


_ERRORS = {
    "400": _err("Bad parameter."),
    "404": _err("Unknown symbol."),
    "422": _err("Bad data or value."),
    "502": _err("Wallex unreachable."),
}


def _get(tag, summary, params, description="", errors=("400", "404", "422", "502")):
    return {"get": {
        "tags": [tag], "summary": summary, "description": description, "parameters": params,
        "responses": {"200": {"description": "OK",
                              "content": {"application/json": {"schema": {"type": "object"}}}},
                      **{k: {"$ref": f"#/components/responses/E{k}"} for k in errors}}}}


_SCREEN_PARAMS = [_DAYS, _HOURS, _DRIFT,
                  {"name": "filter", "in": "query", "description": "`strict` requires a measured edge; `any` keeps every directional coin.",
                   "schema": {"type": "string", "enum": ["strict", "any"], "default": "strict"}},
                  {"name": "limit", "in": "query", "description": "Rows to return.",
                   "schema": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}}]

SPEC = {
    "openapi": "3.1.0",
    "info": {
        "title": "Wallex Bot API",
        "version": "0.1.0",
        "description": ("Analysis and screening of crypto markets on Wallex, using only Wallex's public API. "
                        "Output is statistical / technical-analysis signals, not financial advice. "
                        "Error messages are in Persian."),
    },
    "servers": [{"url": "http://127.0.0.1:5000", "description": "Local"}],
    "tags": [{"name": "Market"}, {"name": "Screens"}, {"name": "Analysis"}, {"name": "News"}],
    "paths": {
        "/api/v1/symbols": _get("Market", "List USDT symbols", [], errors=()),
        "/api/v1/analyze": _get("Analysis", "Ichimoku verdict for one coin",
                                [_SYMBOL, _RESOLUTION, *_ICHIMOKU],
                                "Bullish / bearish / neutral verdict with a calibrated historical hit rate."),
        "/api/v1/upside": _get("Screens", "Coins likely to rise", _SCREEN_PARAMS,
                               "Screens every USDT market. The first uncached call takes ~15 s; results are cached 5 minutes.",
                               ("400", "502")),
        "/api/v1/downside": _get("Screens", "Coins likely to fall", _SCREEN_PARAMS,
                                 "Mirror of `/api/v1/upside`.", ("400", "502")),
        "/api/v1/portfolio": _get("Screens", "Buy portfolios for a budget", [
            {"name": "amount", "in": "query", "required": True, "description": "Budget.", "schema": {"type": "number"}},
            {"name": "currency", "in": "query", "description": "`TMN` (Toman) or `USDT`.",
             "schema": {"type": "string", "enum": ["TMN", "USDT"], "default": "TMN"}},
            _DAYS, _HOURS, _DRIFT],
            "Aggressive, balanced and low-risk portfolios sized to each market's stepSize, minNotional and minQty.",
            ("400", "422", "502")),
        "/api/v1/macro": _get("Screens", "Dollar and gold outlook (1, 3, 6, 12 months)", [],
                              "USDT/TMN, PAXG/USDT and PAXG/TMN: trend, RSI, volatility band and news sentiment "
                              "per horizon. Cached 10 minutes.", ("422", "502")),
        "/api/v1/daily-strategy": _get("Analysis", "EMA200 / ADX / Donchian daily strategy", [_SYMBOL],
                                       "Daily timeframe only; includes a backtest summary."),
        "/api/v1/patterns": _get("Analysis", "Candlestick patterns", [_SYMBOL, _RESOLUTION],
                                 errors=("400", "404", "502")),
        "/api/v1/forecast": _get("Analysis", "Bootstrap 7-day price bands", [_SYMBOL, _RESOLUTION],
                                 errors=("400", "404", "502")),
        "/api/v1/lines": _get("Analysis", "Trendlines and channels", [_SYMBOL, _RESOLUTION],
                              errors=("400", "404", "502")),
        "/api/v1/price-action": _get("Analysis", "Structure, levels and liquidity sweeps",
                                     [_SYMBOL, _RESOLUTION]),
        "/api/v1/analyze-news": _get("News", "Ichimoku verdict combined with news sentiment", [
            _SYMBOL, _RESOLUTION, *_ICHIMOKU,
            {"name": "news_count", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 50, "default": 15}},
            {"name": "sources", "in": "query", "description": "Comma-separated outlet names.", "schema": {"type": "string"}},
            {"name": "feeds", "in": "query", "description": "Up to 3 extra http(s) RSS links, comma or newline separated.",
             "schema": {"type": "string"}}]),
        "/api/v1/news-sources": _get("News", "Outlets in recent news for a coin", [
            _SYMBOL,
            {"name": "feeds", "in": "query", "description": "Up to 3 extra http(s) RSS links.", "schema": {"type": "string"}}],
            errors=("400", "404", "502")),
    },
    "components": {
        "schemas": {"Error": {"type": "object", "required": ["error"],
                              "properties": {"error": {"type": "string", "description": "Persian message."}}}},
        "responses": {k: v for k, v in
                      ((f"E{code}", body) for code, body in _ERRORS.items())},
    },
}
