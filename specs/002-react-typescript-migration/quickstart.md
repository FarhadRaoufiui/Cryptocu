# Quickstart

## Development
1. Install the Python package and existing dev dependencies: `pip install -e .[dev]`.
2. Run `npm ci` in `frontend/`, then `npm run build`.
3. The existing UI remains the default. Set `WALLEX_REACT_UI=1` to evaluate the built React UI through Flask.
4. To package the SPA, build it before making the wheel, remove any stale generated `build/` directory, and run `python scripts/verify_wheel.py path/to/wheel.whl`.
5. Exercise all five tabs with fixture or local backend data.

## Required checks
- TypeScript strict check.
- Frontend production build; no standalone lint command is configured.
- Component/unit tests with fixtures only.
- Browser smoke/accessibility tests at desktop and mobile widths.
- `pytest`.
- Package/build check proving generated assets, HTML, CSS, JS, and BYekan font are served after installation.

## Cutover verification
For each tab, verify initial load, valid request, loading, empty, Persian API error, upstream failure, refresh, and out-of-order response. Compare against the pre-migration fixture baseline before removing legacy templates/scripts.
