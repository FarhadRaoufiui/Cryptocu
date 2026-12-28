"""Rolling back-test of /api/v1/advice: for each coin and each past date, run advise() on
candles cut at that date (no look-ahead) and compare with the close H days later.

Reports hit rate for
  * the combined verdict, per direction (up / down) and per agreement count,
  * each method on its own (its vote sign, when |vote| > MIN_VOTE), per direction,
all next to the market baseline (share of coins that rose in the same windows).
Hit rates are only meaningful relative to that baseline, so "edge" = hit - baseline
(for "down" calls the baseline is the share of coins that fell).

Run from the repo root:
    python scripts/advice_backtest.py [n_windows=13] [horizon_days=7] [stride_days=7] [out.json]
Windows with stride < horizon overlap, so samples are correlated: treat small n with care.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from wallex_bot.advice import advise
from wallex_bot.wallex_client import get_candles, get_markets

NW = int(sys.argv[1]) if len(sys.argv) > 1 else 13
H = int(sys.argv[2]) if len(sys.argv) > 2 else 7
STRIDE = int(sys.argv[3]) if len(sys.argv) > 3 else 7
OUT = sys.argv[4] if len(sys.argv) > 4 else "results/advice_backtest.json"
MIN_VOTE = 0.2        # a method "has an opinion" above this, same as consensus.agree
MIN_HISTORY = 200


def fetch(item):
    try:
        return item, get_candles(item[0], "1D", count=260 + STRIDE * NW + H)
    except Exception:
        return item, None


def work(args):
    """One coin, all windows -> list of rows with the verdict, per-method votes and the outcome."""
    (sym, _base), candles = args
    rows = []
    n = len(candles)
    for w in range(NW):
        end = n - H - STRIDE * w                  # candles[:end] = what the app saw
        if end < MIN_HISTORY:
            continue
        past = candles[:end]
        actual = 100 * (candles[end - 1 + H]["c"] / past[-1]["c"] - 1)
        try:
            a = advise(past)
        except Exception:
            continue
        rows.append({"w": w, "sym": sym, "actual": actual, "direction": a["direction"],
                     "agree": a["agree"], "score": a["score"],
                     "votes": {r["method"]: r["vote"] for r in a["reasons"]}})
    return rows


def rate(rows, sign):
    """Hit rate of calls in direction `sign` over rows with a non-zero outcome."""
    live = [r for r in rows if abs(r["actual"]) > 1e-9]
    if not live:
        return None
    hits = sum(r["actual"] * sign > 0 for r in live)
    return {"n": len(live), "hit_pct": round(100 * hits / len(live), 1),
            "mean_actual_pct": round(sum(r["actual"] for r in live) / len(live), 2)}


def with_edge(stat, base_pct):
    if stat:
        stat["baseline_pct"] = round(base_pct, 1)
        stat["edge_pct"] = round(stat["hit_pct"] - base_pct, 1)
    return stat


def main():
    markets = get_markets()
    coins = [(s, m.get("baseAsset", "")) for s, m in markets.items() if m.get("quoteAsset") == "USDT"]
    with ThreadPoolExecutor(8) as p:
        data = [x for x in p.map(fetch, coins) if x[1] and len(x[1]) > MIN_HISTORY + H]
    print("coins with data:", len(data), flush=True)

    rows = []
    with ProcessPoolExecutor() as p:
        for res in p.map(work, data, chunksize=4):
            rows += res
    if not rows:
        sys.exit("no rows: not enough data")

    # baseline per window: how many coins rose / fell that week (so market-wide moves don't look like skill)
    def baseline(subset, sign):
        by_w = {}
        for r in rows:
            if abs(r["actual"]) > 1e-9:
                by_w.setdefault(r["w"], []).append(r["actual"] * sign > 0)
        live = [r for r in subset if abs(r["actual"]) > 1e-9]
        if not live:
            return 0.0
        return 100 * sum(sum(by_w[r["w"]]) / len(by_w[r["w"]]) for r in live) / len(live)

    report = {"settings": {"windows": NW, "horizon_days": H, "stride_days": STRIDE, "min_vote": MIN_VOTE,
                           "rows": len(rows)},
              "combined": {}, "by_agree": {}, "methods": {}}

    for name, sign in (("up", 1), ("down", -1)):
        sub = [r for r in rows if r["direction"] == name]
        report["combined"][name] = with_edge(rate(sub, sign), baseline(sub, sign))
        for k in sorted({r["agree"] for r in sub}):
            s = [r for r in sub if r["agree"] == k]
            report["by_agree"][f"{name}_agree_{k}"] = with_edge(rate(s, sign), baseline(s, sign))
    none = [r for r in rows if r["direction"] is None]
    report["combined"]["neutral"] = rate(none, 1)

    for m in sorted({k for r in rows for k in r["votes"]}):
        report["methods"][m] = {}
        for name, sign in (("up", 1), ("down", -1)):
            sub = [r for r in rows if r["votes"].get(m, 0) * sign > MIN_VOTE]
            report["methods"][m][name] = with_edge(rate(sub, sign), baseline(sub, sign))

    try:
        import os
        os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
        json.dump(report, open(OUT, "w"), ensure_ascii=False, indent=1)
    except OSError as e:
        print("could not write", OUT, e)
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
