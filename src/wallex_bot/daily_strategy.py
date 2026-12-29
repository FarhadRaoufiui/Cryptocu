"""Daily-only trend strategy: EMA200 + ADX filter, Donchian breakout entry,
volume confirmation, ATR stop, Donchian-10 exit, fixed-fraction risk sizing.

All rules use only candles up to the evaluated day (no look-ahead) and are meant
for the 1D timeframe only.
"""
EMA_N = 200
ADX_N = 14
ADX_MIN = 25
ENTRY_N = 20      # Donchian breakout high
EXIT_N = 10       # Donchian exit low
VOL_N = 20
ATR_N = 14
ATR_MULT = 2.5    # stop distance (between 2 and 3 ATR)
RISK = 0.015      # 1.5% of capital risked per trade
MIN_CANDLES = EMA_N + 1


def ema(values, n):
    out, k, prev = [], 2 / (n + 1), None
    for i, v in enumerate(values):
        if i < n - 1:
            out.append(None)
        elif prev is None:
            prev = sum(values[:n]) / n
            out.append(prev)
        else:
            prev = v * k + prev * (1 - k)
            out.append(prev)
    return out


def _wilder(values, n):
    """Wilder smoothing of a list whose first element is None-free from index 1."""
    out = [None] * len(values)
    if len(values) <= n:
        return out
    s = sum(values[1:n + 1])
    out[n] = s
    for i in range(n + 1, len(values)):
        s = s - s / n + values[i]
        out[i] = s
    return out


def atr_adx(h, l, c, n=14):
    """Return (atr, adx) lists (None until defined), Wilder's method."""
    size = len(c)
    tr, pdm, mdm = [0.0] * size, [0.0] * size, [0.0] * size
    for i in range(1, size):
        tr[i] = max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        up, dn = h[i] - h[i - 1], l[i - 1] - l[i]
        pdm[i] = up if up > dn and up > 0 else 0.0
        mdm[i] = dn if dn > up and dn > 0 else 0.0
    str_, sp, sm = _wilder(tr, n), _wilder(pdm, n), _wilder(mdm, n)
    atr = [None if v is None else v / n for v in str_]
    dx = [None] * size
    for i in range(size):
        if str_[i]:
            pdi, mdi = 100 * sp[i] / str_[i], 100 * sm[i] / str_[i]
            dx[i] = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0.0
    adx = [None] * size
    first = 2 * n
    if size > first:
        a = sum(dx[n + 1:first + 1]) / n
        adx[first] = a
        for i in range(first + 1, size):
            a = (a * (n - 1) + dx[i]) / n
            adx[i] = a
    return atr, adx


def _indicators(candles):
    h = [x["h"] for x in candles]
    l = [x["l"] for x in candles]
    c = [x["c"] for x in candles]
    v = [x["v"] for x in candles]
    atr, adx = atr_adx(h, l, c, ADX_N)
    return h, l, c, v, ema(c, EMA_N), atr, adx


def entry_checks(i, h, c, v, e200, adx):
    """Entry conditions on day i. Returns list of (ok, text)."""
    hi = max(h[i - ENTRY_N:i])
    vavg = sum(v[i - VOL_N:i]) / VOL_N
    return [
        (c[i] > e200[i], "قیمت بالای EMA 200 است"),
        (adx[i] > ADX_MIN, f"ADX بالای {ADX_MIN} است (روند قوی)"),
        (c[i] > hi, f"شکست سقف {ENTRY_N} روزه"),
        (v[i] > vavg, f"حجم بالاتر از میانگین {VOL_N} روزه"),
    ]


def position_size(price, stop):
    """Fraction of capital to deploy so a stop-out loses RISK of capital (max 100%)."""
    dist = (price - stop) / price
    return min(1.0, RISK / dist) if dist > 0 else 0.0


def analyze_daily(candles):
    if len(candles) < MIN_CANDLES:
        raise ValueError(f"فقط {len(candles)} کندل روزانه موجود است؛ حداقل {MIN_CANDLES} لازم است.")
    h, l, c, v, e200, atr, adx = _indicators(candles)
    i = len(c) - 1
    checks = entry_checks(i, h, c, v, e200, adx)
    ok = all(x for x, _ in checks)
    stop = c[i] - ATR_MULT * atr[i]
    exit_low = min(l[i - EXIT_N:i])
    if ok:
        signal = "buy"
    elif c[i] < exit_low:
        signal = "exit"
    elif c[i] > e200[i] and adx[i] > ADX_MIN:
        signal = "hold"      # trend is intact but no fresh breakout today
    else:
        signal = "wait"
    return {
        "signal": signal,
        "price": c[i],
        "checks": [{"ok": x, "text": t} for x, t in checks],
        "levels": {"ema200": e200[i], "adx": adx[i], "atr": atr[i],
                   "donchian_high": max(h[i - ENTRY_N:i]), "exit_low": exit_low},
        "stop": stop,
        "risk_pct": RISK * 100,
        "size_pct": 100 * position_size(c[i], stop),
        "chart": {"t": [x["t"] for x in candles[-120:]], "close": c[-120:],
                  "ema200": e200[-120:]},
    }


def backtest(candles, fee=0.002, slippage=0.001):
    """Long-only simulation. Signal on close of day i, fill at close of day i
    (with slippage), stop checked intraday afterwards, Donchian exit on close.
    Returns dict with trades and summary. Equity compounds with RISK sizing."""
    h, l, c, v, e200, atr, adx = _indicators(candles)
    equity, pos, trades = 1.0, None, []
    curve = []
    for i in range(MIN_CANDLES, len(c)):
        if pos:
            reason, px = None, None
            if l[i] <= pos["stop"]:
                reason, px = "stop", min(pos["stop"], candles[i]["o"])
            elif c[i] < min(l[i - EXIT_N:i]):
                reason, px = "exit", c[i]
            if reason:
                px *= 1 - slippage
                ret = (px / pos["entry"] - 1) - 2 * fee
                equity *= 1 + pos["size"] * ret
                trades.append({"entry_t": pos["t"], "exit_t": candles[i]["t"], "ret": ret,
                               "size": pos["size"], "reason": reason})
                pos = None
        if not pos and all(x for x, _ in entry_checks(i, h, c, v, e200, adx)):
            entry = c[i] * (1 + slippage)
            stop = c[i] - ATR_MULT * atr[i]
            size = position_size(entry, stop)
            if size > 0:
                pos = {"entry": entry, "stop": stop, "size": size, "t": candles[i]["t"]}
        # Mark open positions at each day's close.  Use the same hypothetical
        # exit costs as the eventual close so drawdown reflects executable
        # equity, while leaving realized trade and final-equity semantics intact.
        marked = equity
        if pos:
            mark = c[i] * (1 - slippage)
            marked *= 1 + pos["size"] * ((mark / pos["entry"] - 1) - 2 * fee)
        curve.append(marked)
    if pos:  # close the still-open trade at the last close
        px = c[-1] * (1 - slippage)
        ret = (px / pos["entry"] - 1) - 2 * fee
        equity *= 1 + pos["size"] * ret
        trades.append({"entry_t": pos["t"], "exit_t": candles[-1]["t"], "ret": ret,
                       "size": pos["size"], "reason": "open"})
        curve.append(equity)
    n = len(trades)
    wins = [t for t in trades if t["ret"] > 0]
    peak, dd = 1.0, 0.0
    for e in curve:
        peak = max(peak, e)
        dd = max(dd, 1 - e / peak)
    return {"trades": trades, "n": n,
            "win_pct": 100 * len(wins) / n if n else None,
            "total_pct": 100 * (equity - 1),
            "max_dd_pct": 100 * dd,
            "buy_hold_pct": 100 * (c[-1] / c[MIN_CANDLES] - 1) if len(c) > MIN_CANDLES else None}


if __name__ == "__main__":
    import sys
    from wallex_bot.backtest import DEFAULT
    from wallex_bot.wallex_client import get_candles
    for s in [a.upper() for a in sys.argv[1:]] or DEFAULT:
        try:
            r = backtest(get_candles(s, "1D", count=1000))
        except Exception as e:
            print(f"{s}: skipped ({e})")
            continue
        wp = "-" if r["win_pct"] is None else f"{r['win_pct']:.0f}%"
        print(f"{s:9s} trades={r['n']:3d} win={wp:>5s} strategy={r['total_pct']:+7.1f}% "
              f"maxDD={r['max_dd_pct']:.1f}% buy&hold={r['buy_hold_pct']:+7.1f}%")
