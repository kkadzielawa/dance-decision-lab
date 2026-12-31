from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Literal

from app.domain.models import DanceState, Transition

CompatibilityStatus = Literal["COMPATIBLE", "INCOMPATIBLE", "INDETERMINATE"]
ExplorationMode = Literal["DRAFT", "VERIFIED"]

UNKNOWN = "UNKNOWN"
NOT_APPLICABLE = "NOT_APPLICABLE"
UNCONSTRAINED = "UNCONSTRAINED"


@dataclass(frozen=True)
class CompatibilityResult:
    status: CompatibilityStatus
    reason_codes: tuple[str, ...]
    explanations: tuple[str, ...]
    missing_mandatory_state_attributes: tuple[str, ...] = ()
    unsatisfied_entry_conditions: tuple[str, ...] = ()
    required_preparation_transitions: tuple[Transition, ...] = ()

    @property
    def compatible(self) -> bool:
        return self.status == "COMPATIBLE"

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "compatible": self.compatible,
            "reason_codes": list(self.reason_codes),
            "explanations": list(self.explanations),
            "reasons": list(self.explanations),
            "missing_mandatory_state_attributes": list(
                self.missing_mandatory_state_attributes
            ),
            "unsatisfied_entry_conditions": list(self.unsatisfied_entry_conditions),
            "required_preparation_transitions": list(
                self.required_preparation_transitions
            ),
        }


def compare_states(first: DanceState, second: DanceState) -> CompatibilityResult:
    reason_codes: list[str] = []
    explanations: list[str] = []
    missing: set[str] = set()
    definite_mismatch = False
    indeterminate = False

    if first.style_id != second.style_id:
        reason_codes.append("DANCE_STYLE_MISMATCH")
        explanations.append("The states belong to different dance styles.")
        definite_mismatch = True

    shared_timing = set(first.timing_profile_ids) & set(second.timing_profile_ids)
    if not shared_timing:
        reason_codes.append("TIMING_PROFILE_MISMATCH")
        explanations.append("The states have no shared timing profile.")
        definite_mismatch = True

    first_values = first.attributes.model_dump(mode="json")
    second_values = second.attributes.model_dump(mode="json")
    field_statuses: dict[str, str] = {}
    for field in sorted(set(first_values) | set(second_values)):
        field_missing: set[str] = set()
        field_statuses[field] = _compare_value(
            first_values.get(field, _MISSING),
            second_values.get(field, _MISSING),
            f"attributes.{field}",
            field_missing,
        )
        missing.update(field_missing)
    comparison = _combine(list(field_statuses.values()))
    if comparison == "MISMATCH":
        reason_codes.append("PHYSICAL_STATE_MISMATCH")
        different = [key for key, value in field_statuses.items() if value == "MISMATCH"]
        explanations.append(f"Recorded state attributes differ: {', '.join(different)}.")
        definite_mismatch = True
    elif comparison == "UNKNOWN":
        reason_codes.append("PHYSICAL_STATE_UNKNOWN")
        explanations.append(
            "At least one required physical or musical attribute is unknown, so a match is unproven."
        )
        indeterminate = True

    status: CompatibilityStatus = (
        "INCOMPATIBLE" if definite_mismatch else "INDETERMINATE" if indeterminate else "COMPATIBLE"
    )
    if not explanations:
        explanations.append("The recorded state attributes and timing profiles match.")
    return CompatibilityResult(
        status=status,
        reason_codes=tuple(reason_codes),
        explanations=tuple(explanations),
        missing_mandatory_state_attributes=tuple(sorted(missing)),
    )


def evaluate_transition_compatibility(
    current_state: DanceState,
    transition: Transition,
    states_by_id: dict[str, DanceState],
    transitions: list[Transition],
) -> CompatibilityResult:
    reason_codes: list[str] = []
    explanations: list[str] = []
    missing: set[str] = set()
    unsatisfied: list[str] = []
    definite_mismatch = False
    indeterminate = False
    expected_source = states_by_id.get(transition.source_state_id)

    if current_state.style_id != transition.style_id:
        reason_codes.append("DANCE_STYLE_MISMATCH")
        explanations.append("The current state and transition belong to different dance styles.")
        definite_mismatch = True
    if expected_source is None:
        reason_codes.append("SOURCE_STATE_MISSING")
        explanations.append("The transition's source state cannot be found in the curriculum.")
        indeterminate = True
    else:
        if current_state.id != transition.source_state_id:
            reason_codes.append("SOURCE_STATE_MISMATCH")
            explanations.append(
                f"This transition starts at {expected_source.name}, while the current state is {current_state.name}."
            )
            definite_mismatch = True

        comparison = _compare_value(
            current_state.attributes.model_dump(mode="json"),
            expected_source.attributes.model_dump(mode="json"),
            "attributes",
            missing,
        )
        if comparison == "MISMATCH":
            reason_codes.append("SOURCE_PHYSICAL_STATE_MISMATCH")
            explanations.append("The current physical configuration differs from the transition source.")
            definite_mismatch = True
        elif comparison == "UNKNOWN":
            reason_codes.append("SOURCE_PHYSICAL_STATE_UNKNOWN")
            explanations.append(
                "The current physical configuration has unknown attributes, so the transition cannot be confirmed."
            )
            indeterminate = True

        if transition.timing_profile_id not in current_state.timing_profile_ids:
            reason_codes.append("TIMING_PROFILE_MISMATCH")
            explanations.append(
                f"The current state does not support timing profile {transition.timing_profile_id}."
            )
            definite_mismatch = True
        if transition.timing_profile_id not in expected_source.timing_profile_ids:
            reason_codes.append("SOURCE_TIMING_PROFILE_MISMATCH")
            explanations.append(
                f"The transition source does not support timing profile {transition.timing_profile_id}."
            )
            definite_mismatch = True

    unresolved_weight_transfers = []
    for role in ("leader", "follower"):
        transfer = getattr(transition.footwork_sequence, f"{role}_weight_transfer")
        start, separator, end = transfer.partition("->")
        if not separator or any(
            value.strip() in {UNKNOWN, UNCONSTRAINED, "UNSPECIFIED"}
            for value in (start, end)
        ):
            unresolved_weight_transfers.append(role)
    if unresolved_weight_transfers:
        reason_codes.append("WEIGHT_TRANSFER_INDETERMINATE")
        explanations.append(
            "The recorded weight transfer is unresolved for: "
            + ", ".join(unresolved_weight_transfers)
            + "."
        )
        indeterminate = True

    condition_mismatch, condition_unknown, condition_ids, condition_missing, condition_explanations = (
        evaluate_entry_conditions(current_state, transition)
    )
    missing.update(condition_missing)
    if condition_ids:
        reason_codes.append("ENTRY_CONDITION_UNSATISFIED")
        unsatisfied.extend(condition_ids)
        explanations.extend(condition_explanations)
    if condition_mismatch:
        definite_mismatch = True
    if condition_unknown:
        reason_codes.append("ENTRY_CONDITION_INDETERMINATE")
        indeterminate = True

    if not transition.executable:
        reason_codes.append("TRANSITION_NOT_EXECUTABLE")
        explanations.append(
            "The transition is structurally incomplete and cannot be added to a combination."
        )
        indeterminate = True

    required_preparations: tuple[Transition, ...] = ()
    if current_state.id != transition.source_state_id:
        required_preparations = _find_preparation_path(
            current_state.id, transition.source_state_id, states_by_id, transitions
        )
        if required_preparations:
            explanations.append(
                "The curriculum records an explicit preparation sequence that reaches this transition's source state."
            )

    status: CompatibilityStatus = (
        "INCOMPATIBLE" if definite_mismatch else "INDETERMINATE" if indeterminate else "COMPATIBLE"
    )
    if not explanations:
        explanations.append("The current state satisfies the transition source and mandatory entry conditions.")
    return CompatibilityResult(
        status=status,
        reason_codes=tuple(dict.fromkeys(reason_codes)),
        explanations=tuple(dict.fromkeys(explanations)),
        missing_mandatory_state_attributes=tuple(sorted(missing)),
        unsatisfied_entry_conditions=tuple(sorted(set(unsatisfied))),
        required_preparation_transitions=required_preparations,
    )


def evaluate_entry_conditions(
    state: DanceState, transition: Transition
) -> tuple[bool, bool, list[str], set[str], list[str]]:
    values = state.attributes.model_dump(mode="json")
    mismatch = False
    unknown = False
    unsatisfied: list[str] = []
    missing: set[str] = set()
    explanations: list[str] = []
    for condition in transition.entry_conditions:
        if not condition.mandatory:
            continue
        failed = False
        unresolved = not condition.resolved
        if unresolved:
            unknown = True
            failed = True
            explanations.append(f"Mandatory entry condition {condition.id} is unresolved.")
            unsatisfied.append(condition.id)
            continue
        for path, expected in sorted(condition.state_attribute_requirements.items()):
            actual = _read_path(values, path)
            if actual is _MISSING or _contains_unknown(actual):
                unknown = True
                failed = True
                missing.add(f"attributes.{path}")
                explanations.append(
                    f"Mandatory state attribute {path} is missing or unknown for condition {condition.id}."
                )
            elif expected == UNCONSTRAINED or actual == UNCONSTRAINED:
                continue
            elif expected == UNKNOWN:
                unknown = True
                failed = True
                missing.add(f"condition.{condition.id}.{path}")
                explanations.append(
                    f"Condition {condition.id} has an unknown expected value for {path}."
                )
            elif actual != expected:
                mismatch = True
                failed = True
                explanations.append(
                    f"Condition {condition.id} requires {path}={expected}; the current state records {actual}."
                )
        if failed:
            unsatisfied.append(condition.id)
    return mismatch, unknown, unsatisfied, missing, explanations


def mode_availability(
    transition: Transition, result: CompatibilityResult, mode: ExplorationMode
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if result.status != "COMPATIBLE":
        reasons.append(f"COMPATIBILITY_{result.status}")
    if not transition.executable:
        reasons.append("TRANSITION_NOT_EXECUTABLE")
    if any(condition.mandatory and not condition.resolved for condition in transition.entry_conditions):
        reasons.append("MANDATORY_CONDITION_UNRESOLVED")
    if mode == "VERIFIED" and transition.verification_status != "VERIFIED":
        reasons.append("TRANSITION_NOT_VERIFIED")
    return not reasons, list(dict.fromkeys(reasons))


def _find_preparation_path(
    start_id: str,
    goal_id: str,
    states_by_id: dict[str, DanceState],
    transitions: list[Transition],
    max_depth: int = 8,
) -> tuple[Transition, ...]:
    if start_id not in states_by_id or goal_id not in states_by_id:
        return ()
    outgoing: dict[str, list[Transition]] = {}
    for item in transitions:
        if item.kind == "PREPARATION" and item.executable:
            outgoing.setdefault(item.source_state_id, []).append(item)
    for values in outgoing.values():
        values.sort(key=lambda item: item.id)
    queue: deque[tuple[str, tuple[str, ...], tuple[Transition, ...]]] = deque(
        [(start_id, (start_id,), ())]
    )
    while queue:
        state_id, visited, path = queue.popleft()
        if len(path) >= max_depth:
            continue
        for item in outgoing.get(state_id, []):
            if item.destination_state_id in visited:
                continue
            source = states_by_id[state_id]
            mismatch, unknown, _, _, _ = evaluate_entry_conditions(source, item)
            if mismatch or unknown:
                continue
            next_path = path + (item,)
            if item.destination_state_id == goal_id:
                return next_path
            queue.append((item.destination_state_id, visited + (item.destination_state_id,), next_path))
    return ()


_MISSING = object()


def _read_path(value: Any, path: str) -> Any:
    current = value
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return _MISSING
        current = current[part]
    return current


def _contains_unknown(value: Any) -> bool:
    if value is None or value == UNKNOWN:
        return True
    if isinstance(value, dict):
        return any(_contains_unknown(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_unknown(item) for item in value)
    return False


def _compare_value(left: Any, right: Any, path: str, missing: set[str]) -> str:
    if left == UNCONSTRAINED or right == UNCONSTRAINED:
        return "MATCH"
    if left is None or right is None or left == UNKNOWN or right == UNKNOWN:
        missing.add(path)
        return "UNKNOWN"
    if isinstance(left, dict) and isinstance(right, dict):
        statuses = [
            _compare_value(left.get(key, _MISSING), right.get(key, _MISSING), f"{path}.{key}", missing)
            for key in sorted(set(left) | set(right))
        ]
        return _combine(statuses)
    if left is _MISSING or right is _MISSING:
        missing.add(path)
        return "UNKNOWN"
    if isinstance(left, list) and isinstance(right, list):
        if len(left) != len(right):
            if _contains_unknown(left) or _contains_unknown(right):
                missing.add(path)
                return "UNKNOWN"
            return "MISMATCH"
        return _combine(
            [
                _compare_value(a, b, f"{path}[{index}]", missing)
                for index, (a, b) in enumerate(zip(left, right, strict=True))
            ]
        )
    return "MATCH" if left == right else "MISMATCH"


def _combine(statuses: list[str]) -> str:
    if "MISMATCH" in statuses:
        return "MISMATCH"
    if "UNKNOWN" in statuses:
        return "UNKNOWN"
    return "MATCH"
