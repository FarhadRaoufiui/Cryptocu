# React/TypeScript migration — work in progress

This frontend is **not yet a replacement for the Flask UI**. Flask continues
to serve the existing interface at `/`. Do not deploy this implementation as
the production interface until the parity and package checks in
`specs/002-react-typescript-migration/tasks.md` are complete.

Requires Node.js 22.22.2 or newer and Python as described in the root README.
In one terminal start Flask on `127.0.0.1:5000`; in another:

```sh
cd frontend
npm ci
npm run dev
```

Vite proxies `/api`, `/static`, and `/docs` to the Flask server. The development
server is not a production server. The build command emits ignored files into
`src/wallex_bot/static/spa/`; neither Flask serving nor Python distribution
packaging has been switched to those files.

```sh
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Before cutover, complete typed API models and validation, fixture-backed
coverage of all existing flows and charts, stale-request and accessibility
checks, mobile/desktop browser parity checks, and the Flask/wheel integration.
Keep the existing risk warnings and hypothetical-short limitations visible.
