from html.parser import HTMLParser

from wallex_bot.app import app


class FilterMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_dialog = False
        self.in_search = False
        self.dialog = None
        self.trigger = None
        self.options = []
        self.buttons = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "dialog" and attrs.get("id") == "filterDialog":
            self.in_dialog = True
            self.dialog = attrs
        if tag == "div" and attrs.get("class") == "coin-search":
            self.in_search = True
        if tag == "button" and attrs.get("id") == "filterOpen":
            self.trigger = (self.in_search, attrs)
        if self.in_dialog and tag == "input" and attrs.get("name") == "opt":
            self.options.append(attrs)
        if self.in_dialog and tag == "button":
            self.buttons[attrs.get("id")] = attrs

    def handle_endtag(self, tag):
        if tag == "dialog" and self.in_dialog:
            self.in_dialog = False
        if tag == "div" and self.in_search:
            self.in_search = False


def test_analysis_filters_are_accessible_and_grouped_in_dialog():
    markup = FilterMarkup()
    markup.feed(app.test_client().get("/").get_data(as_text=True))
    assert markup.trigger[0]
    assert markup.trigger[1]["type"] == "button"
    assert markup.trigger[1]["aria-controls"] == "filterDialog"
    assert markup.dialog["aria-labelledby"] == "filterTitle"
    assert {item["value"] for item in markup.options} == {"ich", "news", "pat", "fc", "tl", "pa", "adv"}
    assert [item["value"] for item in markup.options if "checked" in item] == ["ich"]
    assert all(markup.buttons[button]["type"] == "button"
               for button in ("filterSave", "filterCancel", "filterClose"))
