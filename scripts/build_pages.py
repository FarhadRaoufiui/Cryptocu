"""Build the static GitHub Pages site into ./site (landing page + Scalar API reference)."""
import json
import pathlib
import shutil

from wallex_bot.app import _SCALAR_HTML
from wallex_bot.openapi import SPEC

OUT = pathlib.Path("site")
shutil.rmtree(OUT, ignore_errors=True)
(OUT / "api").mkdir(parents=True)
(OUT / "openapi.json").write_text(json.dumps(SPEC, indent=2), encoding="utf-8")
(OUT / "api" / "index.html").write_text(
    _SCALAR_HTML.replace('data-url="/openapi.json"', 'data-url="../openapi.json"'), encoding="utf-8")
shutil.copytree("docs", OUT / "docs")
(OUT / ".nojekyll").write_text("")
(OUT / "index.html").write_text("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Wallex Bot</title>
<style>body{font-family:system-ui,sans-serif;max-width:42rem;margin:3rem auto;padding:0 1rem;line-height:1.6}
a.b{display:inline-block;margin:.25rem .5rem .25rem 0;padding:.5rem 1rem;border:1px solid #888;border-radius:6px;text-decoration:none}</style>
</head><body>
<h1>Wallex Bot</h1>
<p>A local Flask app that analyzes and screens crypto markets on the Wallex exchange using only its public API (no API key).
Output is statistical and technical-analysis signals, not financial advice.</p>
<p><a class="b" href="api/">API reference</a><a class="b" href="openapi.json">openapi.json</a>
<a class="b" href="https://github.com/Ershad95/Crypto">Source on GitHub</a></p>
<p>Run locally: <code>pip install -e .[dev]</code> then <code>wallex-bot</code>.</p>
</body></html>""", encoding="utf-8")
