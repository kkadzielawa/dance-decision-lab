# GraphQL schema guide

GraphQL is served at `http://localhost:8001/graphql`. The checked-in SDL is `backend/schema.graphql`; regenerate it with:

```sh
docker compose --env-file .env exec -T api python -m app.export_schema > backend/schema.graphql
```

## Exploration queries

- `availableDances`, `states`, `figureFamilies`, `searchFigures` return styles, physical state records and figure definitions.
- `incomingTransitions`, `outgoingTransitions`, `transitionDetails` return explicit graph edges and their source/destination, figure, leader action, follower response, footwork and editorial status.
- `stateCompatibility(firstStateId, secondStateId)` compares two recorded states and returns `status`, reason codes, explanations, unknown attributes and shared timing profiles.
- `transitionCompatibility(stateId, transitionId, mode)` evaluates one transition from a selected physical state. The result includes a nested compatibility result, whether it is available in the requested mode, and any explicit preparation transitions that lead to its source.
- `transitionOptions(stateId, mode)` returns every outgoing candidate with its compatibility result and mode availability. The UI uses this to show only confirmed-compatible transitions as followable.
- `validPaths(fromStateId, toStateId, onlyVerified)` defaults to verified transitions. Set `onlyVerified: false` for a bounded draft path; paths still exclude indeterminate, incompatible, incomplete or unresolved edges.
- `curriculumVerificationStatus` reports editorial counts. `graphIntegrityDiagnostics` reports graph counts, topology and compatible reachability, dead ends, duplicate physical signatures, unresolved physical transitions, verification counts and structural issues.

The `mode` argument accepts `DRAFT` or `VERIFIED`. Draft mode does not mean instructor approval. Verified mode requires the transition status to be exactly `VERIFIED`; this seed has no such transitions.

Example:

```graphql
query CheckTransition($stateId: String!, $transitionId: String!) {
  transitionCompatibility(stateId: $stateId, transitionId: $transitionId, mode: "DRAFT") {
    available
    availabilityReasonCodes
    compatibility {
      status
      reasonCodes
      explanations
      missingMandatoryStateAttributes
      unsatisfiedEntryConditions
      requiredPreparationTransitions { id name sourceStateId destinationStateId }
    }
  }
}
```

Reason codes are stable for programmatic handling; explanations are intended for people. `INDETERMINATE` must not be treated as compatible. Preparation is suggested only when those transitions are explicit in the curriculum.
