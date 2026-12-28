"""Does adding the Ichimoku events (chikou clear, TK cross, thick cloud) improve the verdict?

For every day i (no look-ahead) compare the 7-day forward return of the current verdict
with the same verdict split by each event. Also tries an "extended score" where chikou
bull/bear adds +/-1.
Run from the repo root:  python scripts/ichimoku_events_backtest.py [SYMBOL ...]
"""
import sys

from wallex_bot.ichimoku import ichimoku
from wallex_bot.signal_engine import (MIN_CANDLES, chikou_status, ichimoku_events,
                                      score_at, verdict_of)
from wallex_bot.wallex_client import get_candles

H = 7
DEFAULT = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT", "TRXUSDT", "ADAUSDT",
           "LTCUSDT", "LINKUSDT", "AVAXUSDT", "DOTUSDT"]


def collect(symbol):
    cs = get_candles(symbol, "1D", count=1000)
    h, l, cl = [c["h"] for c in cs], [c["l"] for c in cs], [c["c"] for c in cs]
    ich = ichimoku(h, l, cl)
    rows = []
    for i in range(MIN_CANDLES - 1, len(cl) - H):
        score, _ = score_at(ich, cl, i)
        ev = ichimoku_events(ich, cl, i)
        by = {e["type"]: e for e in ev}
        chk = chikou_status(ich, cl, i)
        ext = score + (1 if chk == "bull" else -1 if chk == "bear" else 0)
        rows.append({"v": verdict_of(score), "v2": verdict_of(ext), "chk": chk,
                     "cross": by.get("tk_cross"), "thin": by["cloud_thickness"]["thin"]
                     if "cloud_thickness" in by else None,
                     "fwd": cl[i + H] / cl[i] - 1})
    return rows


def stat(name, rs):
    if not rs:
        return f"  {name:34s} -"
    up = 100 * sum(r["fwd"] > 0 for r in rs) / len(rs)
    avg = 100 * sum(r["fwd"] for r in rs) / len(rs)
    return f"  {name:34s} n={len(rs):5d}  up={up:5.1f}%  avg={avg:+6.2f}%"


def main():
    symbols = [a.upper() for a in sys.argv[1:]] or DEFAULT
    rows = []
    for s in symbols:
        try:
            rows += collect(s)
        except Exception as e:
            print(f"{s}: skipped ({e})")
    print("signals:", len(rows))
    for v in ("bullish", "bearish"):
        base = [r for r in rows if r["v"] == v]
        print(f"\n== verdict {v} ==")
        print(stat("baseline", base))
        for st in ("bull", "bear", "blocked"):
            print(stat(f"chikou={st}", [r for r in base if r["chk"] == st]))
        print(stat("thin cloud", [r for r in base if r["thin"] is True]))
        print(stat("thick cloud", [r for r in base if r["thin"] is False]))
        print(stat("recent TK cross same dir", [r for r in base if r["cross"] and r["cross"]["direction"] == v]))
        print(stat("recent strong TK cross", [r for r in base if r["cross"] and r["cross"]["strength"] == "strong"]))
        print(stat(f"extended-score verdict={v}", [r for r in rows if r["v2"] == v]))
    print("\n== neutral ==")
    print(stat("baseline", [r for r in rows if r["v"] == "neutral"]))
    print(stat("all days", rows))


if __name__ == "__main__":
    main()
