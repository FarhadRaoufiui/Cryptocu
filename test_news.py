from news import combine, headline_score, news_summary


def test_headline_score():
    assert headline_score("Bitcoin surges to record high as ETF inflows rise") == 1
    assert headline_score("Exchange hacked, crypto prices plunge") == -1
    assert headline_score("Bitcoin holds steady near 50,000") == 0
    assert headline_score("Bank launches crypto desk") == 0  # 'bank' must not match 'ban'


def test_summary_and_combine():
    items = [{"sentiment": 1}] * 6 + [{"sentiment": 0}] * 3 + [{"sentiment": -1}]
    s = news_summary(items)
    assert s["label"] == "positive" and abs(s["score"] - 0.5) < 1e-9
    assert combine(6, 6, s)["verdict"] == "bullish"
    # strong bearish chart + positive news -> still bearish, but flagged as disagreeing
    c = combine(-6, 6, s)
    assert c["verdict"] == "bearish" and c["agree"] is False
    # no news -> chart only
    assert combine(3, 6, news_summary([]))["agree"] is None
