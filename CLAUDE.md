# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A local Flask app that analyzes and screens crypto markets on the Wallex exchange, using only Wallex's public API (no API key). The UI and all user-facing error messages are in Persian. Output is statistical and technical-analysis signals, not financial advice.

## Commands

`src` layout; the package is `wallex_bot` and must be installed (or `src` on `PYTHONPATH`) for scripts to import it.

```bash
pip install -e .[dev]                  # install package + pytest
wallex-bot                             # run server on http://127.0.0.1:5000 (or: python -m wallex_bot)
pytest                                 # all tests (pytest config lives in pyproject.toml)
pytest tests/test_upside.py::test_name # single test
python -m wallex_bot.backtest [SYMBOL ...]   # Ichimoku backtest
python scripts/pattern_backtest.py [SYMBOL ...]
```

`scripts/` holds CLI and research tools (`check.py`, `weekly_check.py`, `multi_window_check.py`, `signal_compare.py`, ...). They call the live Wallex API and write caches/outputs to `results/` (git-ignored, relative to the current directory, so run from the repo root). There is no linter configured. Tests are pure unit tests on synthetic data; none hit the network.

## Workflow: spec-driven development (spec-kit)

Non-trivial features and behaviour changes go through [spec-kit](https://github.com/github/spec-kit) before any code is written. Project principles are in `.specify/memory/constitution.md`; read it first. Skills live in `.claude/skills/`, templates and scripts in `.specify/`, and each feature gets `specs/<NNN-feature>/` (spec.md, plan.md, tasks.md).

1. `/speckit-specify` — what and why, no tech choices
2. `/speckit-clarify` (optional) — resolve ambiguity before planning
3. `/speckit-plan` — technical design, with a Constitution Check
4. `/speckit-tasks` — ordered tasks; tests come before implementation
5. `/speckit-analyze` (optional) — cross-artifact consistency
6. `/speckit-implement` — execute the tasks, run `pytest`

Trivial fixes (typos, one-line bugs, style tweaks) may skip this flow. If a change alters a tab's request flow, update `docs/tabs/` too.

## Architecture

`app.py` builds the Flask app from blueprints in `web/`; those routes validate parameters, fetch data through `wallex_client`, call pure computation modules, and return JSON. Nearly all logic is in modules that take candle lists and return dicts, which is why tests need no mocking (except `news`, which monkeypatches `_collect`/`_get`). Candles are `{t,o,h,l,c,v}` dicts, oldest first.

Layering of the computation modules (higher ones import lower ones):

- `wallex_client` → raw markets and candles (`/v1/markets`, `/v1/udf/history`). Valid timeframes: `1, 15, 60, 240, 480, 720, 1D, 2D, 3D`.
- `ichimoku` → raw indicator; `signal_engine` → turns it into a bullish/bearish/neutral verdict plus a calibrated historical hit rate (`verdict_probability`). Period parameters are user-supplied and bounded by `PARAM_LIMITS`.
- `forecast` (bootstrap 7-day bands), `trendlines` (pivots), `price_action` (structure, levels, sweeps; reuses `trendlines.pivots`), `candle_patterns`, `news`.
- `upside` combines verdict, hit rate, forecast, RSI and price action into a screen across all markets. The "losers" tab is the same code with `direction="down"`, not a separate module.
- `portfolio` builds three buy portfolios (aggressive, balanced, low-risk) from the `upside` screen and a budget, sized to each market's `stepSize`, `minNotional` and `minQty`.
- `daily_strategy` and `backtest` are a separate research path (EMA200/ADX/Donchian strategy; Ichimoku backtest) exposed through `/api/v1/daily-strategy`.

Design rule used throughout: **no look-ahead**. Every indicator, pivot and backtest at index `i` uses only candles up to `i` (pivots need `k` confirming candles after them). Preserve this when adding signals; the `scripts/*_check.py` tools backtest the app's own screen by cutting candles at a past date.

Frontend is a single page, `templates/index.html`, with inline JS; `showTab()` switches tabs and triggers loading for the screen and portfolio tabs. Flask finds `templates/` and `static/` relative to `app.py`, so keep them inside the package.

Server-side state is in-memory `TTLCache` objects (`cache.py`) owned by their route modules: screens and portfolio in `web/screens.py` (keyed by request settings, 300 s), macro in `web/macro_routes.py`, the symbol list in `web/common.py` (600 s). They reset on restart. The first uncached screen takes about 15 s because it fetches candles for every market in a thread pool.

Symbols go through `normalize()` in `app.py` (`btc` → `BTCUSDT`). Errors return `{"error": "<Persian message>"}` with 400 (bad parameter), 404 (unknown symbol), 422 (bad data/value) or 502 (Wallex unreachable).

Per-tab request flows are documented in Persian in `docs/tabs/`; candlestick pattern rules and backtest results are in `docs/candlestick-patterns.md`.
