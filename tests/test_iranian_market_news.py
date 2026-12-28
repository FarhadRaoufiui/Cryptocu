from wallex_bot import news


def item(title, link, ts):
    return {"title": title, "link": link, "ts": ts, "source": "منبع"}


def test_homepage_news_only_includes_iranian_sources_and_dollar_gold_topics(monkeypatch):
    items = [
        item("قیمت دلار امروز", "https://www.irna.ir/news/1", 1),
        item("قیمت سکه", "https://www.isna.ir/news/2", 2),
        item("نرخ طلا", "https://tejaratnews.com/3", 3),
        item("بازار طلای ایران", "https://www.mehrnews.com/4", 4),
        item("اخبار فوتبال", "https://www.irna.ir/news/5", 10),
        item("دلار در بازار جهانی", "https://reuters.com/6", 20),
        item("دلار", "https://irna.ir.example.org/7", 30),
        item("اطلاعیه مدارس", "https://www.irna.ir/news/8", 40),
    ]
    monkeypatch.setattr(news, "fetch_persian_news", lambda **kw: (items, []))
    selected, errors = news.fetch_iranian_market_news()
    assert [it["ts"] for it in selected] == [4, 3, 2, 1]
    assert not errors


def test_homepage_news_deduplicates_before_limiting(monkeypatch):
    items = [item("قیمت دلار", "https://irna.ir/1", 3),
             item("قیمت دلار", "https://isna.ir/2", 2),
             item("قیمت طلا", "https://mehrnews.com/3", 1)]
    monkeypatch.setattr(news, "fetch_persian_news", lambda **kw: (items, []))
    selected, _ = news.fetch_iranian_market_news(limit=2)
    assert [it["title"] for it in selected] == ["قیمت دلار", "قیمت طلا"]


def test_unavailable_iranian_feeds_do_not_fall_back_to_foreign_news(monkeypatch):
    monkeypatch.setattr(news, "fetch_persian_news", lambda **kw: ([], ["خطای فید"]))
    assert news.fetch_iranian_market_news() == ([], ["خطای فید"])
