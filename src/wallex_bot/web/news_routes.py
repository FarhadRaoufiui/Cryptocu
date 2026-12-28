"""Ichimoku verdict combined with news sentiment, and the list of available news sources."""
import requests
from flask import Blueprint, jsonify, request

from wallex_bot import wallex_client as wallex
from wallex_bot.news import available_sources, combine, fetch_news, news_summary
from wallex_bot.signal_engine import analyze, parse_params
from wallex_bot.web.common import (MSG_WALLEX_DOWN, UPSTREAM_ERRORS, ApiError, feeds_arg, known_symbols,
                                   symbol_and_resolution, symbol_arg)

bp = Blueprint("news", __name__, url_prefix="/api/v1")


@bp.get("/analyze-news")
def api_analyze_news():
    sym, res = symbol_and_resolution()
    try:
        known = known_symbols(sym)
        params = parse_params(request.args)
        out = analyze(wallex.get_candles(sym, res, count=400), params)
    except ValueError as e:
        raise ApiError(str(e), 422)
    except UPSTREAM_ERRORS:
        raise ApiError(MSG_WALLEX_DOWN, 502)

    info = known[sym]
    try:
        news_count = int(request.args.get("news_count", 15))
    except (TypeError, ValueError):
        news_count = 15
    news_count = max(1, min(50, news_count))
    sources = [s.strip() for s in request.args.get("sources", "").split(",") if s.strip()]
    feeds = feeds_arg()

    items, errors = fetch_news(info["en"] or info["base"], info["base"], limit=news_count,
                               sources=sources, feeds=feeds)
    news_error = " ".join(errors) + (" نتیجه فقط بر پایه‌ی ایچیموکو است." if not items and errors else "") or None
    summary = news_summary(items)
    out["symbol"] = sym
    out["name"] = info["fa"]
    out["news"] = {"items": items, "summary": summary, "error": news_error,
                   "sources": sources, "feeds": feeds, "count": news_count}
    out["ichimoku_verdict"] = out["verdict"]
    out["final"] = combine(out["score"], out["max_score"], summary)
    return jsonify(out)


@bp.get("/news-sources")
def api_news_sources():
    sym = symbol_arg()
    try:
        info = known_symbols(sym)[sym]
        sources, _errors = available_sources(info["en"] or info["base"], info["base"], feeds=feeds_arg())
        return jsonify(sources)
    except requests.RequestException:
        raise ApiError("دریافت فهرست منابع خبری ناموفق بود.", 502)
