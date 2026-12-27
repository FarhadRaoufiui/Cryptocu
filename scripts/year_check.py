"""Rolling back-test: every 7 days over the last ~91 days, run the app's own screen on
candles cut at that date and compare with the price 7 days later.

Run:  python scripts/year_check.py [n_windows=13] [out.json]
"""
import json
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from wallex_bot.upside import screen_one
from wallex_bot.wallex_client import get_candles, get_markets

H = 7
NW = int(sys.argv[1]) if len(sys.argv) > 1 else 13
STEP = int(sys.argv[3]) if len(sys.argv) > 3 else 7
OUT = sys.argv[2] if len(sys.argv) > 2 else "results/multi_window_result.json"


def fetch(item):
    try:
        return item, get_candles(item[0], "1D", count=260 + STEP * NW)
    except Exception:
        return item, None


def work(args):
    """One coin, all windows -> list of (window, direction, strict, row)."""
    (sym, base, fa), candles = args
    out = []
    n = len(candles)
    for w in range(1, NW + 1):
        end = n - STEP * w                      # candles[:end] = what the app saw
        if end < 200 or end - 1 + H >= n:
            continue
        past = candles[:end]
        actual = 100 * (candles[end - 1 + H]["c"] / past[-1]["c"] - 1)
        out.append((w, "mkt", None, {"actual_pct": actual}))
        for direction in ("up", "down"):
            for strict in (True, False):
                try:
                    r = screen_one(sym, base, fa, past, days=H, drift="none", strict=strict, direction=direction)
                except Exception:
                    r = None
                if r:
                    out.append((w, direction, strict, {"base": base, "expected_pct": r["expected_pct"],
                                                       "hist_pct": r["hist_pct"], "potential": r["potential"],
                                                       "p10": r["downside_p10_pct"], "p90": r["upside_p90_pct"],
                                                       "actual_pct": actual}))
    return out


def stats(rows, d):
    live = [r for r in rows if abs(r["actual_pct"]) > 1e-9]
    if not live:
        return None
    return {"n": len(rows), "n_live": len(live),
            "hit_pct": 100 * sum(r["actual_pct"] * d > 0 for r in live) / len(live),
            "claimed_pct": st.mean(r["hist_pct"] for r in live),
            "mean_actual": st.mean(r["actual_pct"] for r in live),
            "mean_expected": st.mean(r["expected_pct"] for r in live),
            "in_band_pct": 100 * sum(r["p10"] <= r["actual_pct"] <= r["p90"] for r in live) / len(live)}


def main():
    markets = get_markets()
    coins = [(s, m.get("baseAsset", ""), m.get("faBaseAsset", ""))
             for s, m in markets.items() if m.get("quoteAsset") == "USDT"]
    with ThreadPoolExecutor(8) as p:
        data = [x for x in p.map(fetch, coins) if x[1] and len(x[1]) > 200 + H]
    print("coins with data:", len(data), flush=True)
    buckets = {}
    with ProcessPoolExecutor() as p:
        for res in p.map(work, data, chunksize=4):
            for w, d, strict, row in res:
                buckets.setdefault((w, d, strict), []).append(row)

    report = {"windows": {}, "pooled": {}}
    for w in range(1, NW + 1):
        mk = [r["actual_pct"] for r in buckets.get((w, "mkt", None), []) if abs(r["actual_pct"]) > 1e-9]
        if not mk:
            continue
        report["windows"][w] = {"market_mean": st.mean(mk), "market_up_pct": 100 * sum(m > 0 for m in mk) / len(mk),
                                "n_mkt": len(mk)}
        for d_name, d in (("up", 1), ("down", -1)):
            for strict in (True, False):
                s = stats(buckets.get((w, d_name, strict), []), d)
                if s:
                    report["windows"][w][f"{d_name}_{'strict' if strict else 'any'}"] = s
    for d_name, d in (("up", 1), ("down", -1)):
        for strict in (True, False):
            rows = [r for w in range(1, NW + 1) for r in buckets.get((w, d_name, strict), [])]
            s = stats(rows, d)
            if s:
                # top-10 per window by the app's own ranking
                tops = []
                for w in range(1, NW + 1):
                    tops += sorted(buckets.get((w, d_name, strict), []), key=lambda r: r["potential"], reverse=True)[:10]
                s["top10"] = stats(tops, d)
                # excess vs market of the same window
                ex = [r["actual_pct"] - report["windows"][w]["market_mean"] for w in report["windows"]
                      for r in buckets.get((w, d_name, strict), []) if abs(r["actual_pct"]) > 1e-9]
                s["mean_excess_vs_market"] = st.mean(ex)
                report["pooled"][f"{d_name}_{'strict' if strict else 'any'}"] = s
    json.dump(report, open(OUT, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
