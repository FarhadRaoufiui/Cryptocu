#!/usr/bin/env python3
"""Verify that a built wheel serves its SPA from an isolated installation.

Usage: python scripts/verify_wheel.py dist/wallex_bot-*.whl

The wheel is installed with --no-deps into a temporary target directory. Run
this with the project's test environment (which provides Flask); no network is
used by this check.
"""
from __future__ import annotations

import glob
import os
import subprocess
import sys
import tempfile
from pathlib import Path


CHECK = r"""
import os
from pathlib import Path
from wallex_bot.app import create_app
import wallex_bot

root = Path(wallex_bot.__file__).parent
entry = root / "static" / "spa" / "index.html"
assert entry.is_file(), entry
html = entry.read_text(encoding="utf-8")
assets = [p for p in html.split('"') if "/static/spa/" in p]
assert assets, "index.html contains no SPA asset references"
shared_assets = [p for p in html.split('"') if p.startswith("/static/") and "/static/spa/" not in p]
assert "/static/css/style.css" in shared_assets, "shared stylesheet is missing"
app = create_app()
app.config.update(TESTING=True)
client = app.test_client()
for asset in assets + shared_assets + ["/static/fonts/BYekan.woff", "/static/fonts/BYekan.ttf"]:
    response = client.get(asset)
    assert response.status_code == 200, (asset, response.status_code)
os.environ["WALLEX_REACT_UI"] = "1"
response = client.get("/")
assert response.status_code == 200
assert response.data == entry.read_bytes()
"""


def main() -> int:
    wheels = sys.argv[1:] or glob.glob("dist/*.whl")
    if len(wheels) != 1:
        raise SystemExit("usage: verify_wheel.py PATH_TO_ONE_WHEEL")
    wheel = Path(wheels[0]).resolve()
    if not wheel.is_file():
        raise SystemExit(f"wheel not found: {wheel}")
    with tempfile.TemporaryDirectory(prefix="wallex-wheel-") as directory:
        target = Path(directory) / "installed"
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(wheel)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(target)
        subprocess.run([sys.executable, "-c", CHECK], check=True, env=env, cwd=directory)
    print(f"verified isolated wheel: {wheel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
