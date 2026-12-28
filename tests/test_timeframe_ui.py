from html.parser import HTMLParser

import pytest

from wallex_bot.app import app


class SelectOptions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.select = None
        self.options = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "select":
            self.select = attrs.get("id")
        elif tag == "option" and self.select:
            self.options.setdefault(self.select, []).append(attrs)

    def handle_endtag(self, tag):
        if tag == "select":
            self.select = None


@pytest.mark.parametrize("selector", ["uDays", "dDays", "pDays"])
def test_horizon_selectors_include_one_hour_without_changing_day_default(selector):
    html = app.test_client().get("/").get_data(as_text=True)
    parsed = SelectOptions()
    parsed.feed(html)
    options = parsed.options[selector]
    assert "1h" in [option.get("value") for option in options]
    assert "1" in [option.get("value") for option in options]  # one day remains distinct
    assert [option["value"] for option in options if "selected" in option] == ["7"]


def test_coin_timeframe_keeps_existing_one_hour_option():
    html = app.test_client().get("/").get_data(as_text=True)
    parsed = SelectOptions()
    parsed.feed(html)
    assert "60" in [option.get("value") for option in parsed.options["tf"]]
    assert "10" in [option.get("value") for option in parsed.options["tf"]]
    assert "disabled" in next(option for option in parsed.options["tf"] if option["value"] == "10")
