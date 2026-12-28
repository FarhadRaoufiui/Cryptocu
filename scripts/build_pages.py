"""Build the static GitHub Pages site into ./site (landing page + Scalar API reference)."""
import json
import pathlib
import shutil

from wallex_bot.web.pages import SCALAR_HTML as _SCALAR_HTML
from wallex_bot.openapi import SPEC

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site"
shutil.rmtree(OUT, ignore_errors=True)
(OUT / "api").mkdir(parents=True)

(OUT / "openapi.json").write_text(json.dumps(SPEC, indent=2), encoding="utf-8")
(OUT / "api" / "index.html").write_text(
    _SCALAR_HTML.replace('data-url="/openapi.json"', 'data-url="../openapi.json"'), encoding="utf-8")
shutil.copy(ROOT / "scripts" / "pages" / "index.html", OUT / "index.html")
shutil.copytree(ROOT / "src" / "wallex_bot" / "static" / "fonts", OUT / "static" / "fonts")
shutil.copytree(ROOT / "docs", OUT / "docs")
(OUT / ".nojekyll").write_text("")
