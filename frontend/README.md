# React/TypeScript migration — work in progress

This frontend is **not yet a replacement for the Flask UI**. Flask serves the
existing interface at `/` by default. React is available for evaluation only
through `WALLEX_REACT_UI=1`; do not make it the production default until the
parity checks in `specs/002-react-typescript-migration/tasks.md` are complete.

Requires Node.js 22.22.2 or newer and Python as described in the root README.
In one terminal start Flask on `127.0.0.1:5000`; in another:

```sh
cd frontend
npm ci
npm run dev
```

Vite proxies `/api`, `/static`, and `/docs` to the Flask server. The development
server is not a production server. The build command emits ignored files into
`src/wallex_bot/static/spa/`. To exercise the same-origin Flask integration:

```sh
npm run build
cd ..
WALLEX_REACT_UI=1 wallex-bot
```

An absent build produces a Persian 503 response instead of falling back.
Build the frontend *before* building a Python wheel so the generated SPA assets
are included. Remove the generated `build/` directory before rebuilding the
wheel so setuptools cannot retain obsolete hashed assets. From the repository
root, verify a built wheel in isolation with
`python scripts/verify_wheel.py path/to/wallex_bot-*.whl`.

```sh
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

The browser tests intercept API traffic and use synthetic data; they do not
establish full feature or visual parity. Manual trendlines support keyboard
selection and the explanation/filter dialogs manage focus. Before cutover,
complete contract and malformed-response coverage, assistive-technology and
responsive checks, and the remaining tab-by-tab comparisons described in
`specs/002-react-typescript-migration/parity-assessment.md`. Keep the existing
risk warnings and hypothetical-short limitations visible.
