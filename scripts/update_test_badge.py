"""Run the test suite and write its live status badge into README.md.

Usage:  python scripts/update_test_badge.py

Runs pytest, parses the summary line (e.g. "182 passed in 0.73s") and rewrites
every block between the TEST_STATUS markers in README.md with a shields.io
badge and the date of the last run. Exits with pytest's return code.
"""
import datetime
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
START = "<!-- TEST_STATUS:START -->"
END = "<!-- TEST_STATUS:END -->"
COUNT_RE = re.compile(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed)\b")


def run_pytest():
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT,
                          capture_output=True, text=True)
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def parse_counts(output):
    """Counts from the last summary line that has them (e.g. '2 failed, 180 passed in 1.2s')."""
    counts = {}
    for line in reversed(output.strip().splitlines()):
        found = COUNT_RE.findall(line)
        if found:
            for n, kind in found:
                kind = "error" if kind == "errors" else kind
                counts[kind] = int(n)
            break
    return counts


def badge(counts):
    if not counts:
        return "![tests](https://img.shields.io/badge/tests-unknown-lightgrey)", "no test result"
    parts = [f"{n} {kind}" for kind, n in counts.items()]
    if counts.get("failed") or counts.get("error"):
        color = "red"
    elif counts.get("skipped") or counts.get("xfailed"):
        color = "yellow"
    else:
        color = "brightgreen"
    message = ", ".join(parts)
    url = f"https://img.shields.io/badge/tests-{quote(message)}-{color}"
    return f"![tests]({url})", message


def update_readme(badge_md, summary):
    text = README.read_text(encoding="utf-8")
    block = (f"{START}\n{badge_md}\n"
             f"Last run: {datetime.date.today().isoformat()} — {summary}\n{END}")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(text):
        raise SystemExit(f"markers not found in {README}")
    README.write_text(pattern.sub(lambda _m: block, text), encoding="utf-8")


def main():
    rc, output = run_pytest()
    badge_md, summary = badge(parse_counts(output))
    update_readme(badge_md, summary)
    print(f"README updated: {summary}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
