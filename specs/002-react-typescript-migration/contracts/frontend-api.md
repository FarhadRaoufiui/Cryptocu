# Frontend API Contract

The React client MUST call the existing Flask JSON endpoints with the existing HTTP methods, paths, query/body names, bounds, and response shapes. This document is a migration contract, not permission to alter backend APIs.

## Contract rules
- Normalize symbols exactly as the backend expects; do not duplicate signal logic in the client.
- Parse `{"error": "<Persian message>"}` for 400/404/422/502 and preserve the message.
- Treat non-2xx, invalid JSON, timeout, and abort as distinct internal states while showing safe Persian UX.
- Capture exact endpoint details and representative fixtures from `web/` routes during implementation.

## Required endpoint inventory
- Upside screen, including direction/settings and market results.
- Downside screen, using the same screen contract with `direction=down`.
- Symbol analysis.
- Portfolio profiles and budget.
- Macro data.
- Shared market/symbol list and any endpoint used by the current page.

## Compatibility
No route, parameter, status code, response field, or error-language change is allowed as part of this migration unless separately specified, tested, and documented.
