"""One combined verdict from every method: Ichimoku, price action, Fibonacci, candle patterns, RSI.

Each method votes in [-1, 1] (positive = bullish) with a weight; the weighted sum decides.
All inputs come from past candles only. Statistical aid, not financial advice.
"""

WEIGHTS = {"ichimoku": 2.0, "price_action": 1.5, "fibonacci": 1.5, "patterns": 1.0, "rsi": 0.5}
THRESHOLD = 0.25      # |score| below this is "neutral"
_FA = {"up": "صعودی", "down": "نزولی"}


def fib_vote(fib):
    """Vote from where the price sits in the latest leg: a healthy pullback continues the leg."""
    if fib is None:
        return 0.0, "فیبوناچی: موج مشخصی پیدا نشد."
    sgn = 1 if fib["leg"] == "up" else -1
    name, d = _FA[fib["leg"]], fib["depth"]
    pct = f"{100 * d:.0f}٪"
    if fib["state"] == "zone":
        v = 1.0 if 0.45 <= d <= 0.68 else 0.7
        txt = f"قیمت در ناحیه‌ی اصلاحی موج {name} است (عمق {pct})؛ ادامه‌ی موج محتمل است."
    elif fib["state"] == "shallow":
        v, txt = 0.5, f"اصلاح موج {name} کم‌عمق است (عمق {pct}) و روند قوی مانده است."
    elif fib["state"] == "extension":
        v, txt = 0.5, f"قیمت از انتهای موج {name} گذشته و در محدوده‌ی اکستنشن است."
    elif fib["state"] == "deep":
        v, txt = -0.3, f"اصلاح موج {name} عمیق است (عمق {pct}) و احتمال شکست موج بیشتر شده."
    else:
        v, txt = -1.0, f"قیمت از ابتدای موج {name} گذشته و موج باطل شده است."
    if fib["confluence"]:
        txt += f" {len(fib['confluence'])} سطح فیبوناچی با حمایت/مقاومت هم‌پوشانی دارد."
    return sgn * v, "فیبوناچی: " + txt


def decide(ich_score, ich_max, pa_bias, fib, pattern_score, rsi):
    """Combine the votes: {direction 'up'|'down'|None, score in [-1, 1], agree, methods, reasons}."""
    f_v, f_txt = fib_vote(fib)
    pa_v = {"bullish": 1.0, "bearish": -1.0}.get(pa_bias, 0.0)
    # RSI: oversold favours buyers, overbought favours sellers, mid-range casts no vote
    r_v = 0.0 if rsi is None else 1.0 if rsi < 35 else -1.0 if rsi > 70 else 0.0
    r_state = "اشباع فروش" if r_v > 0 else "اشباع خرید" if r_v < 0 else "محدوده‌ی عادی"
    votes = {
        "ichimoku": (ich_score / ich_max if ich_max else 0.0, f"ایچیموکو: امتیاز {ich_score:+d} از {ich_max}."),
        "price_action": (pa_v, "پرایس‌اکشن: سوگیری " + {"bullish": "صعودی", "bearish": "نزولی"}.get(pa_bias, "خنثی") + "."),
        "fibonacci": (f_v, f_txt),
        "patterns": (pattern_score, "الگوهای کندلی اخیر: " +
                     ("صعودی" if pattern_score > 0 else "نزولی" if pattern_score < 0 else "بدون الگوی مؤثر") + "."),
        "rsi": (r_v, "RSI: " + ("نامشخص" if rsi is None else f"{rsi:.0f} ({r_state})") + "."),
    }
    score = sum(WEIGHTS[k] * v for k, (v, _) in votes.items()) / sum(WEIGHTS.values())
    direction = "up" if score >= THRESHOLD else "down" if score <= -THRESHOLD else None
    agree = sum(1 for v, _ in votes.values() if v * score > 0 and abs(v) > 0.2)
    reasons = [{"method": k, "vote": round(v, 2), "text": t} for k, (v, t) in votes.items()]
    return {"direction": direction, "score": score, "agree": agree, "methods": len(votes), "reasons": reasons}
