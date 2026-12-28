"""Helpers shared by every route: errors, query-string parsing and the symbol list."""
import re

import requests
from flask import jsonify, request

from wallex_bot import wallex_client as wallex
from wallex_bot.cache import TTLCache

MSG_WALLEX_DOWN = "دریافت داده از والکس ناموفق بود. دوباره تلاش کنید."
UPSTREAM_ERRORS = (requests.RequestException, RuntimeError)  # Wallex unreachable or bad status

symbols_cache = TTLCache(600)


class ApiError(Exception):
    """An error the client should see: Persian message plus HTTP status."""

    def __init__(self, message, status):
        super().__init__(message)
        self.message, self.status = message, status


def register_errors(app):
    @app.errorhandler(ApiError)
    def _handle_api_error(e):
        return jsonify({"error": e.message}), e.status


def normalize(q):
    q = re.sub(r"[^A-Za-z0-9]", "", q or "").upper()
    if not q:
        return ""
    if q.endswith("USDT") or q.endswith("TMN"):
        return q
    return q + "USDT"


def symbols():
    """All Wallex markets keyed by symbol; cached for 10 minutes."""
    return symbols_cache.get_or_load("all", wallex.get_symbols)


def res_arg():
    r = request.args.get("resolution", "1D")
    return r if r in wallex.VALID_RESOLUTIONS else None


def symbol_arg():
    sym = normalize(request.args.get("symbol", ""))
    if not sym:
        raise ApiError("نماد را وارد کنید.", 400)
    return sym


def symbol_and_resolution():
    """Validated (symbol, resolution) from the query string."""
    if request.args.get("resolution") == "10":
        raise ApiError("والکس کندل ۱۰ ثانیه ارائه نمی‌کند؛ تایم‌فریم ۱ دقیقه یا بالاتر را انتخاب کنید.", 400)
    res = res_arg()
    if res is None:
        raise ApiError("تایم‌فریم نامعتبر است.", 400)
    return symbol_arg(), res


def known_symbols(sym):
    """All Wallex symbols; 404 if `sym` is not one of them."""
    known = symbols()
    if sym not in known:
        raise ApiError(f"نماد «{sym}» در والکس پیدا نشد.", 404)
    return known


def feeds_arg():
    """User RSS links: http(s) only, de-duplicated, at most 3."""
    raw = re.split(r"[,\n]", request.args.get("feeds", ""))
    out = []
    for u in (x.strip() for x in raw):
        if u.startswith(("http://", "https://")) and u not in out:
            out.append(u)
    return out[:3]
