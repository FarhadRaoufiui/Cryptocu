"""Backtest the Ichimoku daily rule: does the verdict predict the next 7 days?

Usage: python -m wallex_bot.backtest [SYMBOL ...]      (default: a set of liquid USDT markets)
No look-ahead: the verdict at day i uses only candles up to i; the outcome is
close[i+HORIZON] / close[i] - 1.
"""
import sys

from wallex_bot.ichimoku import ichimoku
from wallex_bot.signal_engine import MIN_CANDLES, score_at, verdict_of
from wallex_bot.wallex_client import get_candles

HORIZON = 7
DEFAULT = ["BTCUSDT", "ETHUSDT", "XAUTUSDT", "BNBUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT", "TRXUSDT"]


def run(symbol):
    candles = get_candles(symbol, "1D", count=1000)
    h = [c["h"] for c in candles]
    l = [c["l"] for c in candles]
    cl = [c["c"] for c in candles]
    ich = ichimoku(h, l, cl)
    rows = []  # (verdict, forward_return)
    for i in range(MIN_CANDLES - 1, len(cl) - HORIZON):
        score, _ = score_at(ich, cl, i)
        rows.append((verdict_of(score), cl[i + HORIZON] / cl[i] - 1))
    return len(candles), rows


def summarize(rows):
    out = {}
    for v in ("bullish", "neutral", "bearish"):
        r = [x for k, x in rows if k == v]
        if not r:
            out[v] = None
            continue
        up = sum(1 for x in r if x > 0)
        out[v] = {"n": len(r), "up_pct": 100 * up / len(r), "avg": 100 * sum(r) / len(r)}
    allr = [x for _, x in rows]
    out["all"] = {"n": len(allr), "up_pct": 100 * sum(1 for x in allr if x > 0) / len(allr),
                  "avg": 100 * sum(allr) / len(allr)}
    return out


def line(name, s):
    if not s:
        return f"  {name:8s} -"
    return f"  {name:8s} n={s['n']:4d}  7d up: {s['up_pct']:5.1f}%  avg 7d return: {s['avg']:+6.2f}%"


if __name__ == "__main__":
    symbols = [a.upper() for a in sys.argv[1:]] or DEFAULT
    pooled = []
    for s in symbols:
        try:
            n, rows = run(s)
        except Exception as e:
            print(f"{s}: skipped ({e})")
            continue
        pooled += rows
        print(f"{s}  ({n} candles, {len(rows)} signals)")
        res = summarize(rows)
        for k in ("bullish", "neutral", "bearish", "all"):
            print(line(k, res[k]))
    if pooled:
        print("\nPOOLED (all symbols)")
        res = summarize(pooled)
        for k in ("bullish", "neutral", "bearish", "all"):
            print(line(k, res[k]))
