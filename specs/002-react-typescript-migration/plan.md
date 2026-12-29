# Implementation Plan: React + TypeScript frontend migration

**Branch**: `002-react-typescript-migration` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

## Summary
Replace the inline JavaScript/template frontend with a typed React application while keeping Flask and every existing API contract stable. First inventory current flows and freeze fixture-backed behavior, then add a frontend build/package path, migrate shared shell and each tab, switch Flask to serve the built artifact, and remove legacy frontend code only after parity checks.

## Technical Context
**Language/Version**: TypeScript with the repository-supported Node LTS; Python >=3.9 remains backend  
**Primary Dependencies**: React, React DOM, a repository-approved TypeScript build tool, test runner, and browser test tool; exact versions selected during implementation  
**Storage**: None; browser memory only, existing server TTL caches unchanged  
**Testing**: pytest plus TypeScript strict check, component tests, and fixture-backed browser smoke tests  
**Target Platform**: Flask-served browser application on desktop/mobile  
**Project Type**: Web application (existing Flask backend + React frontend)
**Performance Goals**: Preserve current first-load/request behavior; avoid blocking initial render and prevent duplicate/stale requests  
**Constraints**: Persian RTL UX, public API only, no network-dependent tests, preserve response shapes and packageable static assets  
**Scale/Scope**: One SPA shell and five existing tabs; all controls and documented flows

## Constitution Check
- **I. No Look-Ahead**: PASS — frontend only presents backend results; no signal/backtest logic moves to browser.
- **II. Pure Computation Modules**: PASS — Python analysis modules and layering remain unchanged; frontend performs presentation only.
- **III. Test-First Synthetic Data**: PASS — fixture/component/browser tests are planned before migration implementation; no Wallex network.
- **IV. Public API/Honest Output**: PASS — preserve disclaimers and existing public API; add no claims or secrets.
- **V. Persian UX/Errors**: PASS — preserve Persian strings, RTL, and status mappings; document any flow change.
- **VI. Simplicity**: JUSTIFIED — React/TypeScript is a deliberate frontend maintainability migration; no new backend framework or persistence layer. Keep one frontend and Flask service.

## Accessibility and parity continuation

Use synthetic, fixture-backed browser tests first for keyboard trendline
creation/clearing and explanation-dialog focus entry, containment, dismissal,
and restoration. Implement these as presentation-only React changes with no
new dependencies or backend calculation changes. Compare the major flows
against the legacy UI, record observed differences and untested scenarios by
priority, and retain the legacy default unless the parity gate is met.

## Project Structure
```text
specs/002-react-typescript-migration/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── frontend-api.md
└── tasks.md

frontend/
├── src/
│   ├── app/
│   ├── api/
│   ├── components/
│   ├── features/{upside,downside,analysis,portfolio,macro}/
│   ├── styles/
│   └── types/
└── tests/
```
The exact frontend root and generated build directory must match Python package-data and Flask serving conventions established in implementation.

## Complexity Tracking
| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Add a frontend toolchain | Strict typing, component isolation, deterministic browser tests, and maintainable migration | Extending inline JS preserves the current maintenance problem and cannot provide reliable type boundaries |
