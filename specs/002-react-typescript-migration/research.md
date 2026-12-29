# Research: React + TypeScript migration

## Existing baseline
- Flask serves `src/wallex_bot/templates/index.html` and tab templates, with behavior in `src/wallex_bot/static/js/app.js` and styles in `src/wallex_bot/static/css/style.css`.
- Package data currently includes HTML, fonts, CSS, and JS; any build output must be included or served from a deliberate, tested location.
- Backend routes are the contract. `docs/tabs/*.md` records per-tab request flows.
- Current UI is a single page; `showTab()` controls tab selection and loading. Preserve this user model rather than introducing client-side routing.

## Decisions to make during implementation
1. Use the repository's supported Node LTS and lockfile package manager; pin tool versions.
2. Prefer a small React/TypeScript build with a single browser entry and relative asset paths compatible with Flask.
3. Keep API calls in typed modules and use fixture responses for tests.
4. Keep charts/rendering behavior equivalent; do not move calculations from Python into TypeScript.
5. Build into a package-served static directory and verify `pip install -e .` plus a non-editable package build.

## Risks and mitigations
- **Asset path mismatch**: add packaged-build smoke test and Flask test-client check.
- **Behavior drift**: capture fixture snapshots and compare each tab's success/error/empty states before deleting legacy files.
- **Race conditions**: use request identity/abort semantics and test out-of-order completion.
- **RTL regressions**: retain existing CSS/font assets and add keyboard/viewport checks.
