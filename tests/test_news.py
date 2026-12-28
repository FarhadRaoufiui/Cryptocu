from wallex_bot import news
from wallex_bot.news import available_sources, combine, fetch_news, headline_score, news_summary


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


def _fake_items():
    return [{"title": f"t{i}", "source": "CoinDesk" if i % 2 else "The Block",
             "ts": i, "link": "", "sentiment": 0} for i in range(10)]


def test_fetch_news_limit_and_source_filter(monkeypatch):
    from wallex_bot import news
    monkeypatch.setattr(news, "_collect", lambda *a, **k: (_fake_items(), []))
    got, errs = fetch_news("Bitcoin", "BTC", limit=3)
    assert len(got) == 3 and errs == []
    got, _ = fetch_news("Bitcoin", "BTC", limit=10, sources=["coindesk"])
    assert len(got) == 5 and all(x["source"] == "CoinDesk" for x in got)
    # unknown source -> empty list, not all items
    assert fetch_news("Bitcoin", "BTC", limit=10, sources=["NoSuchOutlet"])[0] == []
    # empty source list -> no filter
    assert len(fetch_news("Bitcoin", "BTC", limit=10, sources=[])[0]) == 10


def test_available_sources(monkeypatch):
    from wallex_bot import news
    monkeypatch.setattr(news, "_collect", lambda *a, **k: (_fake_items(), []))
    srcs, _ = available_sources("Bitcoin", "BTC")
    assert {s["name"]: s["count"] for s in srcs} == {"CoinDesk": 5, "The Block": 5}


def test_feed_errors_are_reported_and_other_sources_kept(monkeypatch):
    from wallex_bot import news
    good = _fake_items()
    def fake_get(url, params=None, timeout=20):
        if "bad" in url:
            raise news.requests.RequestException("down")
        return good
    monkeypatch.setattr(news, "_get", fake_get)
    items, errs = fetch_news("Bitcoin", "BTC", limit=50, feeds=["https://bad.example/rss"])
    assert len(items) == 10                      # Google News items still returned
    assert any("bad.example" in e for e in errs)


def test_persian_headline_score_and_relevance_filter(monkeypatch):
    assert news.headline_score("افزایش قیمت دلار در بازار آزاد") == 1
    assert news.headline_score("کاهش قیمت سکه و طلا") == -1
    assert news.headline_score("جلسه هیئت دولت برگزار شد") == 0

    def fake_get(url, params=None, timeout=10):
        return [{"title": "افزایش قیمت دلار", "source": "", "ts": 2, "link": "", "sentiment": 1},
                {"title": "ثبت‌نام بانوان متقاضی گواهینامه", "source": "", "ts": 3, "link": "", "sentiment": 0}]
    monkeypatch.setattr(news, "_get", fake_get)
    monkeypatch.setattr(news, "PERSIAN_FEEDS", ("https://www.irna.ir/rss", "https://www.isna.ir/rss"))
    items, errors = news.fetch_persian_news()
    assert errors == [] and len(items) == 1  # unrelated headline dropped, same title in two feeds merged
    assert items[0]["source"] == "ایرنا" and items[0]["title"] == "افزایش قیمت دلار"


def test_topic_news_retries_once_then_reports_error(monkeypatch):
    import requests
    calls = []

    def flaky(url, params=None, timeout=20):
        calls.append(1)
        if len(calls) == 1:
            raise requests.ConnectionError()
        return [{"title": "Gold rallies", "source": "X", "ts": 1, "link": "", "sentiment": 1}]
    monkeypatch.setattr(news, "_get", flaky)
    monkeypatch.setattr(news.time, "sleep", lambda s: None)
    items, errors = news.fetch_topic_news("gold")
    assert len(items) == 1 and errors == [] and len(calls) == 2

    def dead(url, params=None, timeout=20):
        raise requests.ConnectionError()
    monkeypatch.setattr(news, "_get", dead)
    assert news.fetch_topic_news("gold") == ([], ["دریافت اخبار گوگل ناموفق بود."])
