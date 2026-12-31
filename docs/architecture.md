# Architecture

Dance Decision Lab is a modular monolith. FastAPI owns application startup and readiness, Strawberry serves GraphQL, the official asynchronous Neo4j driver reads the runtime graph, and `knowledge/curriculum.json` is the canonical source. Startup validates the JSON and runs an idempotent importer. The local Compose deployment persists Neo4j in a named volume.

React and TypeScript provide the leader-centric explorer. React Flow renders the currently expanded neighborhood. Search, incoming and outgoing transitions, transition details, compatibility, editorial status and pathfinding use GraphQL. State and figure records remain distinct in the interface: states appear as graph nodes; figures label the transitions and search results.

## Graph and state semantics

A `DanceState` is a physical and musical snapshot, not a figure name. Its stable ID is the graph identity. Partner support and free feet, relative orientation, embrace, handhold pairs, walking system, slot position, rotation, connection dynamics, momentum, musical count and phase are recorded separately. `style_specific` holds explicit dance-specific phase values such as Tango ocho direction and cruzada system, WCS pattern phase and slot orientation, and Salsa handhold wraps.

An absent handhold list (`null`) means its topology is unknown; an empty list means no joined hands were recorded. `UNKNOWN`, `NOT_APPLICABLE` and `UNCONSTRAINED` have different meanings. Unknown values make a physical match indeterminate. Not applicable matches only the same explicit value. Unconstrained is an explicit wildcard. Conditions can address a nested value such as `style_specific.ocho_phase`.

A `Transition` is a directed edge with one exact source and destination state, a figure, timing profile, entry conditions, leader preparation/action, expected follower response and weight-transfer endpoints. A transition never changes support feet, handholds, pivot state or timing implicitly. When the current state differs from the recorded source, compatibility can return an explicit path of `PREPARATION` transitions if one is present.

## Compatibility and exploration modes

The compatibility service returns `COMPATIBLE`, `INCOMPATIBLE` or `INDETERMINATE`, reason codes, explanations, missing mandatory state attributes, unsatisfied entry conditions and any known preparation transitions. It compares state identity, physical and musical attributes, shared timing support, entry requirements and footwork endpoints. It does not infer missing dance mechanics.

Draft exploration allows transitions whose recorded structure and mandatory conditions are resolved and whose compatibility is confirmed. Draft status stays visible and does not imply instructor approval. Unknown conditions or footwork are indeterminate and cannot be followed. Verified mode requires status `VERIFIED` in addition to the same compatibility checks; the current seed has no verified transitions, so verified mode is empty by design.

Pathfinding is deterministic, defaults to verified transitions, caps depth at eight, results at twenty, and explored edges at 5,000. It avoids repeating a state inside a path. The graph integrity report separates topology reachability from reachability through compatible transitions. Neither reachability nor automated compatibility proves instructional correctness.

## Persistence and validation

Neo4j uses unique entity IDs and curated relationships. The importer merges nodes by ID and replaces only relationships tagged `owner: CURATED` in one write transaction. It does not delete unrelated records. The integration script creates a unique Compose project and disposable Neo4j service, verifies a double import and reconnect readback, then removes its own volumes. The Playwright script uses a separate project, database volume and internal network and removes them on exit.

All seeded transitions remain Draft. No media or curriculum sources were supplied and no instructor review has taken place. See [domain model](domain-model.md), [GraphQL schema guide](graphql-schema.md), [curriculum verification](curriculum-verification.md) and [runtime acceptance](runtime-acceptance.md) for their specific limits and results.
