"""Fetch live candles from Wallex and print the latest Ichimoku values."""
import sys
from datetime import datetime, timezone

from wallex_bot.ichimoku import ichimoku, position_vs_cloud
from wallex_bot.wallex_client import get_candles

symbol = sys.argv[1] if len(sys.argv) > 1 else "BTCUSDT"
resolution = sys.argv[2] if len(sys.argv) > 2 else "1D"

candles = get_candles(symbol, resolution, count=150)
h = [c["h"] for c in candles]
l = [c["l"] for c in candles]
c_ = [c["c"] for c in candles]
ich = ichimoku(h, l, c_)

print(f"{symbol} {resolution}: {len(candles)} candles")
for i in range(-3, 0):
    ts = datetime.fromtimestamp(candles[i]["t"], timezone.utc).strftime("%Y-%m-%d %H:%M")
    print(ts, f"close={c_[i]}",
          {k: (round(v[i], 2) if v[i] is not None else None) for k, v in ich.items()})

last = len(candles) - 1
pos = position_vs_cloud(c_[last], ich["span_a"][last], ich["span_b"][last])
tk = "tenkan>kijun" if ich["tenkan"][last] > ich["kijun"][last] else "tenkan<=kijun"
print(f"price vs cloud: {pos}; {tk}")
