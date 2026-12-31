# Domain model

## Physical states and figures

Figures name movement concepts. Figure identity alone says nothing about whether a movement fits a particular partner configuration. A `DanceState` records the configuration required to enter or produced by a transition. Every state has a stable unique ID; the graph connects exact IDs rather than matching display names.

State attributes record the leader and follower supporting/free feet, relative orientation, embrace, all joined hand pairs (including crossed and wrapped values), walking system, relative slot position, rotation, connection dynamics, momentum, musical count and timing phase. The `style_specific` map holds explicit state-phase values when the seed supplies them. Examples include Tango `movement_intention`, `ocho_phase` and `cruzada_configuration`; WCS `pattern_phase` and `slot_orientation`; and Salsa `break_count` and connection topology. Per-transition footwork records each partner's supporting-foot transfer from source to destination.

Three reserved values are used consistently:

- `UNKNOWN` or a missing value means the curriculum does not establish the attribute. A match is indeterminate.
- `NOT_APPLICABLE` is an explicit statement that an attribute does not apply. It matches only another `NOT_APPLICABLE` value.
- `UNCONSTRAINED` is an explicit wildcard. It can match a known value; it is not used to represent missing knowledge.

For handholds, `null` is unknown topology and `[]` is a known state with no joined hands. A state with a single-hand hold is not treated as equivalent to a two-hand hold. Crossed-hand and wrap distinctions are recorded directly.

## Transitions

`Transition` kinds are `COMPLETE_FIGURE`, `INTERMEDIATE_BRANCH` and `PREPARATION`. Each record contains its exact source and destination, dance and timing profile, figure, executable flag, entry conditions, leader preparation/action, expected follower response, footwork sequence, timing, difficulty, floor space, common mistakes, recovery options and editorial status.

Preparation is represented by graph edges. The compatibility service can return a bounded, deterministic chain of explicit `PREPARATION` edges leading from the current state to a transition's source. It never supplies an implicit weight transfer, hand change, pivot or timing change. A transition with unknown weight-transfer endpoints is indeterminate and is excluded from pathfinding.

## Compatibility results

State comparison covers dance, shared timing profiles and every recorded physical/musical attribute. Transition comparison adds exact source-state identity, transition timing support, mandatory entry conditions, executable structure and weight transfers. It returns:

- `COMPATIBLE` when the recorded requirements are confirmed.
- `INCOMPATIBLE` when an explicit source, attribute, timing or condition contradicts the candidate.
- `INDETERMINATE` when a mandatory value or transition detail is unknown or unresolved.

Results include stable reason codes and human-readable explanations. Missing attributes and unsatisfied mandatory conditions are returned separately. Only explicit preparation transitions are suggested. Verified mode additionally requires `VERIFIED`; `REVIEWED`, `DRAFT` and `UNVERIFIED` do not qualify.

The engine compares recorded data; it is not a physics simulator and does not establish that a dance description is professionally correct. Dance-specific condition paths can address nested `style_specific` keys, for example `style_specific.ocho_phase`.

## Dance-specific representation audit

### Argentine Tango

The seed records both partners' supporting/free feet, parallel or cross walking system, relative orientation, embrace and handhold, transition weight transfers, and separate parallel-system and cross-system cruzada states. The forward and backward ocho states now record distinct `movement_intention` and `ocho_phase` values. Tango timing remains phrase-flexible rather than requiring a fixed count for every figure.

The production seed does not define a pivot-preparation state or a collection-state attribute. Synthetic tests distinguish pivot preparation from completion, but this does not fill in the curriculum. Cruzada states differ by recorded walking system and support feet; the exact follower weight-bearing detail still needs instructional review.

### West Coast Swing

The seed records both partners' support feet, handhold topology, slot position and orientation, connection dynamics, count and timing profile. The whip's `INTERMEDIATE_PATTERN` state supports the eight-count profile and is distinct from anchor-ready, which supports six- and eight-count starts. Existing paths keep each pattern's six- or eight-count timing profile explicit.

### Salsa On1

The seed records On1 profile, musical count/phase, relative orientation, hand pairs and crossing, open/closed positions, one- versus two-hand connection, and a wrapped hammerlock. The two-hand hold and hammerlock use distinct states and an explicit preparation transition. Cross-body transitions and turn completion are present; a separate cross-body preparation state is not.

## Structural warnings and instructional status

`graphIntegrityDiagnostics` reports stable IDs, references, relationship/node counts, topology reachability, compatible reachability, dead ends, unresolved conditions, compatibility totals and groups with identical recorded physical signatures. Identical signatures are reported rather than automatically merged: some can be distinct history or entry contexts, and the seed does not contain instructor-approved semantics to decide that. Such groups should be reviewed before broad curriculum authoring.

All 65 production transitions are Draft. No sources/media or instructor sign-off were provided. Automated tests check structural consistency and software behavior only; they do not validate dance instruction.
