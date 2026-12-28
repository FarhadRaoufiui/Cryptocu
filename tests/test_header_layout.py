from wallex_bot.app import app
from test_landing_layout import LayoutParser


def test_tabs_are_in_header_and_subtitle_is_removed():
    html = app.test_client().get("/").get_data(as_text=True)
    parser = LayoutParser()
    parser.feed(html)
    assert "siteHeader" in parser.nodes["mainTabs"]
    assert html.count('id="mainTabs"') == 1
    assert "ایچیموکو، اخبار، الگوها، پیش‌بینی و خطوط روند با داده‌ی زنده" not in html
    assert "تحلیل بازار والکس" in html
