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
    monkeypatch.setattr(news, "_get_user_feed", fake_get)
    monkeypatch.setattr(news, "_get", lambda *a, **k: good)
    items, errs = fetch_news("Bitcoin", "BTC", limit=50, feeds=["https://bad.example/rss"])
    assert len(items) == 10                      # Google News items still returned
    assert any("bad.example" in e for e in errs)


def test_user_feed_rejects_private_and_numeric_addresses(monkeypatch):
    monkeypatch.setattr(news, "_get", lambda *a, **k: _fake_items())
    monkeypatch.setattr(news.socket, "getaddrinfo",
                        lambda host, port, family=0, type=0:
                        [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "",
                          ("127.0.0.1", port))])
    monkeypatch.setattr(news.socket, "create_connection",
                        lambda *a, **k: (_ for _ in ()).throw(
                            AssertionError("network connection must not occur")))
    for url in (
        "http://127.0.0.1/rss", "http://localhost/rss",
        "http://[::ffff:127.0.0.1]/rss", "http://2130706433/rss",
    ):
        items, errors = news.fetch_news("Bitcoin", "BTC", feeds=[url])
        assert items and any("ناموفق" in error for error in errors)


def test_user_feed_rejects_mixed_dns_and_special_ipv6(monkeypatch):
    monkeypatch.setattr(news, "_get", lambda *a, **k: _fake_items())
    private = ["127.0.0.1", "169.254.1.2", "10.0.0.8", "::1",
               "fe80::1", "fc00::1", "::ffff:192.0.2.1"]
    for answer in (["93.184.216.34", "10.0.0.8"], private):
        monkeypatch.setattr(news.socket, "getaddrinfo",
                            lambda host, port, family=0, type=0, answer=answer:
                            [(news.socket.AF_INET6 if ":" in ip else news.socket.AF_INET,
                              news.socket.SOCK_STREAM, 6, "", (ip, port)) for ip in answer])
        monkeypatch.setattr(news.socket, "create_connection",
                            lambda *a, **k: (_ for _ in ()).throw(
                                AssertionError("network connection must not occur")))
        items, errors = news.fetch_news("Bitcoin", "BTC",
                                        feeds=["http://dns.example/rss"])
        assert len(items) == 10 and any("ناموفق" in error for error in errors)


def test_user_feed_rejects_https_downgrade(monkeypatch):
    class Socket:
        def sendall(self, data): pass
        def close(self): pass
    class Redirect:
        status = 302
        def begin(self): pass
        def read(self, amount): return b""
        def getheaders(self): return [("Location", "http://public.example/rss")]
    monkeypatch.setattr(news.socket, "getaddrinfo",
                        lambda host, port, family=0, type=0:
                        [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "",
                          ("93.184.216.34", port))])
    monkeypatch.setattr(news.socket, "create_connection", lambda *a, **k: Socket())
    class TLS:
        def wrap_socket(self, sock, server_hostname=None): return sock
    monkeypatch.setattr(news.ssl, "create_default_context", lambda: TLS())
    monkeypatch.setattr(news.http.client, "HTTPResponse", lambda sock: Redirect())
    try:
        news._get_user_feed("https://public.example/rss")
    except news.requests.RequestException:
        pass
    else:
        assert False


def test_user_feed_rejects_embedded_and_special_ipv6(monkeypatch):
    monkeypatch.setattr(news, "_get", lambda *a, **k: _fake_items())
    answers = ("fec0::1", "64:ff9b::127.0.0.1", "64:ff9b:1::127.0.0.1",
               "2002:7f00:1::1", "2001:0000:7f00:1::1", "ff02::1")
    for answer in answers:
        monkeypatch.setattr(news.socket, "getaddrinfo",
                            lambda host, port, family=0, type=0, answer=answer:
                            [(news.socket.AF_INET6, news.socket.SOCK_STREAM, 6, "",
                              (answer, port))])
        monkeypatch.setattr(news.socket, "create_connection",
                            lambda *a, **k: (_ for _ in ()).throw(
                                AssertionError("network connection must not occur")))
        items, errors = news.fetch_news("Bitcoin", "BTC",
                                        feeds=["http://special.example/rss"])
        assert len(items) == 10 and errors


def test_user_feed_resolves_and_connects_to_validated_ip(monkeypatch):
    calls = []

    class FakeResponse:
        status = 200
        reason = "OK"
        def read(self, amount=-1):
            return b"<rss><channel><item><title>Public</title></item></channel></rss>"
        def getheader(self, name, default=None):
            return default
        def close(self):
            pass
        def begin(self):
            pass
        def getheaders(self):
            return []

    class FakeSocket:
        def settimeout(self, timeout):
            pass
        def sendall(self, data):
            calls.append(("request", data))
        def makefile(self, *args, **kwargs):
            return self
        def readline(self, *args):
            return b"HTTP/1.1 200 OK\r\n"
        def read(self, amount=-1):
            return b""
        def close(self):
            pass

    monkeypatch.setattr(news.socket, "getaddrinfo",
                        lambda host, port, family=0, type=0:
                        [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "",
                          ("93.184.216.34", 80))])
    monkeypatch.setattr(news.socket, "create_connection",
                        lambda address, **k: (calls.append(("connect", *address)) or FakeSocket()))
    monkeypatch.setattr(news.http.client, "HTTPResponse", lambda sock: FakeResponse())
    got = news._get_user_feed("http://public.example/rss", timeout=2)
    assert got[0]["title"] == "Public"
    assert calls[0] == ("connect", "93.184.216.34", 80)
    assert b"Host: public.example\r\n" in calls[1][1]


def test_user_feed_https_uses_original_host_for_tls_and_http(monkeypatch):
    calls = []

    class Socket:
        def sendall(self, data):
            calls.append(("request", data))
        def close(self):
            pass

    class TLS:
        def wrap_socket(self, sock, server_hostname):
            calls.append(("sni", server_hostname))
            return sock

    class Response:
        status = 200
        def begin(self):
            pass
        def read(self, amount):
            return b"<rss><channel><item><title>Public</title></item></channel></rss>"
        def getheaders(self):
            return []

    def resolve(host, port, **kwargs):
        calls.append(("dns", host))
        return [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(news.socket, "getaddrinfo", resolve)
    monkeypatch.setattr(news.socket, "create_connection",
                        lambda address, **kwargs: (calls.append(("connect", address)) or Socket()))
    monkeypatch.setattr(news.ssl, "create_default_context", lambda: TLS())
    monkeypatch.setattr(news.http.client, "HTTPResponse", lambda sock: Response())

    assert news._get_user_feed("https://public.example/rss")[0]["title"] == "Public"
    assert calls[0] == ("dns", "public.example")
    assert calls[1] == ("connect", ("93.184.216.34", 443))
    assert calls[2] == ("sni", "public.example")
    assert b"Host: public.example\r\n" in calls[3][1]
    assert sum(call[0] == "dns" for call in calls) == 1


def test_user_feed_redirect_is_revalidated_and_bounded(monkeypatch):
    calls = []
    monkeypatch.setattr(news.socket, "getaddrinfo",
                        lambda host, port, family=0, type=0:
                        [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "",
                          ("127.0.0.1", 80))] if host == "127.0.0.1" else
                        [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "",
                          ("93.184.216.34", 80))])
    class FakeSocket:
        def sendall(self, data): calls.append(data)
        def close(self): pass
    class Redirect:
        status = 302
        def begin(self): pass
        def read(self, amount): return b""
        def getheaders(self): return [("Location", "http://127.0.0.1/private")]
    monkeypatch.setattr(news.socket, "create_connection", lambda *a, **k: FakeSocket())
    monkeypatch.setattr(news.http.client, "HTTPResponse", lambda sock: Redirect())
    try:
        news._get_user_feed("http://public.example/rss", timeout=2)
    except news.requests.RequestException:
        pass
    else:
        assert False
    assert len(calls) == 1


def test_user_feed_malformed_url_and_oversized_body_are_errors(monkeypatch):
    monkeypatch.setattr(news, "_get", lambda *a, **k: _fake_items())
    for url in ("http://example.test:bad/rss", "http://user@:80/rss",
                "http://[::1/rss",
                "http://example.test/a b"):
        items, errors = news.fetch_news("Bitcoin", "BTC", feeds=[url])
        assert len(items) == 10 and errors and "ناموفق بود" in errors[0]

    class Response:
        status = 200
        def begin(self): pass
        def getheaders(self): return []
        def read(self, amount): return b"x" * (news._USER_MAX_BYTES + 1)
    monkeypatch.setattr(news.socket, "getaddrinfo",
                        lambda host, port, family=0, type=0:
                        [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "",
                          ("93.184.216.34", port))])
    monkeypatch.setattr(news.socket, "create_connection", lambda *a, **k: type(
        "S", (), {"sendall": lambda self, data: None, "close": lambda self: None})())
    monkeypatch.setattr(news.http.client, "HTTPResponse", lambda sock: Response())
    try:
        news._get_user_feed("http://example.test/rss")
    except news.requests.RequestException:
        pass
    else:
        assert False


def test_user_feed_unicode_query_is_encoded_without_network(monkeypatch):
    sent = []
    monkeypatch.setattr(news.socket, "getaddrinfo",
                        lambda host, port, family=0, type=0:
                        [(news.socket.AF_INET, news.socket.SOCK_STREAM, 6, "",
                          ("93.184.216.34", port))])
    class Socket:
        def sendall(self, data): sent.append(data)
        def close(self): pass
    class Response:
        status = 200
        def begin(self): pass
        def getheaders(self): return []
        def read(self, amount): return b"<rss><channel/></rss>"
    monkeypatch.setattr(news.socket, "create_connection", lambda *a, **k: Socket())
    monkeypatch.setattr(news.http.client, "HTTPResponse", lambda sock: Response())
    news._get_user_feed("http://example.test/rss?q=سلام")
    assert b"%D8%B3%D9%84%D8%A7%D9%85" in sent[0]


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
