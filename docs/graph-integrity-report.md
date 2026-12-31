# Graph integrity report

## Canonical seed

The Phase 1.1 seed contains 3 dance styles, 4 timing profiles, 9 figure families, 42 figures, 43 states and 65 transitions. The expected Neo4j graph has 426 nodes and 553 relationships, including the first-class transition nodes and their entry conditions, action, response and footwork records.

All seeded transitions remain `DRAFT`. The seed has no curriculum source or media reference records. Every state is reachable from its configured dance start through compatible transitions. No transition has an unresolved mandatory entry condition or unresolved physical transfer. Four groups share exact physical signatures while retaining different state IDs; these require editorial review before anyone considers merging their history.

## Runtime diagnostics

The running Neo4j graph reports 43 states and 65 transitions. All 65 transitions evaluate as `COMPATIBLE` against their recorded source states. Diagnostics report no unreachable compatible states and an empty verified curriculum. The duplicate physical-signature groups are:

- `salsa-follower-turn`, `salsa-outside`
- `tango-cortado`, `tango-neutral`, `tango-parada`, `tango-parallel`, `tango-salida`, `tango-walk-ready`
- `tango-pasada`, `tango-side`, `tango-weight`
- `wcs-roll`, `wcs-tuck`

Compatibility describes structural consistency in the encoded graph. It does not certify that a movement or its instruction is correct for social dancing.

## Persistence and acceptance evidence

The disposable Neo4j integration test imports twice, checks stable graph counts and reads seeded Tango and WCS records after reconnect. The local Compose database was also restarted during acceptance; the API readiness check and GraphQL diagnostics were repeated after restart.

See the [runtime acceptance report](runtime-acceptance.md) for exact test counts, port bindings, browser checks and environment constraints.
