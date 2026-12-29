"""The single-page UI and the API documentation pages."""
import os
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, render_template, send_from_directory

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
    """Serve the legacy UI by default; React is an explicit opt-in."""
    if _react_enabled():
        spa_dir = Path(current_app.static_folder or "") / "spa"
        entrypoint = spa_dir / "index.html"
        if not entrypoint.is_file():
            return Response(
                "رابط کاربری React ساخته نشده است. ابتدا در پوشه frontend دستور npm ci و سپس npm run build را اجرا کنید.",
                status=503,
                mimetype="text/html",
            )
        return send_from_directory(spa_dir, "index.html")
    return render_template("index.html")


def _react_enabled() -> bool:
    """Return whether the opt-in React runtime flag is enabled."""
    return os.getenv("WALLEX_REACT_UI", "").strip().lower() in {"1", "true", "yes", "on"}


@bp.get("/openapi.json")
def openapi_spec():
    return jsonify(SPEC)


@bp.get("/docs")
def api_docs():
    """Interactive API reference rendered by Scalar (loaded from a CDN)."""
    return Response(SCALAR_HTML, mimetype="text/html")
