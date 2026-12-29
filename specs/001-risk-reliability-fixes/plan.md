# Plan: risk and reliability fixes

## Design
- Apply capital-relative caps during and after filtering portfolio positions; keep unallocatable capital in reserve. Verify exchange minima after quantity rounding.
- Build the daily equity curve from each day's closing mark-to-market value for open positions, consistent with existing fee/slippage assumptions, without changing realized trade calculations.
- Validate non-positive closes and handle per-market request exceptions within the screening worker.
- Protect untrusted RSS requests against non-public IPv4/IPv6, redirects and DNS rebinding by enforcing validation at actual connection; preserve existing trusted feed fetching and report failures through existing error paths.
- Update relevant Persian tab documentation when behavior/request handling changes.

## Constitution check
- I: Marks use only current and prior candles; no look-ahead.
- II: Portfolio and backtest remain pure; screening remains at existing data-fetch boundary.
- III: Write synthetic, network-free regression tests before implementation; isolate transport via test doubles where needed.
- IV: Keep historical statistics and hypothetical nature explicit; no private API.
- V: Preserve Persian errors and HTTP response shapes.
- VI: Reuse existing modules and standard library, with no new dependencies.
