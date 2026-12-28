"""The single-page UI and the API documentation pages."""
from flask import Blueprint, Response, jsonify, render_template

from wallex_bot.openapi import SPEC

bp = Blueprint("pages", __name__)

SCALAR_HTML = """<!doctype html>
<html>
<head>
  <title>Wallex Bot API</title>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
</head>
<body>
  <script id="api-reference" data-url="/openapi.json"></script>
  <script src="https://cdn.jsdelivr.net/npm/@scalar/api-reference"></script>
</body>
</html>"""


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/openapi.json")
def openapi_spec():
    return jsonify(SPEC)


@bp.get("/docs")
def api_docs():
    """Interactive API reference rendered by Scalar (loaded from a CDN)."""
    return Response(SCALAR_HTML, mimetype="text/html")
