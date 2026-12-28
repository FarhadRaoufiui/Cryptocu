"""Regression checks for the search suggestion's JavaScript behavior."""
import shutil
import subprocess
from pathlib import Path

import pytest


def test_search_suggestion_runs_direct_analysis():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    script = Path(__file__).with_name("search_suggestion_check.cjs")
    subprocess.run([node, str(script)], check=True, timeout=30)
