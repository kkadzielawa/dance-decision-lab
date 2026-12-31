# Dance Decision Lab

Dance Decision Lab is a graph-based partner dance exploration app from the leader's perspective. Its canonical curriculum is version-controlled JSON, imported idempotently into Neo4j. FastAPI and Strawberry expose bounded graph queries; React and React Flow render an expandable local movement graph.

## Start the app

1. Install Docker Engine or Desktop with the Compose plugin.
2. Copy `.env.example` to `.env` and set a private `NEO4J_PASSWORD`.
3. Run `docker compose up --build -d`.
4. Open [http://localhost:5174](http://localhost:5174). GraphQL is at `http://localhost:8001/graphql`; API readiness is at `http://localhost:8001/readyz`.

The API validates and imports `knowledge/curriculum.json` when it starts. Neo4j data lives in the named `neo4j_data` volume. Application ports bind to localhost. The GraphQL API serves curriculum from Neo4j after import. Stop services with `docker compose down`; the named Neo4j data volume remains.

## Explore the curriculum

Choose Argentine Tango, West Coast Swing or Salsa On1. The graph starts from that dance's configured neutral state and expands around the selected state as you continue. Use the state and figure search, incoming and outgoing transition panels, graph zoom and pan, and the combination breadcrumb to explore.

The toolbar keeps **Draft exploration** and **Verified mode** visible. Draft exploration allows structurally complete, confirmed-compatible transitions and labels their editorial status. Unknown or unresolved requirements are indeterminate and cannot be followed. Verified mode only exposes transitions marked `VERIFIED`; none exist in the current seed, so it shows an empty state. The seeded movement descriptions have not been professionally validated.

## Curriculum and API

Edit `knowledge/curriculum.json`; it is the canonical data source. The Pydantic domain validator checks global identifiers, references, dance and timing boundaries, handhold topology, weight transfers and mandatory entry conditions. Neo4j stores one node per domain entity and explicit transition nodes between dance states.

Available GraphQL queries include `availableDances`, `states`, `figureFamilies`, `searchFigures`, `incomingTransitions`, `outgoingTransitions`, `transitionDetails`, `stateCompatibility`, `transitionCompatibility`, `transitionOptions`, `validPaths`, `curriculumVerificationStatus` and `graphIntegrityDiagnostics`.

Example:

```graphql
query ExploreTango {
  outgoingTransitions(stateId: "tango-neutral") {
    id name verificationStatus source { name } destination { name }
    figure { name }
    leaderAction { preparation action }
    followerResponse { expectedResponse }
    footworkSequence { leaderWeightTransfer followerWeightTransfer }
    timing
  }
}
```

## Checks

Backend development commands (from `backend/`):

```sh
python -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
KNOWLEDGE_FILE=../knowledge/curriculum.json python -m app.cli validate
pytest
ruff check app tests
mypy app
```

Frontend development commands (from `frontend/`):

```sh
npm ci
npm run typecheck
npm test
npm run build
```

Playwright runs against a separate Compose project with a temporary Neo4j database. Integration checks use another disposable Compose project and test database:

```sh
./scripts/test-e2e.sh
./scripts/test-integration.sh
```

Both scripts remove only their own temporary containers, network and volumes when they exit. Neither uses the app's persistent Neo4j volume.

## Phase 1 seed and validation status

The canonical seed contains 3 dance styles, 4 timing profiles, 9 figure families, 42 figures, 43 physical states and 65 transitions. Its expected imported graph has 426 nodes and 553 relationships, counting transition condition/action/response/footwork records. All 65 transitions are draft; no media or curriculum references were supplied.

See [architecture](docs/architecture.md), [domain model](docs/domain-model.md), [GraphQL schema guide](docs/graphql-schema.md), [curriculum verification report](docs/curriculum-verification.md), [graph integrity report](docs/graph-integrity-report.md), [runtime acceptance report](docs/runtime-acceptance.md) and [development roadmap](docs/development-roadmap.md) for validation and limits.
