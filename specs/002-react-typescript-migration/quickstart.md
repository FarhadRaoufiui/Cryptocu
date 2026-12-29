# Quickstart

## Development
1. Install the Python package and existing dev dependencies: `pip install -e .[dev]`.
2. Install the pinned frontend dependencies from the chosen frontend root using the committed lockfile.
3. Start the frontend dev server and Flask app using the commands documented in the final package setup.
4. Open the Flask-served page and exercise all five tabs with fixture or local backend data.

## Required checks
- TypeScript strict check.
- Frontend lint and production build.
- Component/unit tests with fixtures only.
- Browser smoke/accessibility tests at desktop and mobile widths.
- `pytest`.
- Package/build check proving generated assets, HTML, CSS, JS, and BYekan font are served after installation.

## Cutover verification
For each tab, verify initial load, valid request, loading, empty, Persian API error, upstream failure, refresh, and out-of-order response. Compare against the pre-migration fixture baseline before removing legacy templates/scripts.
