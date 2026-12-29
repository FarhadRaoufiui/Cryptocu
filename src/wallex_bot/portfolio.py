"""Turn a budget (Toman or USDT) into hypothetical long and short portfolios.

Profiles:
  aggressive  - top coins by potential, concentrated, fully invested
  balanced    - risk-adjusted pick, capped per coin, small cash reserve (USDT)
  low_risk    - highest historical win rate / smallest downside, many small
                positions and a large cash reserve

Every position is sized in USDT, rounded down to the market's step size and
skipped if it falls under the market's minimum order (minNotional / minQty).
Sizing is based on past behaviour of the Ichimoku signal on each coin; it is
not a promise of profit.
"""
import math
from decimal import Decimal, ROUND_DOWN

PROFILES = ("aggressive", "balanced", "low_risk")
LABELS = {"aggressive": "پرریسک", "balanced": "منطقی", "low_risk": "کم‌ریسک‌ترین"}
DESCRIPTIONS = {
    "aggressive": "چند ارز با بیشترین پتانسیل؛ تمرکز بالا روی قوی‌ترین‌ها، بدون ذخیره‌ی نقد. سود بالقوه بیشتر، افت بالقوه هم بیشتر.",
    "balanced": "ارزهایی با بهترین نسبت پتانسیل به ریسک؛ سقف ۲۵٪ برای هر ارز و ۱۰٪ ذخیره‌ی نقد (تتر).",
    "low_risk": "ارزهایی با بالاترین سابقه‌ی برد و کم‌ترین ریسک خلاف جهت؛ حداکثر ۸ ارز، سقف ۱۵٪ برای هر ارز و ۳۰٪ ذخیره‌ی نقد (تتر).",
}
CURRENCIES = ("TMN", "USDT")
MIN_NOTIONAL = 1.0  # USDT, default when the market does not say

# per-profile knobs: max coins, weight cap per coin, cash reserve, and how to rank
SETTINGS = {
    "aggressive": {"n": 4, "cap": 0.45, "reserve": 0.0},
    "balanced": {"n": 6, "cap": 0.25, "reserve": 0.10},
    "low_risk": {"n": 8, "cap": 0.15, "reserve": 0.30},
}


# --- money -------------------------------------------------------------------

def usdt_rate(markets):
    """Toman price of one USDT from the USDTTMN market, or None."""
    for sym in ("USDTTMN", "USDTIRT"):
        m = (markets or {}).get(sym)
        try:
            p = float(m["stats"]["lastPrice"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(p) and p > 0:
            return p
    return None


def to_usdt(amount, currency, rate):
    """Budget in USDT. Raises ValueError (Persian message) on bad input."""
    try:
        a = float(amount)
    except (TypeError, ValueError):
        raise ValueError("مبلغ باید عدد باشد.") from None
    if not math.isfinite(a) or a <= 0:
        raise ValueError("مبلغ باید بزرگ‌تر از صفر باشد.")
    if currency not in CURRENCIES:
        raise ValueError("واحد پول باید تومان یا دلار (USDT) باشد.")
    if currency == "USDT":
        return a
    if not rate or rate <= 0:
        raise ValueError("نرخ تتر به تومان در دسترس نیست.")
    return a / rate


# --- sizing helpers ----------------------------------------------------------

def capped_weights(scores, cap):
    """Normalize positive scores to weights summing to 1, each <= cap when feasible.

    If cap * len(scores) < 1 the cap cannot hold, so weights are equal.
    """
    n = len(scores)
    if not n:
        return []
    if cap * n < 1:
        return [1.0 / n] * n
    weights = [0.0] * n
    active = list(range(n))
    remaining = 1.0
    while active:
        total = sum(scores[i] for i in active)
        if total <= 0:
            share = remaining / len(active)
            for i in active:
                weights[i] = share
            break
        over = [i for i in active if scores[i] / total * remaining > cap + 1e-12]
        if not over:
            for i in active:
                weights[i] = scores[i] / total * remaining
            break
        for i in over:
            weights[i] = cap
            remaining -= cap
        active = [i for i in active if i not in over]
    return weights


def min_buy_usdt(price, market):
    """Smallest order that Wallex accepts for this market, in USDT."""
    market = market or {}
    try:
        step = int(market.get("stepSize", 8))
    except (TypeError, ValueError):
        step = 8
    try:
        min_qty = float(market.get("minQty") or 0)
    except (TypeError, ValueError):
        min_qty = 0.0
    try:
        min_notional = float(market.get("minNotional") or MIN_NOTIONAL)
    except (TypeError, ValueError):
        min_notional = MIN_NOTIONAL
    return max(min_notional, max(min_qty, 10 ** (-max(0, step))) * price)


def round_qty(qty, step):
    """Round quantity down to `step` decimals (Wallex stepSize = decimals)."""
    places = max(0, int(step))
    quantum = Decimal(1).scaleb(-places)
    return float(Decimal(str(qty)).quantize(quantum, rounding=ROUND_DOWN))


def _step_decimals(market):
    try:
        return int((market or {}).get("stepSize", 8))
    except (TypeError, ValueError):
        return 8


def _rounded_order(amount, price, market):
    """Return (quantity, spent) for an amount, rounded to market precision."""
    step = _step_decimals(market)
    amount_d = Decimal(str(amount))
    price_d = Decimal(str(price))
    quantum = Decimal(1).scaleb(-max(0, step))
    qty_d = (amount_d / price_d).quantize(quantum, rounding=ROUND_DOWN)
    return float(qty_d), float(qty_d * price_d)


def _meets_minimums(qty, spent, market):
    """Check Wallex minimums against the actual, rounded order."""
    market = market or {}
    try:
        min_qty = float(market.get("minQty") or 0)
    except (TypeError, ValueError):
        min_qty = 0.0
    try:
        min_notional = float(market.get("minNotional") or MIN_NOTIONAL)
    except (TypeError, ValueError):
        min_notional = MIN_NOTIONAL
    return (
        Decimal(str(qty)) > 0
        and Decimal(str(qty)) >= Decimal(str(min_qty))
        and Decimal(str(spent)) >= Decimal(str(min_notional))
    )


# --- profile selection -------------------------------------------------------

def _risk(r, direction="up"):
    direction = r.get("_direction", direction)
    return max(0.0, (r["upside_p90_pct"] if direction == "down"
                     else -r["downside_p10_pct"]))


def _expected(r, direction="up"):
    """Expected return in the position's direction, not raw price movement."""
    direction = r.get("_direction", direction)
    return -r.get("expected_pct", 0) if direction == "down" else r.get("expected_pct", 0)


def _excluded(r, direction="up"):
    """Exclude exhausted momentum or price action opposing the position."""
    rsi_v = r.get("rsi")
    direction = r.get("_direction", direction)
    if direction == "down":
        return (rsi_v is not None and rsi_v < 30) or r.get("pa_bias") == "bullish"
    return (rsi_v is not None and rsi_v > 70) or r.get("pa_bias") == "bearish"


def _pick(rows, profile, direction="up"):
    """Return [(row, raw_score)] for the profile, already sorted."""
    usable = [r for r in rows if r.get("potential", 0) > 0 and not _excluded(r, direction)]
    cfg = SETTINGS[profile]
    if profile == "aggressive":
        pool = sorted(usable, key=lambda r: r["potential"], reverse=True)[:cfg["n"]]
        return [(r, r["potential"] ** 1.5) for r in pool]

    if profile == "balanced":
        pool = [r for r in usable if _expected(r, direction) > 0]
        if len(pool) < 3:
            pool = usable
        scored = [(r, r["potential"] / (1 + _risk(r, direction) / 10)) for r in pool]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:cfg["n"]]

    # low_risk: prefer coins whose signal historically won more often than not,
    # with a heavy penalty on the plausible drawdown (p10)
    pool = [r for r in usable if r.get("hist_pct", 0) >= 50]
    if len(pool) < 3:
        pool = usable
    scored = [(r, r["hist_pct"] / (1 + _risk(r, direction) / 5)) for r in pool]
    scored.sort(key=lambda x: x[0]["hist_pct"] - 4 * _risk(x[0], direction), reverse=True)
    return scored[:cfg["n"]]


def pick_reason(r, profile, rank, total, direction="up"):
    """Persian sentence: why this profile chose this coin (its rank among the profile's picks)."""
    direction = r.get("_direction", direction)
    risk = _risk(r, direction)
    if profile == "aggressive":
        return (f"سبد پرریسک {total} ارز با بیشترین «پتانسیل» را برمی‌دارد؛ این ارز با پتانسیل "
                f"{100 * r['potential']:.0f} رتبه‌ی {rank} است. سهم هر ارز به‌نسبت پتانسیل (به توان ۱٫۵) "
                f"تعیین می‌شود، پس قوی‌تر سهم بیشتری می‌گیرد.")
    if profile == "balanced":
        bound = "سقف محتمل p90" if direction == "down" else "کف محتمل p10"
        return (f"سبد منطقی ارزها را با «پتانسیل ÷ (۱ + ریسک/۱۰)» رتبه می‌دهد. پتانسیل این ارز "
                f"{100 * r['potential']:.0f} و ریسک آن ({bound}) {risk:.1f}٪ است و رتبه‌ی {rank} از {total} را گرفته. "
                f"بازده انتظاری مثبت در جهت معامله ترجیح دارد؛ در صورت کمبود کاندیدا از کل استخر استفاده می‌شود. سهم هر ارز حداکثر ۲۵٪ است.")
    if direction == "down":
        return (f"سبد کم‌ریسک‌ترین ارزها را با سابقه‌ی برد منهای ۴ برابر ریسک رتبه می‌دهد. سابقه‌ی برد این ارز "
                f"{r['hist_pct']:.0f}٪ و ریسک (سقف محتمل p90) {risk:.1f}٪ است و رتبه‌ی {rank} از {total} را گرفته. "
                f"ارزهای با سابقه‌ی زیر ۵۰٪ ترجیحاً کنار گذاشته می‌شوند و سهم هر ارز حداکثر ۱۵٪ است.")
    return (f"سبد کم‌ریسک‌ترین ارزها را با سابقه‌ی برد منهای ۴ برابر ریسک رتبه می‌دهد. سابقه‌ی برد این ارز "
            f"{r['hist_pct']:.0f}٪ و ریسک (کف محتمل p10) {risk:.1f}٪ است و رتبه‌ی {rank} از {total} را گرفته. "
            f"ارزهای با سابقه‌ی زیر ۵۰٪ ترجیحاً کنار گذاشته می‌شوند و سهم هر ارز حداکثر ۱۵٪ است.")


def _positions(picked, investable, cap, markets, budget_usdt, rate, profile="balanced", direction="up"):
    """Size picked rows to spend `investable` USDT. Returns (positions, leftover_usdt)."""
    order = {(r["symbol"], r.get("_direction", direction)): i + 1 for i, (r, _) in enumerate(picked)}
    total = len(picked)
    items = list(picked)
    markets = markets or {}
    while items:
        weights = capped_weights([s for _, s in items], cap)
        symbol_counts = {}
        for r, _ in items:
            symbol_counts[r["symbol"]] = symbol_counts.get(r["symbol"], 0) + 1
        keep = []
        for (r, _), w in zip(items, weights):
            price = r["price"]
            amount = w * investable
            if profile != "aggressive":
                # The concentration cap is a fraction of the total budget,
                # not of the reduced investable amount.  Do not redistribute
                # a filtered position into another coin.
                amount = min(amount, cap * budget_usdt / symbol_counts[r["symbol"]])
            qty, spent = _rounded_order(amount, price, markets.get(r["symbol"]))
            if _meets_minimums(qty, spent, markets.get(r["symbol"])):
                keep.append((r, _))
        if len(keep) == len(items):
            break
        items = keep

    out = []
    leftover = investable
    if not items:
        return out, leftover
    weights = capped_weights([s for _, s in items], cap)
    symbol_counts = {}
    for r, _ in items:
        symbol_counts[r["symbol"]] = symbol_counts.get(r["symbol"], 0) + 1
    for (r, _), w in zip(items, weights):
        market = markets.get(r["symbol"]) or {}
        price = r["price"]
        amount = w * investable
        if profile != "aggressive":
            amount = min(amount, cap * budget_usdt / symbol_counts[r["symbol"]])
        qty, spent = _rounded_order(amount, price, market)
        if not _meets_minimums(qty, spent, market):
            continue
        leftover -= spent
        row_direction = r.get("_direction", direction)
        out.append({
            "symbol": r["symbol"], "base": r["base"], "fa": r["fa"], "price": price,
            "direction": "short" if row_direction == "down" else "long",
            "weight_pct": 100 * spent / budget_usdt,
            "amount_usdt": spent,
            "amount_tmn": spent * rate if rate else None,
            "quantity": qty, "step": _step_decimals(market),
            "expected_pct": r["expected_pct"], "upside_p90_pct": r["upside_p90_pct"],
            "downside_p10_pct": r["downside_p10_pct"],
            "hist_pct": r["hist_pct"], "hist_n": r["hist_n"], "potential": r["potential"],
            "plan": r.get("plan"),
            "explain": r.get("explain"),
            "pick_reason": pick_reason(r, profile, order[(r["symbol"], row_direction)], total, direction),
            "rsi": r.get("rsi"), "pa_bias": r.get("pa_bias"),
        })
    return out, leftover


def build(rows, budget_usdt, rate, markets, profile, direction="up"):
    """One portfolio for the given budget (USDT)."""
    cfg = SETTINGS[profile]
    picked = _pick(rows, profile, direction)
    n = len(picked)

    if profile == "aggressive":
        # fully invested; with few candidates allow a bigger single position
        cap = 1.0 / n if n < 3 and n else cfg["cap"]
        invest_frac = 1.0 if n else 0.0
    else:
        cap = cfg["cap"]
        # never put more than `cap` per coin: with few candidates the rest stays cash
        invest_frac = min(1.0 - cfg["reserve"], n * cap) if n else 0.0

    investable = budget_usdt * invest_frac
    positions, leftover = _positions(picked, investable, cap, markets, budget_usdt, rate, profile, direction)
    reserve_usdt = budget_usdt - sum(p["amount_usdt"] for p in positions)

    def pnl(p, field):
        value = p[field]
        return -value if p["direction"] == "short" else value
    exp = sum(p["amount_usdt"] * pnl(p, "expected_pct") for p in positions) / budget_usdt
    best = sum(p["amount_usdt"] * pnl(p, "upside_p90_pct" if p["direction"] == "long"
                                      else "downside_p10_pct") for p in positions) / budget_usdt
    worst = sum(p["amount_usdt"] * pnl(p, "downside_p10_pct" if p["direction"] == "long"
                                       else "upside_p90_pct") for p in positions) / budget_usdt
    return {
        "profile": profile,
        "direction": direction,
        "label": LABELS[profile],
        "desc": DESCRIPTIONS[profile],
        "cap_pct": 100 * cap,
        "invested_pct": 100 * (budget_usdt - reserve_usdt) / budget_usdt,
        "reserve_pct": 100 * reserve_usdt / budget_usdt,
        "reserve_usdt": reserve_usdt,
        "reserve_tmn": reserve_usdt * rate if rate else None,
        "positions": positions,
        "expected_pct": exp,
        "best_pct": best,
        "worst_pct": worst,
        "expected_profit_usdt": budget_usdt * exp / 100,
        "expected_profit_tmn": budget_usdt * exp / 100 * rate if rate else None,
    }


def build_all(rows, amount, currency, rate, markets=None, days=7, hours=None, direction="up"):
    """All three portfolios for a budget given in `currency` ("TMN" or "USDT").
    With `hours` (1, 4, 6 or 12) the horizon is in hours instead of days."""
    budget_usdt = to_usdt(amount, currency, rate)
    budget_tmn = budget_usdt * rate if rate else (float(amount) if currency == "TMN" else None)
    if direction == "both":
        rows = [{**r, "_direction": "up"} for r in rows[0]] + [{**r, "_direction": "down"} for r in rows[1]]
    return {
        "amount": float(amount), "currency": currency,
        "days": None if hours is not None else days, "hours": hours,
        "usdt_tmn": rate, "budget_usdt": budget_usdt, "budget_tmn": budget_tmn,
        "direction": direction,
        "portfolios": {p: build(rows, budget_usdt, rate, markets or {}, p, direction) for p in PROFILES},
    }
