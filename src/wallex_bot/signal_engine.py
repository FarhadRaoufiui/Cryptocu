"""Turn Ichimoku values (daily) into a bullish / bearish / neutral outlook."""
from wallex_bot.ichimoku import ichimoku, position_vs_cloud

DEFAULT_PARAMS = {"tenkan": 9, "kijun": 26, "senkou_b": 52, "shift": 26}
# Allowed range of each user-supplied period. The maxima keep senkou_b + shift
# well inside the 400 candles the app fetches.
PARAM_LIMITS = {"tenkan": (2, 100), "kijun": (3, 150), "senkou_b": (4, 200), "shift": (1, 100)}
SHIFT = DEFAULT_PARAMS["shift"]
MIN_CANDLES = DEFAULT_PARAMS["senkou_b"] + SHIFT  # need a full cloud at the latest candle
HORIZON = 7
CLOUD_DIST_MAX = 0.30  # beyond this distance the directional verdict showed no edge
CALIB_PRIOR = 5.0      # pseudo-counts pulling a thin sample toward 50%


def cloud_distance(price, span_a, span_b):
    """Fractional distance outside the cloud; 0 when price is inside it."""
    if span_a is None or span_b is None:
        return None
    top, bottom = max(span_a, span_b), min(span_a, span_b)
    if price > top:
        return (price - top) / top
    if price < bottom:
        return (bottom - price) / bottom
    return 0.0


def parse_params(values):
    """Ichimoku periods from a mapping of strings; missing or empty = default."""
    out = {}
    for name, default in DEFAULT_PARAMS.items():
        raw = str(values.get(name, "")).strip()
        lo, hi = PARAM_LIMITS[name]
        try:
            out[name] = int(raw) if raw else default
        except ValueError:
            raise ValueError(f"مقدار {name} باید عدد صحیح باشد.") from None
        if not lo <= out[name] <= hi:
            raise ValueError(f"مقدار {name} باید بین {lo} و {hi} باشد.")
    if not out["tenkan"] < out["kijun"] < out["senkou_b"]:
        raise ValueError("باید تنکان کوچک‌تر از کیجون و کیجون کوچک‌تر از سنکو B باشد.")
    return out


def verdict_probability(candles, ich=None, horizon=HORIZON, params=DEFAULT_PARAMS):
    """Walk-forward probability that price is higher in `horizon` days.

    Counts, over the available history and without look-ahead, how often the
    same verdict as today was followed by a higher close, smoothed toward 50%.
    """
    cl = [c["c"] for c in candles]
    shift = params["shift"]
    min_candles = params["senkou_b"] + shift
    if len(cl) < min_candles + horizon + 1:
        return {"probability_up_pct": None, "n": 0, "up_count": 0}
    if ich is None:
        ich = ichimoku([c["h"] for c in candles], [c["l"] for c in candles], cl, **params)
    today = verdict_of(score_at(ich, cl, len(cl) - 1, shift)[0])
    n = up = 0
    for i in range(min_candles - 1, len(cl) - horizon):
        if verdict_of(score_at(ich, cl, i, shift)[0]) != today:
            continue
        n += 1
        up += cl[i + horizon] > cl[i]
    p = (up + CALIB_PRIOR * 0.5) / (n + CALIB_PRIOR)
    return {"probability_up_pct": 100 * p, "n": n, "up_count": up}


def score_at(ich, cl, i, shift=SHIFT):
    """Score candle i using only data up to i (no look-ahead). Returns (score, checks)."""
    price = cl[i]
    ten, kij = ich["tenkan"][i], ich["kijun"][i]
    sa, sb = ich["span_a"][i], ich["span_b"][i]
    fa, fb = ich["raw_a"][i], ich["raw_b"][i]  # cloud ahead (`shift` candles into future)
    pos = position_vs_cloud(price, sa, sb)

    checks = []  # (points, text)
    checks.append({"above": (2, "قیمت بالای ابر است"), "below": (-2, "قیمت زیر ابر است"),
                   "inside": (0, "قیمت داخل ابر است (بدون روند مشخص)")}[pos])
    checks.append((1, "تنکان بالای کیجون است") if ten > kij else (-1, "تنکان زیر کیجون است"))
    checks.append((1, "قیمت بالای کیجون است") if price > kij else (-1, "قیمت زیر کیجون است"))
    checks.append((1, "ابر آینده صعودی است (سنکو A بالای B)") if fa > fb
                  else (-1, "ابر آینده نزولی است (سنکو A زیر B)"))
    past = cl[i - shift]
    ago = str(shift).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
    checks.append((1, f"چیکو اسپن بالای قیمت {ago} کندل قبل است") if price > past
                  else (-1, f"چیکو اسپن زیر قیمت {ago} کندل قبل است"))
    return sum(p for p, _ in checks), checks


EVENT_LOOKBACK = 3     # a cross / twist this recent still counts as an event
THIN_CLOUD_PCT = 2.0   # cloud thinner than this (% of price) is easy to break


def _sign(x):
    return (x > 0) - (x < 0)


def chikou_status(ich, cl, i, shift=SHIFT):
    """Is the lagging span clear of the past structure? Uses data up to i only.

    The chikou of today's close sits at candle i-shift; it is compared with that
    candle's close, kijun and cloud. Returns 'bull' / 'bear' (clear of all of
    them), 'blocked' (tangled with one) or 'unknown'.
    """
    j = i - shift
    if j < 0:
        return "unknown"
    price = cl[i]
    refs = [cl[j], ich["kijun"][j], ich["tenkan"][j]]
    sa, sb = ich["span_a"][j], ich["span_b"][j]
    if sa is not None and sb is not None:
        refs += [sa, sb]
    refs = [r for r in refs if r is not None]
    if price > max(refs):
        return "bull"
    if price < min(refs):
        return "bear"
    return "blocked"


def ichimoku_events(ich, cl, i, shift=SHIFT):
    """Informational events (not part of the score): TK cross, kumo twist,
    chikou state and cloud thickness. Only data up to candle i is used."""
    events = []
    ten, kij, sa, sb = ich["tenkan"], ich["kijun"], ich["span_a"], ich["span_b"]
    for k in range(i, max(i - EVENT_LOOKBACK, 0), -1):
        if None in (ten[k], kij[k], ten[k - 1], kij[k - 1]):
            continue
        before, now = _sign(ten[k - 1] - kij[k - 1]), _sign(ten[k] - kij[k])
        if now == 0 or before == now or before == 0:
            continue
        bullish = now > 0
        pos = position_vs_cloud(cl[k], sa[k], sb[k])
        # a cross is strong when it happens on the trend's side of the cloud
        strong = (pos == "above") if bullish else (pos == "below")
        weak = (pos == "below") if bullish else (pos == "above")
        strength = "strong" if strong else "weak" if weak else "medium"
        side = {"above": "بالای ابر", "inside": "داخل ابر", "below": "زیر ابر"}.get(pos)
        level = {"strong": "قوی", "medium": "متوسط", "weak": "ضعیف"}[strength]
        kind = "صعودی" if bullish else "نزولی"
        events.append({"type": "tk_cross", "direction": "bullish" if bullish else "bearish",
                       "strength": strength, "candles_ago": i - k,
                       "text": f"تقاطع {kind} تنکان/کیجون {side} ({level})" if side else
                               f"تقاطع {kind} تنکان/کیجون"})
        break
    ra, rb = ich["raw_a"], ich["raw_b"]
    for k in range(i, max(i - EVENT_LOOKBACK, 0), -1):
        if None in (ra[k], rb[k], ra[k - 1], rb[k - 1]):
            continue
        before, now = _sign(ra[k - 1] - rb[k - 1]), _sign(ra[k] - rb[k])
        if now == 0 or before == now or before == 0:
            continue
        kind = "صعودی" if now > 0 else "نزولی"
        events.append({"type": "kumo_twist", "direction": "bullish" if now > 0 else "bearish",
                       "candles_ago": i - k, "text": f"چرخش {kind} ابر آینده"})
        break
    state = chikou_status(ich, cl, i, shift)
    events.append({"type": "chikou", "state": state, "text": {
        "bull": "چیکو بالای قیمت، خطوط و ابر گذشته است (فضای آزاد صعودی)",
        "bear": "چیکو زیر قیمت، خطوط و ابر گذشته است (فضای آزاد نزولی)",
        "blocked": "چیکو درگیر قیمت، خطوط یا ابر گذشته است",
        "unknown": "داده کافی برای بررسی چیکو نیست"}[state]})
    if sa[i] is not None and sb[i] is not None and cl[i]:
        pct = 100 * abs(sa[i] - sb[i]) / cl[i]
        events.append({"type": "cloud_thickness", "pct": pct, "thin": pct < THIN_CLOUD_PCT,
                       "text": "ابر نازک است (شکستن آسان‌تر)" if pct < THIN_CLOUD_PCT
                       else "ابر ضخیم است (مانع قوی‌تر)"})
    return events


def verdict_of(score):
    return "bullish" if score >= 3 else "bearish" if score <= -3 else "neutral"


def analyze(candles, params=DEFAULT_PARAMS):
    min_candles = params["senkou_b"] + params["shift"]
    if len(candles) < min_candles:
        raise ValueError(f"فقط {len(candles)} کندل موجود است؛ حداقل {min_candles} لازم است.")
    h = [c["h"] for c in candles]
    l = [c["l"] for c in candles]
    cl = [c["c"] for c in candles]
    ich = ichimoku(h, l, cl, **params)
    i = len(cl) - 1
    price = cl[i]
    ten, kij = ich["tenkan"][i], ich["kijun"][i]
    sa, sb = ich["span_a"][i], ich["span_b"][i]
    score, checks = score_at(ich, cl, i, params["shift"])
    verdict = verdict_of(score)
    out = _build(candles, ich, cl, price, ten, kij, sa, sb, score, checks, verdict)
    dist = cloud_distance(price, sa, sb)
    out["cloud_distance_pct"] = None if dist is None else 100 * dist
    out["abstain"] = bool(dist is not None and dist > CLOUD_DIST_MAX)
    out["probability_up"] = verdict_probability(candles, ich, params=params)
    out["events"] = ichimoku_events(ich, cl, i, params["shift"])
    out["params"] = dict(params)
    return out


def _build(candles, ich, cl, price, ten, kij, sa, sb, score, checks, verdict):
    tail = 90
    def cut(a):
        return a[-tail:]
    return {
        "verdict": verdict,
        "score": score,
        "max_score": 6,
        "price": price,
        "levels": {"tenkan": ten, "kijun": kij, "cloud_top": max(sa, sb), "cloud_bottom": min(sa, sb)},
        "reasons": [{"points": p, "text": t} for p, t in checks],
        "chart": {
            "t": cut([c["t"] for c in candles]),
            "close": cut(cl),
            "tenkan": cut(ich["tenkan"]),
            "kijun": cut(ich["kijun"]),
            "span_a": cut(ich["span_a"]),
            "span_b": cut(ich["span_b"]),
        },
    }
