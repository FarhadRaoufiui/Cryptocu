# Wallex Bot Constitution

## Core Principles

### I. No Look-Ahead (NON-NEGOTIABLE)
Every indicator, pivot, signal and backtest at index `i` MUST use only candles up to `i`. Pivots need `k` confirming candles after them. Any new signal MUST be verifiable by cutting candles at a past date (as the `scripts/*_check.py` tools do). A signal that cannot be backtested without look-ahead MUST NOT ship.

### II. Pure Computation Modules
Analysis logic lives in modules that take candle lists (`{t,o,h,l,c,v}`, oldest first) and return dicts. They MUST NOT perform I/O or touch the network. Routes in `web/` only validate parameters, fetch data via `wallex_client`, call these modules and return JSON. Respect the layering: higher modules import lower ones, never the reverse (`wallex_client` → `ichimoku` → `signal_engine` → `forecast`/`trendlines`/`price_action`/`candle_patterns`/`news` → `upside` → `portfolio`).

### III. Test-First on Synthetic Data
Every new rule or behaviour MUST have a pytest unit test written before the implementation, on synthetic data. Tests MUST NOT hit the network. Only `news` may use monkeypatching (`_collect`/`_get`). A spec's acceptance scenarios map to tests.

### IV. Public API Only, Honest Output
Only Wallex's public API is used (no API key, no secrets). Output is statistical and technical-analysis signals, never financial advice, and the UI MUST NOT imply otherwise. Reported hit rates and backtest results MUST be calibrated on historical data, not asserted.

### V. Persian UX, Consistent Errors
The UI and all user-facing error messages are in Persian. Errors return `{"error": "<Persian message>"}` with 400 (bad parameter), 404 (unknown symbol), 422 (bad data/value) or 502 (Wallex unreachable). User-supplied parameters MUST be bounded (e.g. `PARAM_LIMITS`). Symbols pass through `normalize()`.

### VI. Simplicity
Prefer the existing structure: blueprints in `web/`, in-memory `TTLCache` owned by the route module, a single-page `templates/index.html` with inline JS, `templates/` and `static/` kept inside the package. No new dependency, persistence layer or framework without a justified need recorded in the plan's Complexity Tracking.

## Constraints

- Python `src` layout, package `wallex_bot`, installed with `pip install -e .[dev]`.
- Server state is in-memory only and resets on restart; do not rely on it for correctness.
- Research and CLI tools go in `scripts/` and write only to git-ignored `results/`.
- Documentation of per-tab flows is in Persian under `docs/tabs/`; update it when a tab's request flow changes.

## Development Workflow (Spec-Driven)

Non-trivial features and behaviour changes follow spec-kit:
`/speckit-specify` → (`/speckit-clarify`) → `/speckit-plan` → `/speckit-tasks` → (`/speckit-analyze`) → `/speckit-implement`.
Specs live in `specs/<NNN-feature>/`. Specs describe what and why (user-facing, may be written in Persian or English); plans carry the technical design and MUST include a Constitution Check against the principles above. Trivial fixes (typos, one-line bug fixes, style tweaks) may skip the full flow. `pytest` MUST pass before a change is considered done.

## Governance

This constitution supersedes other practices. Amendments are made through `/speckit-constitution`, with a version bump and a note of what changed. Every plan and PR review verifies compliance; deviations MUST be justified in the plan. `CLAUDE.md` holds runtime guidance for the agent.

**Version**: 1.0.0 | **Ratified**: 2026-12-29 | **Last Amended**: 2026-12-29
