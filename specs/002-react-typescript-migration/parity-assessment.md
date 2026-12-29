# React migration: parity assessment

## Cutover decision

Keep the legacy interface as the default. The comparisons below use synthetic
fixtures and do not establish complete behavioral, visual, accessibility or
live-market parity. React remains an explicit evaluation opt-in.

## Verified gaps to prioritize

| Priority | Area | Evidence and impact | Next verification or fix |
|---|---|---|---|
| P1 | Analysis coin entry | In the legacy UI, Enter in the search field adds a coin without submitting; React submits the form and starts analysis (`static/js/app.js`, `AnalysisControls.tsx`). This changes a common multi-coin workflow and can start requests earlier than expected. | Match or explicitly approve the interaction; compare keyboard entry, chip removal, suggestion selection and in-flight requests in both UIs. |
| P1 | Screener and portfolio methodology | Legacy `templates/tabs/{upside,downside,portfolio}.html` and `static/js/app.js` expose detailed filter, position-sizing, reserve and risk methodology. React `Screen.tsx` and `Portfolio.tsx` shorten that explanation substantially. General warnings remain, but a user cannot inspect all the same caveats or selection rules. | Restore or explicitly approve the omitted material; compare the displayed guidance and risk disclosures for every direction and filter. |
| P2 | Screener headers and empty-state detail | Legacy `loadScreen` includes USDT units, horizon and direction in headings, and explains the empty result; React shortens these (`Screen.tsx`). React repeats a percentage after some target prices. | Compare contextual labels and empty states for each horizon and direction; preserve clarity on mobile. |
| P2 | Price-display precision | Legacy portfolio `fmtPrice` preserves significant digits for very small prices; the legacy screener's separate `fmt` can round a nonzero price to zero. React previously rounded even more aggressively in some places. React now uses significant digits for both as a deliberate safety improvement, not identical screener output. | Keep the small-price regression tests and compare further formatting edge cases before cutover. |
| P2 | Browser/API edge cases | Current comparisons do not exhaust stale-response races, malformed/partial data, source/feed settings, all filter combinations or keyboard and responsive behavior for every main flow. | Expand cross-implementation tests, distinguishing intentional safety improvements from regressions. |

## What has been compared

- Shared fixture-backed analysis rendering for all seven methods; two coins
  and two methods with a partial provider error retain their context.
- Populated upside/downside rows: price, score, RSI and selected forecast
  columns; downside query parameters; three USDT portfolio profiles and
  selected position values; provider errors for screens, portfolio and macro.
- Earlier comparisons cover the Ichimoku request, hourly screener query,
  hypothetical short warning and macro refresh. They are representative
  scenarios, not exhaustive parity tests.
- React's protection from stale responses and its explicit stale macro-data
  warning are intentional safety differences, not proof of legacy parity.
- The chart keyboard workflow and native explanation/filter dialogs were
  checked in Chromium, including focus containment and return. This is not
  a substitute for screen-reader or cross-browser testing.

See `frontend/tests/e2e/*parity.spec.ts` for the executable fixture-backed
comparisons. No test should be interpreted as a recommendation to trade.
