"""Backtest candlestick patterns: what happened in the 7 days after each pattern?

Usage: python scripts/pattern_backtest.py [SYMBOL ...]
No look-ahead: detect_at(i) uses only candles <= i; outcome = close[i+7]/close[i]-1.
"""
import sys

from wallex_bot.backtest import DEFAULT, HORIZON
from wallex_bot.candle_patterns import PATTERNS, detect_at
from wallex_bot.wallex_client import get_candles


def collect(symbol):
    cs = get_candles(symbol, "1D", count=1000)
    rows = []  # (key, forward_return)
    base = []
    for i in range(6, len(cs) - HORIZON):
        ret = cs[i + HORIZON]["c"] / cs[i]["c"] - 1
        base.append(ret)
        for key in detect_at(cs, i):
            rows.append((key, ret))
    return rows, base


if __name__ == "__main__":
    symbols = [a.upper() for a in sys.argv[1:]] or DEFAULT
    rows, base = [], []
    for s in symbols:
        try:
            r, b = collect(s)
        except Exception as e:
            print(f"{s}: skipped ({e})")
            continue
        rows += r
        base += b
    up_base = 100 * sum(1 for x in base if x > 0) / len(base)
    avg_base = 100 * sum(base) / len(base)
    print(f"baseline: n={len(base)}  7d up {up_base:.1f}%  avg {avg_base:+.2f}%\n")
    print(f"{'pattern':22s}{'bias':9s}{'n':>5s}{'7d up%':>9s}{'avg 7d%':>10s}{'edge up%':>10s}")
    groups = {"bullish": [], "bearish": []}
    for key, (fa, en, bias) in PATTERNS.items():
        r = [x for k, x in rows if k == key]
        if not r:
            print(f"{en:22s}{bias:9s}{0:5d}")
            continue
        up = 100 * sum(1 for x in r if x > 0) / len(r)
        avg = 100 * sum(r) / len(r)
        # 'edge' = how much better than baseline in the pattern's own direction
        edge = (up - up_base) if bias != "bearish" else (up_base - up)
        print(f"{en:22s}{bias:9s}{len(r):5d}{up:9.1f}{avg:10.2f}{edge:10.1f}")
        if bias in groups:
            groups[bias] += r
    print()
    for b, r in groups.items():
        if r:
            up = 100 * sum(1 for x in r if x > 0) / len(r)
            edge = (up - up_base) if b == "bullish" else (up_base - up)
            print(f"ALL {b:8s} n={len(r):4d}  7d up {up:5.1f}%  avg {100*sum(r)/len(r):+.2f}%  edge {edge:+.1f} pts")
