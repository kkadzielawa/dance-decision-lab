# Curriculum verification report

## Seed coverage

The Phase 1 curriculum contains Argentine Tango social salon, West Coast Swing social dancing and Linear Salsa On1. It includes 4 timing profiles, 9 figure families, 42 figures, 43 states and 65 transitions. The expected Neo4j graph contains 426 nodes and 553 relationships.

Tango includes explicit parallel and cross-system walking and cruzada states, forward and backward ocho completions, phrase-flexible timing, paired leader/follower support feet and exact transition weight transfers. The seed still lacks dedicated pivot-preparation and collection-phase states.

WCS includes closed/start, open, six-count figures, an eight-count whip branch, an intermediate whip phase and anchor-ready state. The six- and eight-count branches use separate transition timing profiles. Salsa On1 includes open and closed connections, one- and two-hand topology, a crossed two-hand hold, a right-arm hammerlock, basic, cross-body lead and turn continuations. Cross-body preparation is not separately represented.

## Runtime and structural status

The running Neo4j graph was imported twice by the integration test and reported stable counts after reconnect. Runtime diagnostics report all 43 states reachable through compatible transitions, no dead ends, no unresolved mandatory conditions and no indeterminate/incompatible production transitions. They also report exact physical-signature groups with multiple state IDs. These are visible audit findings, not automatic approval to merge states; the repeated signatures may represent distinct figure-entry history that requires an instructor/editor decision.

All 65 production transitions remain `DRAFT`; there are zero `REVIEWED`, `VERIFIED` or `UNVERIFIED` transitions. Verified mode is intentionally empty. No curriculum sources or media references were supplied, and no professional instructor review took place.

## Limitations

The graph is a small exploration slice rather than a complete curriculum. Missing phase attributes are not inferred. Synthetic tests cover pivot preparation/completion, unknown conditions, cross-profile rejection and verified-mode behavior without promoting production content. Movement descriptions and recovery language are structured hypotheses; automated tests do not establish professional dance-instruction validity.
