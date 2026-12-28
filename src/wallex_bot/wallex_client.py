"""Minimal client for Wallex public candles API (no API key needed)."""
import time

import requests

BASE_URL = "https://api.wallex.ir"
VALID_RESOLUTIONS = {"10", "1", "15", "60", "240", "480", "720", "1D", "2D", "3D"}
RES_SECONDS = {"10": 10, "1": 60, "15": 900, "60": 3600, "240": 14400, "480": 28800,
                "720": 43200, "1D": 86400, "2D": 172800, "3D": 259200}


def get_markets(timeout=30):
    """Return the raw {symbol: {...}} map from the Wallex markets endpoint (includes stats)."""
    r = requests.get(f"{BASE_URL}/v1/markets", timeout=timeout)
    r.raise_for_status()
    return r.json()["result"]["symbols"]


def get_all_depth(timeout=30):
    """Return public order-book levels for all markets."""
    r = requests.get(f"{BASE_URL}/v2/depth/all", timeout=timeout)
    r.raise_for_status()
    result = r.json()["result"]
    if not isinstance(result, dict):
        raise ValueError("Invalid order book response")
    return result


def get_symbols(timeout=30):
    """Return {symbol: {"base":..., "quote":..., "fa":...}} for all Wallex markets."""
    syms = get_markets(timeout)
    return {k: {"base": v["baseAsset"], "quote": v["quoteAsset"], "fa": v.get("faBaseAsset", ""),
                "en": v.get("enBaseAsset", "")}
            for k, v in syms.items()}


def get_candles(symbol="BTCUSDT", resolution="1D", count=150, timeout=30):
    """Return list of dicts {t,o,h,l,c,v} (floats), oldest first."""
    if resolution not in VALID_RESOLUTIONS:
        raise ValueError(f"resolution must be one of {sorted(VALID_RESOLUTIONS)}")
    now = int(time.time())
    start = now - count * RES_SECONDS[resolution]
    r = requests.get(
        f"{BASE_URL}/v1/udf/history",
        params={"symbol": symbol, "resolution": resolution, "from": start, "to": now},
        headers={"Content-Type": "application/json"},
        timeout=timeout,
    )
    r.raise_for_status()
    d = r.json()
    if d.get("s") != "ok":
        raise RuntimeError(f"Wallex returned status {d.get('s')!r}")
    return [
        {"t": t, "o": float(o), "h": float(h), "l": float(l), "c": float(c), "v": float(v)}
        for t, o, h, l, c, v in zip(d["t"], d["o"], d["h"], d["l"], d["c"], d["v"])
    ]
