# Specification: risk and reliability fixes

**Date:** 2026-12-29  
**Status:** Approved by user request

## User scenarios and acceptance

### P1 — Portfolio order and concentration safeguards
A user receives hypothetical positions within the advertised risk caps and exchange order minima. After any candidate is removed or quantities rounded down, no balanced or low-risk position exceeds its per-coin cap, and each position meets the exchange minimum quantity and notional. Money that cannot be allocated safely remains cash. The aggressive profile retains its documented concentration behavior.

### P1 — Faithful backtest risk
A daily strategy user sees maximum drawdown based on marked-to-market daily equity including open positions, not only realized trade outcomes. Completed-trade returns and final equity retain their current semantics.

### P2 — Resilient screening
One failed candle fetch or an invalid zero close is counted as a failed market without aborting the whole screen. Healthy markets still return results; failures in the overall markets endpoint still return an upstream error.

### P1 — Secure user-provided news feeds
A user may provide public HTTP(S) RSS feeds, but requests to loopback, private, link-local, reserved or other non-public addresses are refused, including redirects and DNS-rebinding paths. Failure is reported in Persian as for other unavailable feeds. Built-in news sources retain their existing behavior.

## Constraints
No network-dependent tests, no look-ahead, no secrets, no unnecessary dependency. Preserve public response shapes and Persian messages. No automatic trading or order execution is introduced.
