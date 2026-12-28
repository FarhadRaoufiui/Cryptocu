"""Rank comparable USDT markets by the value of their visible open orders."""
from decimal import Decimal, InvalidOperation
import math


def order_book_leaders(markets, books, limit=5):
    """Rank bid and ask independently; no estimate of executed trades is made.

    Wallex returns up to 50 price levels per side. Sum each level's quoted
    value (USDT), not base quantities, so markets can be compared.
    """
    result = {"buy_volume": [], "sell_volume": []}
    for symbol, market in markets.items():
        if market.get("quoteAsset") != "USDT" or not market.get("baseAsset"):
            continue
        book = books.get(symbol)
        if not isinstance(book, dict):
            continue
        for side, key in (("bid", "buy_volume"), ("ask", "sell_volume")):
            levels = book.get(side)
            if not isinstance(levels, list) or not levels:
                continue
            try:
                values = [Decimal(str(level["sum"])) for level in levels]
                if any(not value.is_finite() or value < 0 for value in values):
                    continue
                total = float(sum(values, Decimal(0)))
                if not math.isfinite(total) or total <= 0:
                    continue
            except (KeyError, TypeError, ValueError, InvalidOperation, OverflowError):
                continue
            result[key].append({"symbol": symbol, "base": market["baseAsset"],
                                "fa": market.get("faBaseAsset", ""), "volume": total})
    for rows in result.values():
        rows.sort(key=lambda row: (-row["volume"], row["symbol"]))
        del rows[limit:]
    return result
