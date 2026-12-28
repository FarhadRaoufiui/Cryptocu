"""Combined answer for one coin: every method in one place, with one verdict.

Methods (each uses only past candles, no look-ahead):
  Ichimoku (signal_engine), price action (price_action), Fibonacci retracement and
  extension (fibonacci), recent candle patterns (candle_patterns) and RSI (upside).
consensus.decide() turns their votes into one direction. When a direction exists, the
entry / target / stop plan comes from trade_plan, using the price-action levels and the
Fibonacci confluence levels as the obstacles.
"""
from wallex_bot.candle_patterns import pattern_score, scan_recent
from wallex_bot.consensus import decide
from wallex_bot.fibonacci import analyze as fib_analyze
from wallex_bot.price_action import analyze as price_action
from wallex_bot.signal_engine import analyze as ichimoku_analyze
from wallex_bot.trade_plan import plan as trade_plan
from wallex_bot.indicators import rsi


def summary(advice):
    """Short form of advise() for screen rows."""
    return {"direction": advice["direction"], "score": round(advice["score"], 3),
            "agree": advice["agree"], "methods": advice["methods"],
            "abstain": advice["abstain"]}


def advise(candles, ich=None, pa=None):
    """Combined read of the series. Raises ValueError when there is too little data.

    `ich` (signal_engine.analyze) and `pa` (price_action.analyze) may be passed in by a
    caller that already computed them for the same candles, to avoid doing it twice.
    """
    ich = ich if ich is not None else ichimoku_analyze(candles)
    pa = pa if pa is not None else price_action(candles)
    price = pa["price"]
    sw = [(s["i"], s["kind"], s["price"]) for s in pa["swings"]]
    fib = fib_analyze(sw, price, pa["levels"])
    pats = scan_recent(candles, lookback=3)
    pscore = pattern_score(pats)
    closes = [c["c"] for c in candles]
    r = rsi(closes)

    verdict = decide(ich["score"], ich["max_score"], pa["bias"], fib, pscore, r)
    direction = verdict["direction"]
    # same caution as the rest of the app: no directional call when price is far from the cloud
    if ich["abstain"]:
        direction = None
    out = {
        "price": price,
        "direction": direction,
        "abstain": bool(ich["abstain"]),  # direction withheld: price too far from the cloud
        "score": verdict["score"],
        "agree": verdict["agree"],
        "methods": verdict["methods"],
        "reasons": verdict["reasons"],
        "ichimoku": {"verdict": ich["verdict"], "score": ich["score"], "abstain": ich["abstain"]},
        "price_action": {"bias": pa["bias"], "trend": pa["structure"]["trend"]},
        "fibonacci": fib,
        "patterns": pats,
        "rsi": r,
        "plan": None,
    }
    if direction is not None:
        out["plan"] = trade_plan(price, pa, "down" if direction == "down" else "up")
    return out
