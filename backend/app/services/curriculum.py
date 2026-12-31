from __future__ import annotations

import json
from collections import Counter, deque
from pathlib import Path
from typing import Any

from app.domain.models import Curriculum, DanceState, Transition
from app.services.compatibility import compare_states, evaluate_transition_compatibility


def load_curriculum(path: Path) -> Curriculum:
    return Curriculum.model_validate_json(path.read_text(encoding="utf-8"))


def state_compatibility(first: DanceState, second: DanceState) -> dict[str, Any]:
    result = compare_states(first, second).as_dict()
    result["unknown_attributes"] = [
        item.removeprefix("attributes.")
        for item in result["missing_mandatory_state_attributes"]
    ]
    result["shared_timing_profile_ids"] = sorted(
        set(first.timing_profile_ids) & set(second.timing_profile_ids)
    )
    return result


def find_paths(
    states: list[DanceState],
    transitions: list[Transition],
    start_id: str,
    end_id: str,
    max_depth: int,
    max_results: int,
    only_verified: bool,
) -> dict[str, Any]:
    if not 1 <= max_depth <= 8:
        raise ValueError("max_depth must be between 1 and 8")
    if not 1 <= max_results <= 20:
        raise ValueError("max_results must be between 1 and 20")
    by_id = {state.id: state for state in states}
    if start_id not in by_id or end_id not in by_id:
        return {"paths": [], "truncated": False}
    if by_id[start_id].style_id != by_id[end_id].style_id:
        return {"paths": [], "truncated": False}
    eligible: list[Transition] = []
    for transition in transitions:
        if (
            transition.source_state_id not in by_id
            or transition.destination_state_id not in by_id
            or transition.style_id != by_id[start_id].style_id
        ):
            continue
        compatibility = evaluate_transition_compatibility(
            by_id[transition.source_state_id], transition, by_id, transitions
        )
        if compatibility.status != "COMPATIBLE":
            continue
        if only_verified and transition.verification_status != "VERIFIED":
            continue
        eligible.append(transition)
    outgoing: dict[str, list[Transition]] = {}
    for transition in eligible:
        outgoing.setdefault(transition.source_state_id, []).append(transition)
    for values in outgoing.values():
        values.sort(key=lambda item: item.id)

    queue: deque[tuple[str, tuple[str, ...], tuple[Transition, ...]]] = deque(
        [(start_id, (start_id,), ())]
    )
    paths: list[dict[str, Any]] = []
    expanded = 0
    truncated = False
    while queue:
        current, state_path, transition_path = queue.popleft()
        if len(transition_path) >= max_depth:
            continue
        for transition in outgoing.get(current, []):
            expanded += 1
            if expanded > 5_000:
                truncated = True
                queue.clear()
                break
            destination_id = transition.destination_state_id
            if destination_id in state_path:
                continue
            next_states = state_path + (destination_id,)
            next_transitions = transition_path + (transition,)
            if destination_id == end_id:
                paths.append({"state_ids": list(next_states), "transitions": list(next_transitions)})
                if len(paths) > max_results:
                    paths.pop()
                    truncated = True
                    queue.clear()
                    break
            else:
                queue.append((destination_id, next_states, next_transitions))
    return {"paths": paths, "truncated": truncated}


def inspect_curriculum(curriculum: Curriculum) -> dict[str, Any]:
    state_by_id = {state.id: state for state in curriculum.states}
    starts = {style.start_state_id for style in curriculum.dance_styles}
    topology_adjacency: dict[str, list[str]] = {}
    compatible_adjacency: dict[str, list[str]] = {}
    compatibility_by_id = {}
    for transition in curriculum.transitions:
        topology_adjacency.setdefault(transition.source_state_id, []).append(
            transition.destination_state_id
        )
        result = evaluate_transition_compatibility(
            state_by_id[transition.source_state_id], transition, state_by_id, curriculum.transitions
        )
        compatibility_by_id[transition.id] = result
        if result.status == "COMPATIBLE":
            compatible_adjacency.setdefault(transition.source_state_id, []).append(
                transition.destination_state_id
            )

    def reachable_states(adjacency: dict[str, list[str]]) -> set[str]:
        reachable = set(starts)
        queue = deque(sorted(starts))
        while queue:
            current = queue.popleft()
            for destination in adjacency.get(current, []):
                if destination not in reachable:
                    reachable.add(destination)
                    queue.append(destination)
        return reachable

    reachable = reachable_states(topology_adjacency)
    compatible_reachable = reachable_states(compatible_adjacency)
    unreachable = sorted(set(state_by_id) - reachable)
    unreachable_compatible = sorted(set(state_by_id) - compatible_reachable)
    outgoing_ids = set(compatible_adjacency)
    dead_ends = sorted(
        state.id for state in curriculum.states if not state.terminal and state.id not in outgoing_ids
    )
    unresolved_conditions = sorted(
        transition.id
        for transition in curriculum.transitions
        if any(condition.mandatory and not condition.resolved for condition in transition.entry_conditions)
    )
    semantic_groups: dict[tuple[str, tuple[str, ...], str], list[str]] = {}
    for state in curriculum.states:
        key = (
            state.style_id,
            tuple(sorted(state.timing_profile_ids)),
            json.dumps(state.attributes.model_dump(mode="json"), sort_keys=True),
        )
        semantic_groups.setdefault(key, []).append(state.id)
    duplicate_semantic_states = [
        sorted(ids) for ids in semantic_groups.values() if len(ids) > 1
    ]
    verified_transitions = [
        transition for transition in curriculum.transitions
        if transition.verification_status == "VERIFIED"
        and compatibility_by_id[transition.id].status == "COMPATIBLE"
    ]
    resolution_failures: list[str] = []
    verified_outgoing = {t.source_state_id for t in verified_transitions}
    verified_reverse: dict[str, set[str]] = {}
    for transition in verified_transitions:
        verified_reverse.setdefault(transition.destination_state_id, set()).add(
            transition.source_state_id
        )
    can_resolve = {state.id for state in curriculum.states if state.terminal}
    resolve_queue = deque(sorted(can_resolve))
    while resolve_queue:
        current = resolve_queue.popleft()
        for source in verified_reverse.get(current, set()):
            if source not in can_resolve:
                can_resolve.add(source)
                resolve_queue.append(source)
    for state in curriculum.states:
        if state.id in verified_outgoing and not state.terminal and state.id not in can_resolve:
            resolution_failures.append(state.id)
    statuses = Counter(t.verification_status for t in curriculum.transitions)
    compatibility_counts = Counter(result.status for result in compatibility_by_id.values())
    unresolved_physical = sorted(
        transition_id for transition_id, result in compatibility_by_id.items()
        if result.status == "INDETERMINATE"
    )
    issues = [f"Unreachable state from a configured starting state: {item}" for item in unreachable]
    issues.extend(
        f"State is reachable only through an indeterminate or incompatible transition: {item}"
        for item in unreachable_compatible if item not in unreachable
    )
    issues.extend(
        f"State has no compatible outgoing transition and is not terminal: {item}"
        for item in dead_ends
    )
    issues.extend(
        f"Verified nonterminal state has no verified path to a terminal state: {item}"
        for item in resolution_failures
    )
    return {
        "ok": not issues,
        "node_count": sum(
            len(getattr(curriculum, name))
            for name in ("dance_styles", "timing_profiles", "figure_families", "figures", "states", "transitions", "media_references", "curriculum_sources")
        ) + sum(len(t.entry_conditions) + 3 for t in curriculum.transitions),
        "relationship_count": (
            sum(len(style.timing_profile_ids) for style in curriculum.dance_styles)
            + len(curriculum.figure_families) + len(curriculum.figures)
            + len(curriculum.states) + len(curriculum.transitions) * 6
            + sum(len(t.entry_conditions) + len(t.source_ids) + len(t.media_ids) for t in curriculum.transitions)
        ),
        "state_count": len(curriculum.states),
        "transition_count": len(curriculum.transitions),
        "verification_counts": dict(sorted(statuses.items())),
        "compatibility_counts": dict(sorted(compatibility_counts.items())),
        "unreachable_state_ids": unreachable,
        "unreachable_compatible_state_ids": unreachable_compatible,
        "dead_end_state_ids": dead_ends,
        "duplicate_semantic_state_groups": sorted(duplicate_semantic_states),
        "unresolved_mandatory_transition_ids": unresolved_conditions,
        "unresolved_physical_transition_ids": unresolved_physical,
        "verified_curriculum_empty": not verified_transitions,
        "resolution_failures": resolution_failures,
        "issues": issues,
    }


def load_payload(text: str) -> dict[str, Any]:
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("Neo4j curriculum payload must be a JSON object")
    return value
