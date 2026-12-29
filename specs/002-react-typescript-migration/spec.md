# Feature Specification: React + TypeScript frontend migration

**Feature Branch**: `002-react-typescript-migration`  
**Created**: 2026-12-29  
**Status**: Draft

## User Scenarios & Testing

### User Story 1 - Preserve the existing analysis experience (Priority: P1)
As a Persian-speaking trader/researcher, I can use every existing screen (upside, downside, analysis, portfolio, and macro) after the frontend migration, with the same controls, results, loading states, errors, and disclaimers.

**Why this priority**: The migration must not change the product's user-visible behavior or analytical meaning.

**Independent Test**: Run the app against recorded API fixtures and complete each tab's documented request flow; compare response rendering and error states with the current UI.

**Acceptance Scenarios**:
1. Given the app is loaded, when a user switches tabs and submits valid settings, then the corresponding existing API request is made and its result is rendered in Persian.
2. Given an API response with `{"error": ...}`, when the request completes, then the Persian error is shown without an uncaught frontend exception.
3. Given a slow request, when the user interacts with the screen, then a loading state is shown and stale results are not presented as the new request's result.

### User Story 2 - Maintain accessible, responsive Persian UX (Priority: P1)
As a user on desktop or mobile, I can read RTL content, operate keyboard controls, and understand charts/tables and status messages.

**Independent Test**: Exercise keyboard-only navigation and viewport widths covering mobile and desktop using browser tests and accessibility checks.

**Acceptance Scenarios**:
1. Given any supported viewport, when the user navigates the page, then layout remains usable without horizontal clipping of primary controls.
2. Given a keyboard user, when focus moves through controls, then focus is visible, order is logical, and tab changes are operable.
3. Given Persian data and errors, when rendered, then document direction, labels, number formatting, and font remain consistent with the current app.
4. Given a keyboard user, when drawing or clearing manual trendlines, then the user can select two meaningful points without a pointer and perceive the selection and resulting lines.
5. Given an explanation dialog, when it opens, then focus moves into it, remains within it until dismissal, and returns to its opener after dismissal.

### User Story 3 - Enable maintainable typed frontend development (Priority: P2)
As a maintainer, I can change frontend features in isolated typed components with repeatable checks and without embedding application logic in a server template.

**Independent Test**: Run type-check, lint/build checks, unit/component tests, and browser smoke tests from a documented clean checkout.

**Acceptance Scenarios**:
1. Given a clean checkout, when the documented frontend checks run, then they complete deterministically without network access.
2. Given a malformed or changed API payload, when code is type-checked and tested, then the boundary reports a controlled state rather than silently accepting invalid data.

## Edge Cases
- Wallex is unavailable, times out, or returns a non-JSON response.
- One request finishes after a newer request or the component is unmounted.
- Empty arrays, missing optional fields, invalid numeric values, and partial market data.
- Browser refresh, direct navigation, reduced-motion preference, narrow viewport, and right-to-left text mixed with Latin symbols.
- Existing static font assets and Persian messages must remain packageable with the Python distribution.

## Requirements

### Functional Requirements
- **FR-001**: The system MUST migrate the existing single-page frontend to React and TypeScript without changing backend routes, request parameters, response shapes, or analytical calculations.
- **FR-002**: The system MUST preserve all current tabs, controls, table/chart displays, disclaimers, loading states, empty states, and Persian user-facing errors documented in `docs/tabs/`.
- **FR-003**: The system MUST centralize typed API clients and validate/normalize API boundaries sufficiently to handle malformed payloads safely.
- **FR-004**: The system MUST prevent stale asynchronous responses from overwriting newer state and MUST handle cancellation/unmounts.
- **FR-005**: The system MUST preserve RTL layout, BYekan/font packaging, responsive behavior, and accessible keyboard/focus semantics.
- **FR-006**: The system MUST provide reproducible commands for type-checking, linting, production build, unit/component tests, and browser smoke tests; tests MUST use fixtures and MUST NOT call Wallex.
- **FR-007**: The system MUST retain Flask's serving/packaging contract, or document and test any minimal static-asset serving change required by the migration.
- **FR-008**: The system MUST not introduce trading, secrets, look-ahead, or financial-advice claims.
- **FR-009**: The system MUST update Persian tab-flow documentation when request flow or visible behavior changes.

### Key Entities
- **Frontend view state**: active tab, controls, request lifecycle, data, error, and empty/loading state.
- **API contract**: typed representation of existing endpoint inputs and JSON outputs, including Persian error responses.
- **Analysis presentation model**: view-specific transformed data for tables, cards, charts, and portfolio allocations; no new analytical computation.

## Success Criteria
- **SC-001**: All existing tab request flows pass fixture-backed browser smoke tests with no regression in success, empty, loading, or error rendering.
- **SC-002**: Production frontend build and TypeScript strict check pass from a clean checkout.
- **SC-003**: No frontend test requires network access or an API key.
- **SC-004**: Keyboard and responsive checks pass for the primary flows at mobile and desktop widths.
- **SC-005**: Existing Python test suite remains green and the packaged Flask app serves the migrated frontend and font assets.

## Assumptions
- Backend API behavior is the source of truth and remains in Flask/Python.
- Existing HTML/CSS/JS and `docs/tabs/` are the behavior baseline.
- A standard Node package manager/toolchain may be added, but exact versions and bundler are selected in the plan.
- Migration is an incremental cutover within this repository, not a separate service.
