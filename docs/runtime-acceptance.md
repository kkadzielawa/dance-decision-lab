# Runtime acceptance report

**Run date:** 2026-12-31  
**Scope:** Phase 1.1 runtime acceptance and domain integrity

## Environment and endpoints

The host shell does not provide `node`, `npm` or `python`; Docker Compose supplies the application runtimes. Host Docker is 29.10.2 with Compose 5.8.1. The stack uses Python 3.12.8, Node 22, Neo4j 5.26.5 Community, and a pinned Playwright 1.49.1 Chromium image for isolated end-to-end runs.

The local application is bound to loopback on alternate ports:

- UI: `http://localhost:5174`
- GraphQL API and readiness endpoint: `http://localhost:8001/graphql` and `http://localhost:8001/readyz`
- Neo4j Browser: `http://localhost:7475`
- Neo4j Bolt: `localhost:7688`

The end-to-end stack uses its own Compose project and disposable Neo4j volumes. Its cleanup trap removes the test containers, network and volumes when the run finishes.

## Acceptance results

- Backend unit and GraphQL tests: 24 passed, 1 integration test skipped in the service-free run.
- Disposable Neo4j integration test: passed separately; it imports the seed twice, checks stable counts and reads back seeded records after reconnect.
- Ruff: passed.
- Mypy: passed for 17 backend source files.
- Frontend TypeScript check: passed.
- Vitest: 6 passed.
- Vite production build: passed.
- Playwright: 11 passed. Coverage includes Tango, West Coast Swing and Salsa On1 navigation, handhold and timing constraints, Draft/Verified separation, details, undo/reset, reload, a basic accessibility audit, and browser console/page errors.
- Neo4j restart: the API became ready after restart and graph diagnostics still returned the seeded graph.
- Local UI and API health checks: passed on ports 5174 and 8001.

## Limits

The browser accessibility check is a focused smoke audit for named controls, labeled inputs, image alt attributes and a main landmark; it is not a full WCAG audit. All 65 transitions remain Draft and Verified mode is empty. The seed lacks dedicated Tango pivot-preparation and collection states and a Salsa cross-body preparation state. Automated structural and runtime checks do not replace instructor review or source verification.

## Verdict

**Phase 1.1 runtime acceptance: passed.** The app is running locally at `http://localhost:5174`. No Phase 2 work was started.
