# Tasks: React + TypeScript frontend migration

**Input**: [Design documents](./)  
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/frontend-api.md

## Accessibility continuation
- [x] Add browser tests for keyboard creation and clearing of manual trendlines, then implement accessible controls.
- [x] Add browser tests for explanation-dialog focus entry, containment, dismissal and restoration, then implement the fix.
- [x] Compare main UI flows against the legacy UI, prioritize observed gaps and untested scenarios, and document the cutover decision.

## Current verification status

The legacy UI remains the default; React is opt-in while parity is incomplete.
Offline synthetic fixtures exercise all seven analysis endpoints, selected
legacy/React request flows, canvas rendering and basic desktop/mobile navigation.
An isolated installed wheel serves the SPA and shared assets. These checks do
not establish full visual, behavioral or accessibility parity. Keyboard
trendline selection and modal focus are exercised in Chromium; additional
assistive-technology, responsive, empty/error/edge-case and tab-by-tab
comparisons are still needed. See [parity-assessment.md](parity-assessment.md)
for prioritized gaps. No live Wallex validation or standalone frontend lint
command is included.

Latest continuation checks: TypeScript and the production build passed; 61
Vitest, 31 Chromium Playwright, and 317 pytest tests passed. The clean-source
snapshot built and the installed wheel served its referenced assets. These
tests use synthetic fixtures; canvas rendering is checked in Chromium because
jsdom has no canvas implementation.

## Phase 1: Setup
- [ ] T001 Inventory current `index.html`, tab templates, `static/js/app.js`, CSS, fonts, route handlers, and `docs/tabs/`; record exact flows and fixtures.
- [x] T002 [P] Initialize the pinned React/TypeScript frontend package and lockfile without changing backend behavior.
- [ ] T003 [P] Configure strict TypeScript, lint, production build, test runner, and browser test runner.
- [ ] T004 [P] Create fixture helpers and baseline snapshots for success, empty, loading, and Persian error payloads.

## Phase 2: Foundational (blocking)
- [ ] T005 Write typed API contract tests from `contracts/frontend-api.md` before implementing clients.
- [ ] T006 Implement shared API client, abort/latest-request handling, error mapping, and typed `RequestState`.
- [ ] T007 Implement app shell, RTL document setup, tab state, shared loading/error/empty/status components, and preserved font/style loading.
- [x] T008 Add Flask/package integration test proving the built frontend and assets are served after installation.

## Phase 3: User Story 1 — parity (P1)
### Tests first
- [ ] T009 [P] [US1] Add fixture-backed browser tests for upside and downside flows.
- [ ] T010 [P] [US1] Add fixture-backed browser tests for analysis and macro flows.
- [ ] T011 [P] [US1] Add fixture-backed browser tests for portfolio profiles and budget validation.
### Implementation
- [ ] T012 [P] [US1] Migrate shared tables/cards/charts and formatting without moving analytical computation.
- [ ] T013 [P] [US1] Migrate upside/downside features and existing controls.
- [ ] T014 [P] [US1] Migrate analysis, portfolio, and macro features.
- [ ] T015 [US1] Add stale-response, malformed-payload, timeout, and unmount handling.

## Phase 4: User Story 2 — accessible Persian responsive UX (P1)
- [ ] T016 [P] [US2] Write keyboard/focus and RTL accessibility tests before CSS/component changes.
- [ ] T017 [US2] Preserve responsive layouts, BYekan assets, mixed Persian/Latin rendering, and reduced-motion behavior.
- [ ] T018 [US2] Fix labels, semantics, focus order, status announcements, and mobile overflow based on test results.

## Phase 5: User Story 3 — maintainable typed delivery (P2)
- [ ] T019 [P] [US3] Add strict typed models for every captured API response and compile-time boundary tests.
- [ ] T020 [P] [US3] Add component tests for shared states and each feature's critical render paths.
- [x] T021 [US3] Configure production output and Flask integration; update package-data/build scripts and docs.
- [ ] T022 [US3] Update `docs/tabs/` for any changed request flow and add contributor frontend commands.

## Phase 6: Cutover and polish
- [ ] T023 Run parity checklist against all baseline fixtures; resolve regressions before deletion.
- [ ] T024 Remove legacy inline/template frontend code only after parity and package-serving checks pass.
- [ ] T025 Run frontend checks, browser checks, package check, and `pytest`; record results.

## Dependencies
- T001–T004 precede T005–T008.
- T005–T008 block feature work.
- T009–T015 precede T023; T016–T018 and T019–T022 may proceed after foundation in parallel.
- T023 blocks T024; T024–T025 are final cutover checks.
- Tests marked “first” must fail or be demonstrably incomplete before their implementation tasks.
