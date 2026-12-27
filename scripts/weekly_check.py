"""Honest back-test of the screens: pretend it is N days ago, run the app's own
prediction code on candles cut at that point, then compare with today's prices.

Run:  python scripts/weekly_check.py [back_days=7] [out.json]
"""
import json
import statistics as st
import sys
from concurrent.futures import ThreadPoolExecutor

from wallex_bot.upside import screen_one
from wallex_bot.wallex_client import get_candles, get_markets

BACK = int(sys.argv[1]) if len(sys.argv) > 1 else 7
OUT = sys.argv[2] if len(sys.argv) > 2 else "results/weekly_check_result.json"


def main():
    markets = get_markets()
    coins = [(s, m.get("baseAsset", ""), m.get("faBaseAsset", ""))
             for s, m in markets.items() if m.get("quoteAsset") == "USDT"]

    def fetch(item):
        try:
            return item, get_candles(item[0], "1D", count=250 + BACK)
        except Exception:
            return item, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        data = list(pool.map(fetch, coins))

    results = {}
    market_moves = []
    for (sym, base, fa), candles in data:
        if not candles or len(candles) < 200 + BACK:
            continue
        past = candles[:len(candles) - BACK]          # what the app would have seen back then
        now_price = candles[-1]["c"]
        then_price = past[-1]["c"]
        actual = 100 * (now_price / then_price - 1)
        market_moves.append(actual)
        for direction in ("up", "down"):
            for strict in (True, False):
                try:
                    r = screen_one(sym, base, fa, past, days=BACK if BACK in (1, 3, 7, 14) else 7,
                                   drift="trend", strict=strict, direction=direction)
                except Exception:
                    r = None
                if not r:
                    continue
                r = dict(r, actual_pct=actual, now_price=now_price)
                results.setdefault(f"{direction}_{'strict' if strict else 'any'}", []).append(r)

    summary = {"n_coins": len(market_moves),
               "market_mean_pct": st.mean(market_moves), "market_median_pct": st.median(market_moves),
               "market_up_share_pct": 100 * sum(m > 0 for m in market_moves) / len(market_moves),
               "groups": {}}
    for k, rows in results.items():
        d = -1 if k.startswith("down") else 1
        hit = [(r["actual_pct"] * d) > 0 for r in rows]
        inband = [r["downside_p10_pct"] <= r["actual_pct"] <= r["upside_p90_pct"] for r in rows]
        err = [abs(r["actual_pct"] - r["expected_pct"]) for r in rows]
        summary["groups"][k] = {
            "n": len(rows), "hit_pct": 100 * sum(hit) / len(rows),
            "mean_actual_pct": st.mean(r["actual_pct"] for r in rows),
            "median_actual_pct": st.median(r["actual_pct"] for r in rows),
            "mean_expected_pct": st.mean(r["expected_pct"] for r in rows),
            "mean_abs_err_pct": st.mean(err),
            "in_p10_p90_pct": 100 * sum(inband) / len(rows),
            "claimed_hist_pct": st.mean(r["hist_pct"] for r in rows),
            "reached_p90_pct": 100 * sum(r["actual_pct"] >= r["upside_p90_pct"] for r in rows) / len(rows),
            "broke_p10_pct": 100 * sum(r["actual_pct"] <= r["downside_p10_pct"] for r in rows) / len(rows),
        }
        # top 10 by the app's own ranking (potential)
        top = sorted(rows, key=lambda r: r["potential"], reverse=True)[:10]
        summary["groups"][k]["top10_hit_pct"] = 100 * sum((r["actual_pct"] * d) > 0 for r in top) / len(top)
        summary["groups"][k]["top10_mean_actual_pct"] = st.mean(r["actual_pct"] for r in top)
        summary["groups"][k]["top10"] = [
            {x: r[x] for x in ("base", "price", "now_price", "expected_pct", "upside_p90_pct",
                               "downside_p10_pct", "hist_pct", "actual_pct")} for r in top]
    for k, rows in results.items():
        d = -1 if k.startswith("down") else 1
        live = [r for r in rows if abs(r["actual_pct"]) > 1e-9]   # coins whose price actually moved
        g = summary["groups"][k]
        g["n_flat"] = len(rows) - len(live)
        if live:
            g["hit_live_pct"] = 100 * sum((r["actual_pct"] * d) > 0 for r in live) / len(live)
            g["mean_actual_live_pct"] = st.mean(r["actual_pct"] for r in live)
            g["median_actual_live_pct"] = st.median(r["actual_pct"] for r in live)
        g["rows"] = [{x: r[x] for x in ("base", "price", "now_price", "expected_pct", "hist_pct",
                                         "actual_pct")} for r in rows]
    live_all = [m for m in market_moves if abs(m) > 1e-9]
    summary["market_live"] = {"n": len(live_all), "mean_pct": st.mean(live_all),
                              "median_pct": st.median(live_all),
                              "up_share_pct": 100 * sum(m > 0 for m in live_all) / len(live_all)}
    json.dump(summary, open(OUT, "w"), ensure_ascii=False, indent=1)
    for k, g in summary["groups"].items():
        print(k, {a: round(b, 2) for a, b in g.items() if isinstance(b, (int, float))})
    print("market", {a: round(b, 2) for a, b in summary["market_live"].items()}, "all:", summary["n_coins"])
    return
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
