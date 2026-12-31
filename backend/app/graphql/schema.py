from __future__ import annotations

from typing import Any

import strawberry
from strawberry.scalars import JSON

from app.domain.models import DanceState, Transition
from app.repositories.knowledge import KnowledgeRepository
from app.services.compatibility import (
    evaluate_transition_compatibility,
    mode_availability,
)
from app.services.curriculum import find_paths, state_compatibility


@strawberry.type
class TimingProfileType:
    id: str
    name: str
    description: str
    beats_per_bar: int | None
    count_labels: list[str]
    phases: list[str]


@strawberry.type
class DanceStyleType:
    id: str
    name: str
    description: str
    timing_profiles: list[TimingProfileType]
    start_state_id: str


@strawberry.type
class HandholdType:
    leader_hand: str
    follower_hand: str
    crossed: bool
    wrap: str
    orientation: str


@strawberry.type
class StateAttributesType:
    leader_supporting_foot: str
    leader_free_foot: str
    follower_supporting_foot: str
    follower_free_foot: str
    relative_orientation: str
    embrace_configuration: str
    handholds: list[HandholdType] | None
    walking_system: str
    relative_slot_position: str
    rotation_direction: str
    connection_dynamics: str
    momentum: str
    musical_count: str
    timing_phase: str
    style_specific: JSON


@strawberry.type
class EntryConditionType:
    id: str
    description: str
    mandatory: bool
    resolved: bool
    state_attribute_requirements: JSON


@strawberry.type
class LeaderActionType:
    id: str
    preparation: str
    action: str


@strawberry.type
class FollowerResponseType:
    id: str
    expected_response: str


@strawberry.type
class FootworkSequenceType:
    id: str
    description: str
    leader_weight_transfer: str
    follower_weight_transfer: str


@strawberry.type
class DanceStateType:
    id: str
    style_id: str
    timing_profile_ids: list[str]
    figure_id: str
    name: str
    description: str
    attributes: StateAttributesType
    terminal: bool


@strawberry.type
class FigureFamilyType:
    id: str
    style_id: str
    name: str
    description: str


@strawberry.type
class FigureType:
    id: str
    style_id: str
    family_id: str
    name: str
    aliases: list[str]
    description: str


@strawberry.type
class TransitionType:
    id: str
    name: str
    style_id: str
    timing_profile_id: str
    source_state_id: str
    destination_state_id: str
    source: DanceStateType
    destination: DanceStateType
    figure: FigureType
    kind: str
    executable: bool
    entry_conditions: list[EntryConditionType]
    leader_action: LeaderActionType
    follower_response: FollowerResponseType
    footwork_sequence: FootworkSequenceType
    timing: str
    difficulty: int
    floor_space: str
    common_mistakes: list[str]
    recovery_options: list[str]
    verification_status: str
    source_ids: list[str]


@strawberry.type
class CompatibilityType:
    status: str
    compatible: bool
    reason_codes: list[str]
    explanations: list[str]
    reasons: list[str]
    missing_mandatory_state_attributes: list[str]
    unsatisfied_entry_conditions: list[str]
    required_preparation_transitions: list[PreparationTransitionType]
    unknown_attributes: list[str]
    shared_timing_profile_ids: list[str]


@strawberry.type
class PreparationTransitionType:
    id: str
    name: str
    source_state_id: str
    destination_state_id: str


@strawberry.type
class TransitionOptionType:
    transition: TransitionType
    compatibility: CompatibilityType
    available: bool
    availability_reason_codes: list[str]


@strawberry.type
class PathType:
    states: list[DanceStateType]
    transitions: list[TransitionType]


@strawberry.type
class PathSearchType:
    paths: list[PathType]
    truncated: bool


@strawberry.type
class CurriculumStatusType:
    total_transitions: int
    verified: int
    reviewed: int
    draft: int
    unverified: int


@strawberry.type
class GraphIntegrityType:
    ok: bool
    node_count: int
    relationship_count: int
    state_count: int
    transition_count: int
    verification_counts: JSON
    compatibility_counts: JSON
    unreachable_state_ids: list[str]
    unreachable_compatible_state_ids: list[str]
    dead_end_state_ids: list[str]
    duplicate_semantic_state_groups: JSON
    unresolved_mandatory_transition_ids: list[str]
    unresolved_physical_transition_ids: list[str]
    verified_curriculum_empty: bool
    resolution_failures: list[str]
    issues: list[str]


def _compatibility(result: dict[str, Any]) -> CompatibilityType:
    preparation = [
        PreparationTransitionType(
            id=item.id,
            name=item.name,
            source_state_id=item.source_state_id,
            destination_state_id=item.destination_state_id,
        )
        for item in result.get("required_preparation_transitions", [])
    ]
    values = {key: value for key, value in result.items() if key != "required_preparation_transitions"}
    values.setdefault("unknown_attributes", values.get("missing_mandatory_state_attributes", []))
    values.setdefault("shared_timing_profile_ids", [])
    return CompatibilityType(
        **values,
        required_preparation_transitions=preparation,
    )


def _transition_option(
    transition_record: dict[str, Any],
    current_state: DanceState,
    states_by_id: dict[str, DanceState],
    transitions: list[Transition],
    figures: dict[str, dict[str, Any]],
    mode: str,
) -> TransitionOptionType:
    transition = Transition.model_validate(
        {key: value for key, value in transition_record.items() if key not in {"source", "destination"}}
    )
    result = evaluate_transition_compatibility(current_state, transition, states_by_id, transitions)
    normalized_mode = mode.upper()
    if normalized_mode not in {"DRAFT", "VERIFIED"}:
        raise ValueError("mode must be DRAFT or VERIFIED")
    available, reasons = mode_availability(transition, result, normalized_mode)  # type: ignore[arg-type]
    return TransitionOptionType(
        transition=_transition(transition_record, figures),
        compatibility=_compatibility(result.as_dict()),
        available=available,
        availability_reason_codes=reasons,
    )


def _state(record: dict[str, Any]) -> DanceStateType:
    attrs = record["attributes"]
    attributes = StateAttributesType(
        leader_supporting_foot=attrs["leader_supporting_foot"],
        leader_free_foot=attrs["leader_free_foot"],
        follower_supporting_foot=attrs["follower_supporting_foot"],
        follower_free_foot=attrs["follower_free_foot"],
        relative_orientation=attrs["relative_orientation"],
        embrace_configuration=attrs["embrace_configuration"],
        handholds=(
            [HandholdType(**item) for item in attrs["handholds"]]
            if attrs["handholds"] is not None else None
        ),
        walking_system=attrs["walking_system"],
        relative_slot_position=attrs["relative_slot_position"],
        rotation_direction=attrs["rotation_direction"],
        connection_dynamics=attrs["connection_dynamics"], momentum=attrs["momentum"],
        musical_count=attrs["musical_count"], timing_phase=attrs["timing_phase"],
        style_specific=attrs["style_specific"],
    )
    return DanceStateType(
        id=record["id"], style_id=record["style_id"],
        timing_profile_ids=record["timing_profile_ids"], figure_id=record["figure_id"],
        name=record["name"], description=record["description"],
        attributes=attributes, terminal=record["terminal"],
    )


def _figure(record: dict[str, Any]) -> FigureType:
    return FigureType(
        id=record["id"], style_id=record["style_id"], family_id=record["family_id"],
        name=record["name"], aliases=record["aliases"], description=record["description"],
    )


def _transition(record: dict[str, Any], figures: dict[str, dict[str, Any]]) -> TransitionType:
    figure = figures.get(record["figure_id"], {
        "id": record["figure_id"], "style_id": record["style_id"], "family_id": "",
        "name": record["name"], "aliases": [], "description": "Figure record unavailable.",
    })
    return TransitionType(
        id=record["id"], name=record["name"], style_id=record["style_id"],
        timing_profile_id=record["timing_profile_id"], source_state_id=record["source_state_id"],
        destination_state_id=record["destination_state_id"], source=_state(record["source"]),
        destination=_state(record["destination"]), figure=_figure(figure), kind=record["kind"],
        executable=record["executable"],
        entry_conditions=[EntryConditionType(**item) for item in record["entry_conditions"]],
        leader_action=LeaderActionType(**record["leader_action"]),
        follower_response=FollowerResponseType(**record["follower_response"]),
        footwork_sequence=FootworkSequenceType(**record["footwork_sequence"]), timing=record["timing"],
        difficulty=record["difficulty"], floor_space=record["floor_space"],
        common_mistakes=record["common_mistakes"], recovery_options=record["recovery_options"],
        verification_status=record["verification_status"], source_ids=record["source_ids"],
    )


def _repository(info: strawberry.Info) -> KnowledgeRepository:
    return info.context["repository"]


@strawberry.type
class Query:
    @strawberry.field
    async def available_dances(self, info: strawberry.Info) -> list[DanceStyleType]:
        repo = _repository(info)
        timings = {item["id"]: item for item in await repo.records("timing_profiles")}
        output = []
        for item in await repo.records("dance_styles"):
            output.append(DanceStyleType(
                id=item["id"], name=item["name"], description=item["description"],
                timing_profiles=[TimingProfileType(**timings[key]) for key in item["timing_profile_ids"]],
                start_state_id=item["start_state_id"],
            ))
        return output

    @strawberry.field
    async def states(self, info: strawberry.Info, dance_style_id: str) -> list[DanceStateType]:
        return [_state(item) for item in await _repository(info).records("states", dance_style_id)]

    @strawberry.field
    async def figure_families(self, info: strawberry.Info, dance_style_id: str) -> list[FigureFamilyType]:
        return [FigureFamilyType(**item) for item in await _repository(info).records("figure_families", dance_style_id)]

    @strawberry.field
    async def search_figures(self, info: strawberry.Info, query: str, dance_style_id: str) -> list[FigureType]:
        text = query.strip().casefold()
        if not text:
            return []
        records = await _repository(info).records("figures", dance_style_id)
        matches = [item for item in records if text in item["name"].casefold()
                   or any(text in alias.casefold() for alias in item["aliases"])]
        return [_figure(item) for item in matches[:50]]

    @strawberry.field
    async def incoming_transitions(self, info: strawberry.Info, state_id: str) -> list[TransitionType]:
        repo = _repository(info)
        records = await repo.transitions(state_id=state_id, direction="INCOMING")
        figures = {item["id"]: item for item in await repo.records("figures")}
        return [_transition(item, figures) for item in records]

    @strawberry.field
    async def outgoing_transitions(self, info: strawberry.Info, state_id: str) -> list[TransitionType]:
        repo = _repository(info)
        records = await repo.transitions(state_id=state_id, direction="OUTGOING")
        figures = {item["id"]: item for item in await repo.records("figures")}
        return [_transition(item, figures) for item in records]

    @strawberry.field
    async def transition_details(self, info: strawberry.Info, transition_id: str) -> TransitionType | None:
        repo = _repository(info)
        records = await repo.transitions(transition_id=transition_id)
        if not records:
            return None
        figures = {item["id"]: item for item in await repo.records("figures")}
        return _transition(records[0], figures)

    @strawberry.field
    async def state_compatibility(self, info: strawberry.Info, first_state_id: str,
                                  second_state_id: str) -> CompatibilityType:
        repo = _repository(info)
        states = {item["id"]: DanceState.model_validate(item)
                  for item in await repo.records("states")}
        first, second = states.get(first_state_id), states.get(second_state_id)
        if first is None or second is None:
            return _compatibility({
                "status": "INCOMPATIBLE",
                "compatible": False,
                "reason_codes": ["STATE_NOT_FOUND"],
                "explanations": ["A requested state does not exist."],
                "reasons": ["A requested state does not exist."],
                "missing_mandatory_state_attributes": [],
                "unsatisfied_entry_conditions": [],
                "required_preparation_transitions": [],
                "unknown_attributes": [],
                "shared_timing_profile_ids": [],
            })
        result = state_compatibility(first, second)
        return _compatibility(result)

    @strawberry.field
    async def transition_compatibility(
        self, info: strawberry.Info, state_id: str, transition_id: str, mode: str = "DRAFT"
    ) -> TransitionOptionType | None:
        repo = _repository(info)
        state_records = await repo.records("states")
        states = {item["id"]: DanceState.model_validate(item) for item in state_records}
        current = states.get(state_id)
        if current is None:
            return None
        all_records = await repo.transitions()
        all_transitions = [
            Transition.model_validate(
                {key: value for key, value in item.items() if key not in {"source", "destination"}}
            )
            for item in all_records
        ]
        records = [item for item in all_records if item["id"] == transition_id]
        if not records:
            return None
        figures = {item["id"]: item for item in await repo.records("figures")}
        return _transition_option(records[0], current, states, all_transitions, figures, mode)

    @strawberry.field
    async def transition_options(
        self, info: strawberry.Info, state_id: str, mode: str = "DRAFT"
    ) -> list[TransitionOptionType]:
        repo = _repository(info)
        state_records = await repo.records("states")
        states = {item["id"]: DanceState.model_validate(item) for item in state_records}
        current = states.get(state_id)
        if current is None:
            return []
        all_records = await repo.transitions()
        all_transitions = [
            Transition.model_validate(
                {key: value for key, value in item.items() if key not in {"source", "destination"}}
            )
            for item in all_records
        ]
        records = [
            item for item in all_records
            if item["source_state_id"] == state_id
        ]
        figures = {item["id"]: item for item in await repo.records("figures")}
        return [
            _transition_option(item, current, states, all_transitions, figures, mode)
            for item in records
        ]

    @strawberry.field
    async def valid_paths(self, info: strawberry.Info, from_state_id: str, to_state_id: str,
                          max_depth: int = 5, max_results: int = 10,
                          only_verified: bool = True) -> PathSearchType:
        repo = _repository(info)
        state_records = await repo.records("states")
        transition_records = await repo.transitions()
        states = [DanceState.model_validate(item) for item in state_records]
        transitions = [Transition.model_validate({key: value for key, value in item.items()
                       if key not in {"source", "destination"}}) for item in transition_records]
        result = find_paths(states, transitions, from_state_id, to_state_id,
                            max_depth, max_results, only_verified)
        by_state = {item["id"]: item for item in state_records}
        by_transition = {item["id"]: item for item in transition_records}
        figures = {item["id"]: item for item in await repo.records("figures")}
        paths = [PathType(states=[_state(by_state[item]) for item in path["state_ids"]],
                          transitions=[_transition(by_transition[item.id], figures)
                                        for item in path["transitions"]])
                 for path in result["paths"]]
        return PathSearchType(paths=paths, truncated=result["truncated"])

    @strawberry.field
    async def curriculum_verification_status(self, info: strawberry.Info) -> CurriculumStatusType:
        from collections import Counter
        transitions = await _repository(info).records("transitions")
        counts = Counter(item["verification_status"] for item in transitions)
        return CurriculumStatusType(
            total_transitions=len(transitions), verified=counts["VERIFIED"],
            reviewed=counts["REVIEWED"], draft=counts["DRAFT"], unverified=counts["UNVERIFIED"],
        )

    @strawberry.field
    async def graph_integrity_diagnostics(self, info: strawberry.Info) -> GraphIntegrityType:
        from app.domain.models import Curriculum
        from app.services.curriculum import inspect_curriculum

        repo = _repository(info)
        values = {name: await repo.records(name) for name in (
            "dance_styles", "timing_profiles", "figure_families", "figures", "states",
            "transitions", "media_references", "curriculum_sources")}
        curriculum = Curriculum.model_validate({"schema_version":"1.0.0","content_version":"runtime",**values})
        report = inspect_curriculum(curriculum)
        nodes, relationships = await repo.graph_counts()
        report["node_count"] = nodes
        report["relationship_count"] = relationships
        return GraphIntegrityType(**report)


schema = strawberry.Schema(query=Query)
