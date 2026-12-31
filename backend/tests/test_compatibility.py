from pathlib import Path

import pytest

from app.domain.models import Curriculum
from app.services.compatibility import (
    evaluate_transition_compatibility,
    mode_availability,
)
from app.services.curriculum import find_paths, load_curriculum, state_compatibility

CURRICULUM_PATH = next(
    parent / "knowledge" / "curriculum.json"
    for parent in Path(__file__).resolve().parents
    if (parent / "knowledge" / "curriculum.json").is_file()
)


@pytest.fixture(scope="module")
def curriculum() -> Curriculum:
    return load_curriculum(CURRICULUM_PATH)


def test_tango_neutral_walking_cruzada_path_uses_explicit_preparation(curriculum: Curriculum) -> None:
    result = find_paths(
        curriculum.states,
        curriculum.transitions,
        "tango-neutral",
        "tango-cruzada-parallel",
        max_depth=8,
        max_results=20,
        only_verified=False,
    )
    assert any(
        [item.id for item in path["transitions"][:5]]
        == ["transition-001", "transition-002", "transition-003", "transition-004", "transition-005"]
        for path in result["paths"]
    )


def test_cruzada_and_parallel_cross_system_states_are_distinct(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    parallel = states["tango-cruzada-parallel"]
    crossed = states["tango-cruzada-cross"]
    result = state_compatibility(parallel, crossed)
    assert result["status"] == "INCOMPATIBLE"
    assert "walking_system" in result["reasons"][0]
    assert parallel.attributes.walking_system == "parallel"
    assert crossed.attributes.walking_system == "cross"
    assert parallel.attributes.leader_supporting_foot != crossed.attributes.leader_supporting_foot


def test_ocho_phases_and_movement_intentions_are_not_collapsed(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    forward = states["tango-forward-side"]
    backward = states["tango-back"]
    result = state_compatibility(forward, backward)
    assert result["status"] == "INCOMPATIBLE"
    assert "style_specific" in result["reasons"][0]
    assert forward.attributes.style_specific["movement_intention"] == "FORWARD"
    assert backward.attributes.style_specific["movement_intention"] == "BACKWARD"
    assert forward.attributes.style_specific["ocho_phase"] == "FORWARD_COMPLETION"
    assert backward.attributes.style_specific["ocho_phase"] == "BACKWARD_COMPLETION"

    preparation = forward.attributes.model_copy(
        update={"style_specific": {**forward.attributes.style_specific, "pivot_phase": "PREPARATION"}}
    )
    completed = forward.attributes.model_copy(
        update={"style_specific": {**forward.attributes.style_specific, "pivot_phase": "COMPLETED"}}
    )
    assert state_compatibility(
        forward.model_copy(update={"attributes": preparation}),
        forward.model_copy(update={"attributes": completed}),
    )["status"] == "INCOMPATIBLE"


def test_known_preparation_path_is_reported_for_wrong_source_state(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    transitions = curriculum.transitions
    transition = next(item for item in transitions if item.id == "transition-003")
    result = evaluate_transition_compatibility(
        states["tango-weight"], transition, states, transitions
    )
    assert result.status == "INCOMPATIBLE"
    assert "SOURCE_STATE_MISMATCH" in result.reason_codes
    assert [item.id for item in result.required_preparation_transitions] == ["transition-002"]


def test_wcs_six_and_eight_count_paths_remain_separate(curriculum: Curriculum) -> None:
    six_count = find_paths(
        curriculum.states, curriculum.transitions, "wcs-open", "wcs-anchor", 4, 10, False
    )
    six_path = next(
        path for path in six_count["paths"]
        if [item.id for item in path["transitions"]] == ["transition-026", "transition-034"]
    )
    eight_path = next(
        path for path in six_count["paths"]
        if [item.id for item in path["transitions"]] == ["transition-032", "transition-033"]
    )
    assert [item.timing_profile_id for item in six_path["transitions"]] == [
        "wcs-six-count", "wcs-six-count"
    ]
    assert [item.timing_profile_id for item in eight_path["transitions"]] == [
        "wcs-eight-count", "wcs-eight-count"
    ]
    whip = next(item for item in curriculum.states if item.id == "wcs-whip")
    assert "wcs-six-count" not in whip.timing_profile_ids


def test_wcs_intermediate_pattern_is_not_anchor_ready(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    result = state_compatibility(states["wcs-whip"], states["wcs-anchor"])
    assert result["status"] == "INCOMPATIBLE"
    assert "relative_slot_position" in result["reasons"][0]
    assert states["wcs-whip"].attributes.style_specific["pattern_phase"] == "INTERMEDIATE_PATTERN"
    assert states["wcs-anchor"].attributes.style_specific["pattern_phase"] == "ANCHOR_READY"


def test_salsa_cross_body_and_hammerlock_require_explicit_connections(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    paths = find_paths(
        curriculum.states, curriculum.transitions, "salsa-basic", "salsa-inside", 3, 10, False
    )
    assert any(
        [item.id for item in path["transitions"]] == ["transition-044", "transition-045"]
        for path in paths["paths"]
    )
    assert state_compatibility(states["salsa-open"], states["salsa-open-two"])["status"] == "INCOMPATIBLE"
    assert state_compatibility(states["salsa-open-two"], states["salsa-hammerlock"])["status"] == "INCOMPATIBLE"
    assert states["salsa-open-two"].attributes.handholds is not None
    assert any(hold.crossed for hold in states["salsa-open-two"].attributes.handholds)
    assert states["salsa-open"].attributes.handholds is not None
    assert all(not hold.crossed for hold in states["salsa-open"].attributes.handholds)
    assert states["salsa-hammerlock"].attributes.handholds is not None
    assert states["salsa-hammerlock"].attributes.handholds[0].wrap == "right-arm-wrap"
    assert next(item for item in curriculum.transitions if item.id == "transition-049").kind == "PREPARATION"


def test_unknown_is_indeterminate_but_unconstrained_is_an_explicit_wildcard(
    curriculum: Curriculum,
) -> None:
    state = next(item for item in curriculum.states if item.id == "tango-neutral")
    unknown = state.model_copy(
        update={"attributes": state.attributes.model_copy(update={"momentum": "UNKNOWN"})}
    )
    result = state_compatibility(state, unknown)
    assert result["status"] == "INDETERMINATE"
    assert "attributes.momentum" in result["missing_mandatory_state_attributes"]

    wildcard = state.model_copy(
        update={"attributes": state.attributes.model_copy(update={"momentum": "UNCONSTRAINED"})}
    )
    assert state_compatibility(state, wildcard)["status"] == "COMPATIBLE"
    not_applicable = state.model_copy(
        update={"attributes": state.attributes.model_copy(update={"momentum": "NOT_APPLICABLE"})}
    )
    assert state_compatibility(state, not_applicable)["status"] == "INCOMPATIBLE"

    unknown_handholds = state.model_copy(
        update={"attributes": state.attributes.model_copy(update={"handholds": None})}
    )
    assert state_compatibility(state, unknown_handholds)["status"] == "INDETERMINATE"


def test_unknown_mandatory_condition_is_not_satisfied_or_available(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    base = next(item for item in curriculum.transitions if item.id == "transition-001")
    condition = base.entry_conditions[0].model_copy(
        update={"resolved": False, "state_attribute_requirements": {"momentum": "grounded"}}
    )
    transition = base.model_copy(update={"entry_conditions": [condition]})
    result = evaluate_transition_compatibility(
        states["tango-neutral"], transition, states, curriculum.transitions
    )
    assert result.status == "INDETERMINATE"
    assert result.unsatisfied_entry_conditions == (condition.id,)
    assert result.missing_mandatory_state_attributes == ()
    assert not mode_availability(transition, result, "DRAFT")[0]
    assert "TRANSITION_NOT_VERIFIED" in mode_availability(transition, result, "VERIFIED")[1]

    unknown = states["tango-neutral"].model_copy(
        update={
            "attributes": states["tango-neutral"].attributes.model_copy(
                update={"momentum": "UNKNOWN"}
            )
        }
    )
    resolved_condition = condition.model_copy(update={"resolved": True})
    resolved_transition = base.model_copy(update={"entry_conditions": [resolved_condition]})
    unknown_result = evaluate_transition_compatibility(
        unknown, resolved_transition, states, curriculum.transitions
    )
    assert unknown_result.status == "INDETERMINATE"
    assert "attributes.momentum" in unknown_result.missing_mandatory_state_attributes


def test_unknown_weight_transfer_is_not_pathfindable(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    base = next(item for item in curriculum.transitions if item.id == "transition-001")
    unresolved = base.model_copy(
        update={
            "footwork_sequence": base.footwork_sequence.model_copy(
                update={"leader_weight_transfer": "UNKNOWN->RIGHT"}
            )
        }
    )
    result = evaluate_transition_compatibility(
        states["tango-neutral"], unresolved, states, curriculum.transitions
    )
    assert result.status == "INDETERMINATE"
    assert "WEIGHT_TRANSFER_INDETERMINATE" in result.reason_codes
    paths = find_paths(
        curriculum.states,
        [unresolved, *[item for item in curriculum.transitions if item.id != base.id]],
        "tango-neutral",
        "tango-weight",
        1,
        5,
        False,
    )
    assert paths["paths"] == []


def test_draft_pathfinding_and_invalid_transition_filter_are_separate(curriculum: Curriculum) -> None:
    verified = find_paths(
        curriculum.states, curriculum.transitions, "tango-neutral", "tango-weight", 2, 5, True
    )
    draft = find_paths(
        curriculum.states, curriculum.transitions, "tango-neutral", "tango-weight", 2, 5, False
    )
    assert verified["paths"] == []
    assert len(draft["paths"]) == 1

    first = next(item for item in curriculum.transitions if item.id == "transition-001")
    invalid = first.model_copy(update={"executable": False})
    paths = find_paths(
        curriculum.states,
        [invalid, *[item for item in curriculum.transitions if item.id != first.id]],
        "tango-neutral",
        "tango-weight",
        1,
        5,
        False,
    )
    assert paths["paths"] == []


def test_integrity_report_separates_structural_findings_and_editorial_gaps(
    curriculum: Curriculum,
) -> None:
    from app.services.curriculum import inspect_curriculum

    report = inspect_curriculum(curriculum)
    assert report["ok"] is True
    assert report["verified_curriculum_empty"] is True
    assert report["unreachable_state_ids"] == []
    assert report["unreachable_compatible_state_ids"] == []
    assert report["compatibility_counts"] == {"COMPATIBLE": len(curriculum.transitions)}
    assert report["dead_end_state_ids"] == []
    assert any({"wcs-roll", "wcs-tuck"}.issubset(set(group)) for group in report["duplicate_semantic_state_groups"])
