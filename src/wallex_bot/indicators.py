"""Shared indicators (no wallex_bot imports, so modules can use them without cycles)."""

RSI_PERIOD = 14


def rsi(closes, period=RSI_PERIOD):
    """Wilder's RSI of the last close, or None with too little data."""
    if len(closes) <= period:
        return None
    gains = losses = 0.0
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    gains /= period
    losses /= period
    for i in range(period + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains = (gains * (period - 1) + max(d, 0)) / period
        losses = (losses * (period - 1) + max(-d, 0)) / period
    return 100.0 if losses == 0 else 100 - 100 / (1 + gains / losses)
