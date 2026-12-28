from html.parser import HTMLParser

from wallex_bot.app import app


class LayoutParser(HTMLParser):
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img",
                 "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.nodes = {}
        self.order = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.nodes[attrs["id"]] = tuple(self.stack)
            self.order.append(attrs["id"])
        if tag not in self.VOID_TAGS:
            self.stack.append(attrs.get("id"))

    def handle_endtag(self, tag):
        if tag not in self.VOID_TAGS:
            self.stack.pop()


def test_landing_reports_follow_analysis_controls_and_are_inside_analysis_tab():
    parser = LayoutParser()
    parser.feed(app.test_client().get("/").get_data(as_text=True))

    assert "analysisTab" in parser.nodes["landingSummary"]
    for control in ("f", "chips", "ichOpts", "newsOpts", "sections"):
        assert parser.order.index(control) < parser.order.index("landingSummary")
    assert "landingSummary" in parser.nodes["macroHeadlines"]
    assert "buyVolume" not in parser.nodes
    assert "sellVolume" not in parser.nodes
