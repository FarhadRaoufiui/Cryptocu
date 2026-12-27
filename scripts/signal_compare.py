"""Compare signals for picking coins: Ichimoku score vs momentum, volume, BTC correlation, and a composite.

Setup: 24 windows, every 15 days over ~1 year, 7-day forward return, cross-sectional ranking per window.
Run:  python scripts/signal_compare.py
"""
import os
import pickle
import statistics as st
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

from wallex_bot.signal_engine import analyze
from wallex_bot.wallex_client import get_candles, get_markets

import sys

H, STEP = 7, 15
NW = int(sys.argv[1]) if len(sys.argv) > 1 else 24
CACHE = f"results/signal_cache_{NW}.pkl"


def fetch_all():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    mk = get_markets()
    coins = [(s, m.get("baseAsset", "")) for s, m in mk.items() if m.get("quoteAsset") == "USDT"]

    def f(it):
        try:
            return it[0], get_candles(it[0], "1D", count=260 + STEP * NW)
        except Exception:
            return it[0], None
    with ThreadPoolExecutor(8) as p:
        data = {s: c for s, c in p.map(f, coins) if c and len(c) > 200 + STEP * NW // 2}
    pickle.dump(data, open(CACHE, "wb"))
    return data


def corr(a, b):
    ma, mb = st.mean(a), st.mean(b)
    sa = sum((x - ma) ** 2 for x in a) ** 0.5
    sb = sum((y - mb) ** 2 for y in b) ** 0.5
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa and sb else 0.0


def rets(cl):
    return [cl[i] / cl[i - 1] - 1 for i in range(1, len(cl))]


def features(cl, vol, btc_cl):
    """Features known at the end of cl (no look-ahead)."""
    mom = cl[-1] / cl[-8] - 1
    vr = st.mean(vol[-7:]) / max(1e-12, st.mean(vol[-30:]))
    r, rb = rets(cl[-31:]), rets(btc_cl[-31:])
    c = corr(r, rb) if len(r) == len(rb) and len(r) > 5 else 0.0
    return {"mom7": mom, "volratio": vr, "btccorr": c}


def work(a):
    (sym, cs), btc, = a
    out, n = [], len(cs)
    for w in range(1, NW + 1):
        end = n - STEP * w
        if end < 200 or end - 1 + H >= n:
            continue
        past = cs[:end]
        cl = [c["c"] for c in past]
        vol = [c["v"] for c in past]
        fwd = 100 * (cs[end - 1 + H]["c"] / cl[-1] - 1)
        try:
            ich = analyze(past)["score"]
        except Exception:
            continue
        bcl = [c["c"] for c in btc[:end]] if btc else cl
        f = features(cl, vol, bcl)
        out.append({"w": w, "fwd": fwd, "ich": ich, **f})
    return out


def ic(rows, key):
    """Spearman IC per window, averaged over windows."""
    vals = []
    for w in sorted({r["w"] for r in rows}):
        W = [r for r in rows if r["w"] == w]
        if len(W) < 10:
            continue
        def rank(xs):
            order = sorted(range(len(xs)), key=lambda i: xs[i])
            rk = [0] * len(xs)
            for pos, i in enumerate(order):
                rk[i] = pos
            return rk
        x = rank([r[key] for r in W])
        y = rank([r["fwd"] for r in W])
        vals.append(corr(x, y))
    return vals


def top_excess(rows, key, sign=1):
    """Mean fwd of top quintile (by sign*key) minus window mean, averaged over windows."""
    ex = []
    for w in sorted({r["w"] for r in rows}):
        W = [r for r in rows if r["w"] == w]
        if len(W) < 10:
            continue
        mean = st.mean(r["fwd"] for r in W)
        top = sorted(W, key=lambda r: sign * r[key], reverse=True)[: max(1, len(W) // 5)]
        ex.append(st.mean(r["fwd"] for r in top) - mean)
    return ex


def summarize(name, vals):
    if not vals:
        return f"{name}: no data"
    m = st.mean(vals)
    sd = st.stdev(vals) if len(vals) > 1 else 0
    t = m / (sd / len(vals) ** 0.5) if sd else 0
    return f"{name}: mean={m:+.4f} t={t:+.2f} windows={len(vals)} positive={sum(v > 0 for v in vals)}"


def main():
    data = fetch_all()
    btc = data.get("BTCUSDT")
    items = [((s, c), btc) for s, c in data.items()]
    rows = []
    with ProcessPoolExecutor() as p:
        for r in p.map(work, items, chunksize=4):
            rows += r
    print("coins:", len(data), "observations:", len(rows))

    # composite: z-scores within each window, equal weight
    for w in {r["w"] for r in rows}:
        W = [r for r in rows if r["w"] == w]
        for k in ("ich", "mom7", "volratio", "btccorr"):
            xs = [r[k] for r in W]
            mu, sd = st.mean(xs), (st.pstdev(xs) or 1)
            for r in W:
                r["z_" + k] = (r[k] - mu) / sd
    for r in rows:
        r["composite"] = r["z_ich"] + r["z_mom7"] + r["z_volratio"] + r["z_btccorr"]

    print("\n--- Rank IC (Spearman, per window) and top-quintile excess ---")
    for key in ("ich", "mom7", "volratio", "btccorr", "composite"):
        print(summarize(f"IC {key}", ic(rows, key)))
        print(summarize(f"  top-quintile excess {key}", top_excess(rows, key)))
    print("\n--- Reversal check (bottom quintile by mom7) ---")
    print(summarize("  bottom-quintile excess mom7", top_excess(rows, "mom7", sign=-1)))


if __name__ == "__main__":
    main()
