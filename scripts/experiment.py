"""Experiment: which tweaks actually help? Evaluates variants on 13 rolling 7-day windows."""
import os
import pickle
import statistics as st
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from wallex_bot.upside import drift_pct, screen_one
from wallex_bot.wallex_client import get_candles, get_markets

H, NW = 7, 13
CACHE = "results/exp_cache.pkl"


def tradable(past):
    cl = [c["c"] for c in past[-60:]]
    moved = sum(1 for i in range(len(cl) - 30, len(cl)) if cl[i] != cl[i - 1])
    pegged = max(cl) / min(cl) < 1.02
    return moved >= 20 and not pegged


def load():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    mk = get_markets()
    coins = [(s, m.get("baseAsset", ""), m.get("faBaseAsset", "")) for s, m in mk.items() if m.get("quoteAsset") == "USDT"]

    def f(it):
        try:
            return it, get_candles(it[0], "1D", count=260 + H * NW)
        except Exception:
            return it, None
    with ThreadPoolExecutor(8) as p:
        data = [x for x in p.map(f, coins) if x[1] and len(x[1]) > 200 + H]
    pickle.dump(data, open(CACHE, "wb"))
    return data


def work(a):
    (sym, base, fa), cs = a
    out, n = [], len(cs)
    for w in range(1, NW + 1):
        end = n - H * w
        if end < 200 or end - 1 + H >= n:
            continue
        past = cs[:end]
        act = 100 * (cs[end - 1 + H]["c"] / past[-1]["c"] - 1)
        closes = [c["c"] for c in past]
        d = drift_pct(closes, H, 5)
        mom = 100 * (closes[-1] / closes[-8] - 1)
        row = {"w": w, "act": act, "ok": tradable(past), "mom": mom, "d": d, "dir": None}
        out.append(row)
        for direction in ("up", "down"):
            try:
                r = screen_one(sym, base, fa, past, days=H, drift="none", strict=False, direction=direction)
            except Exception:
                r = None
            if r:
                out.append(dict(row, dir=direction, p10=r["downside_p10_pct"], p50=r["expected_pct"],
                                p90=r["upside_p90_pct"], hist=r["hist_pct"], pot=r["potential"], score=r["score"]))
    return out


def main():
    data = load()
    rows = []
    with ProcessPoolExecutor() as p:
        for r in p.map(work, data, chunksize=4):
            rows += r
    mkt = {}
    for r in rows:
        if r["dir"] is None and r["ok"]:
            mkt.setdefault(r["w"], []).append(r["act"])
    mm = {w: st.mean(v) for w, v in mkt.items()}
    print("windows market mean:", {w: round(v, 1) for w, v in sorted(mm.items())})
    sig = [r for r in rows if r["dir"] and r["ok"]]
    print("signals tradable:", len(sig), "of", len([r for r in rows if r["dir"]]))

    for dr in ("up", "down"):
        S = [r for r in sig if r["dir"] == dr]
        s = 1 if dr == "up" else -1
        print(f"\n=== {dr}: n={len(S)}")
        # drift variants: expected = p50 + k*d*H*100 (approx; p50 relative pct)
        for k in (0, 0.25, 0.5, 1.0):
            err = [abs(r["act"] - (r["p50"] + k * r["d"] * H * 100)) for r in S]
            bias = [(r["p50"] + k * r["d"] * H * 100) - r["act"] for r in S]
            print(f" drift k={k}: MAE={st.mean(err):.2f} bias(pred-actual)={st.mean(bias):+.2f}")
        # band width scaling for 80% coverage
        for sc in (1.0, 1.2, 1.4, 1.6):
            cov = [(r["p50"] - (r["p50"] - r["p10"]) * sc) <= r["act"] <= (r["p50"] + (r["p90"] - r["p50"]) * sc) for r in S]
            print(f" band x{sc}: coverage={100 * sum(cov) / len(cov):.1f}%")
        # ranking keys: mean excess vs market for top-quintile per window
        keys = {"hist": lambda r: r["hist"], "potential": lambda r: r["pot"],
                "momentum7d": lambda r: r["mom"] * s, "-momentum7d(reversion)": lambda r: -r["mom"] * s,
                "score": lambda r: abs(r["score"])}
        for name, key in keys.items():
            ex = []
            for w in mm:
                W = sorted([r for r in S if r["w"] == w], key=key, reverse=True)
                top = W[:max(1, len(W) // 5)] if len(W) >= 5 else []
                ex += [(r["act"] - mm[w]) * s for r in top]
            if ex:
                print(f" rank by {name}: top-quintile excess vs market (signed) = {st.mean(ex):+.2f}% (n={len(ex)})")
        allx = [(r["act"] - mm[r["w"]]) * s for r in S if r["w"] in mm]
        print(f" all signals excess (signed): {st.mean(allx):+.2f}%")


if __name__ == "__main__":
    main()
