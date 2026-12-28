"""Local web app: type a coin, get a technical outlook for it.

Run:  wallex-bot   (or: python -m wallex_bot)   then open http://127.0.0.1:5000

The HTTP layer is split into Flask blueprints under `wallex_bot.web`; the analysis itself lives in the
sibling modules, which take candle lists and return plain dicts.
"""
from flask import Flask

from wallex_bot.web import coin, macro_routes, news_routes, pages, screens
from wallex_bot.web.common import register_errors

BLUEPRINTS = (pages.bp, coin.bp, news_routes.bp, screens.bp, macro_routes.bp)


def create_app():
    app = Flask(__name__)
    register_errors(app)
    for bp in BLUEPRINTS:
        app.register_blueprint(bp)
    return app


app = create_app()


def main():
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
