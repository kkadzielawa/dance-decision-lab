from pathlib import Path

import pytest

from app.domain.models import Curriculum
from app.services.curriculum import (
    find_paths,
    inspect_curriculum,
    load_curriculum,
    state_compatibility,
)


CURRICULUM_PATH = next(
    parent / "knowledge" / "curriculum.json"
    for parent in Path(__file__).resolve().parents
    if (parent / "knowledge" / "curriculum.json").is_file()
)


@pytest.fixture(scope="module")
def curriculum() -> Curriculum:
    return load_curriculum(CURRICULUM_PATH)


def test_curriculum_loads_with_unique_references_and_all_dances(curriculum: Curriculum) -> None:
    assert {style.id for style in curriculum.dance_styles} == {
        "argentine-tango", "west-coast-swing", "salsa-on1"
    }
    assert len({item.id for item in curriculum.states}) == len(curriculum.states)
    assert len({item.id for item in curriculum.transitions}) == len(curriculum.transitions)


def test_tango_has_separate_cruzada_entries_and_exits(curriculum: Curriculum) -> None:
    entries = [item for item in curriculum.transitions if item.figure_id == "cruzada"]
    assert {item.source_state_id for item in entries} == {"tango-parallel", "tango-cross-walk"}
    assert {item.destination_state_id for item in entries} == {
        "tango-cruzada-parallel", "tango-cruzada-cross"
    }
    exits = [item for item in curriculum.transitions if item.source_state_id.startswith("tango-cruzada-")]
    assert len(exits) == 2


def test_timing_and_weight_transfer_constraints_are_explicit(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    for item in curriculum.transitions:
        source = states[item.source_state_id]
        destination = states[item.destination_state_id]
        assert item.timing_profile_id in source.timing_profile_ids
        assert item.timing_profile_id in destination.timing_profile_ids
        assert item.footwork_sequence.leader_weight_transfer.split("->") == [
            source.attributes.leader_supporting_foot,
            destination.attributes.leader_supporting_foot,
        ]


def test_unknown_attributes_are_not_compatible(curriculum: Curriculum) -> None:
    state = curriculum.states[0]
    unknown_attributes = state.attributes.model_copy(update={"momentum": "UNKNOWN"})
    unknown_state = state.model_copy(update={"attributes": unknown_attributes})
    result = state_compatibility(state, unknown_state)
    assert result["compatible"] is False
    assert "momentum" in result["unknown_attributes"]


def test_different_handhold_topologies_are_incompatible(curriculum: Curriculum) -> None:
    states = {item.id: item for item in curriculum.states}
    result = state_compatibility(states["salsa-open"], states["salsa-open-two"])
    assert result["compatible"] is False
    assert any("handholds" in reason for reason in result["reasons"])


def test_verified_pathfinding_excludes_draft_transitions(curriculum: Curriculum) -> None:
    verified = find_paths(
        curriculum.states, curriculum.transitions, "tango-neutral",
        "tango-cruzada-parallel", 8, 10, only_verified=True,
    )
    exploratory = find_paths(
        curriculum.states, curriculum.transitions, "tango-neutral",
        "tango-cruzada-parallel", 8, 10, only_verified=False,
    )
    assert verified["paths"] == []
    assert len(exploratory["paths"]) >= 1
    assert all(
        item.verification_status == "DRAFT"
        for path in exploratory["paths"]
        for item in path["transitions"]
    )


def test_pathfinding_enforces_entry_state_requirements(curriculum: Curriculum) -> None:
    transition = next(item for item in curriculum.transitions if item.source_state_id == "tango-neutral")
    condition = transition.entry_conditions[0].model_copy(
        update={"state_attribute_requirements": {"leader_supporting_foot": "RIGHT"}}
    )
    blocked = transition.model_copy(update={"entry_conditions": [condition]})
    transitions = [blocked if item.id == transition.id else item for item in curriculum.transitions]
    result = find_paths(
        curriculum.states, transitions, "tango-neutral", "tango-weight", 1, 5,
        only_verified=False,
    )
    assert result["paths"] == []


def test_pathfinding_is_bounded_and_handles_cycles(curriculum: Curriculum) -> None:
    with pytest.raises(ValueError, match="max_depth"):
        find_paths(curriculum.states, curriculum.transitions, "tango-neutral",
                   "tango-cruzada-parallel", 9, 10, only_verified=False)
    paths = find_paths(curriculum.states, curriculum.transitions, "wcs-anchor", "wcs-anchor",
                       8, 20, only_verified=False)
    assert paths["paths"] == []


def test_graph_integrity_reports_start_reachability(curriculum: Curriculum) -> None:
    report = inspect_curriculum(curriculum)
    assert report["ok"] is True
    assert report["unreachable_state_ids"] == []
    assert report["verification_counts"] == {"DRAFT": len(curriculum.transitions)}
