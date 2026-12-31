from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DanceStyle(StrictModel):
    id: str
    name: str
    description: str
    timing_profile_ids: list[str]
    start_state_id: str


class TimingProfile(StrictModel):
    id: str
    name: str
    description: str
    beats_per_bar: int | None
    count_labels: list[str]
    phases: list[str]


class FigureFamily(StrictModel):
    id: str
    style_id: str
    name: str
    description: str


class Figure(StrictModel):
    id: str
    style_id: str
    family_id: str
    name: str
    aliases: list[str] = Field(default_factory=list)
    description: str


Foot = Literal[
    "LEFT", "RIGHT", "BOTH", "NONE", "UNKNOWN", "NOT_APPLICABLE", "UNCONSTRAINED"
]


class Handhold(StrictModel):
    leader_hand: Literal["LEFT", "RIGHT"]
    follower_hand: Literal["LEFT", "RIGHT"]
    crossed: bool
    wrap: str
    orientation: str


class StateAttributes(StrictModel):
    leader_supporting_foot: Foot
    leader_free_foot: Foot
    follower_supporting_foot: Foot
    follower_free_foot: Foot
    relative_orientation: str
    embrace_configuration: str
    handholds: list[Handhold] | None
    walking_system: str
    relative_slot_position: str
    rotation_direction: str
    connection_dynamics: str
    momentum: str
    musical_count: str
    timing_phase: str
    style_specific: dict[str, str]


class DanceState(StrictModel):
    id: str
    style_id: str
    timing_profile_ids: list[str]
    figure_id: str
    name: str
    description: str
    attributes: StateAttributes
    terminal: bool = False

    @model_validator(mode="after")
    def support_and_free_feet_are_consistent(self) -> DanceState:
        for role in ("leader", "follower"):
            support = getattr(self.attributes, f"{role}_supporting_foot")
            free = getattr(self.attributes, f"{role}_free_foot")
            if support in {"LEFT", "RIGHT"} and free not in {
                "LEFT", "RIGHT", "UNKNOWN", "UNCONSTRAINED"
            }:
                raise ValueError(f"state {self.id} has an invalid {role} free foot")
            if support in {"LEFT", "RIGHT"} and free == support:
                raise ValueError(f"state {self.id} has inconsistent {role} support and free feet")
        return self


class EntryCondition(StrictModel):
    id: str
    description: str
    mandatory: bool = True
    resolved: bool = True
    state_attribute_requirements: dict[str, Any] = Field(default_factory=dict)


class LeaderAction(StrictModel):
    id: str
    preparation: str
    action: str


class FollowerResponse(StrictModel):
    id: str
    expected_response: str


class FootworkSequence(StrictModel):
    id: str
    description: str
    leader_weight_transfer: str
    follower_weight_transfer: str


VerificationStatus = Literal["VERIFIED", "REVIEWED", "DRAFT", "UNVERIFIED"]
TransitionKind = Literal["COMPLETE_FIGURE", "INTERMEDIATE_BRANCH", "PREPARATION"]


class Transition(StrictModel):
    id: str
    name: str
    style_id: str
    timing_profile_id: str
    source_state_id: str
    destination_state_id: str
    figure_id: str
    kind: TransitionKind
    executable: bool
    entry_conditions: list[EntryCondition]
    leader_action: LeaderAction
    follower_response: FollowerResponse
    footwork_sequence: FootworkSequence
    timing: str
    difficulty: int = Field(ge=1, le=5)
    floor_space: str
    common_mistakes: list[str]
    recovery_options: list[str]
    verification_status: VerificationStatus
    media_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)


class MediaReference(StrictModel):
    id: str
    title: str
    uri: str
    license: str
    verification_status: VerificationStatus


class CurriculumSource(StrictModel):
    id: str
    title: str
    author_or_instructor: str
    uri: str
    source_type: str
    notes: str


class Curriculum(StrictModel):
    schema_version: str
    content_version: str
    dance_styles: list[DanceStyle]
    timing_profiles: list[TimingProfile]
    figure_families: list[FigureFamily]
    figures: list[Figure]
    states: list[DanceState]
    transitions: list[Transition]
    media_references: list[MediaReference] = Field(default_factory=list)
    curriculum_sources: list[CurriculumSource] = Field(default_factory=list)

    @model_validator(mode="after")
    def references_are_valid(self) -> Curriculum:
        collections: list[list[str]] = [
            [item.id for item in self.dance_styles],
            [item.id for item in self.timing_profiles],
            [item.id for item in self.figure_families],
            [item.id for item in self.figures],
            [item.id for item in self.states],
            [item.id for item in self.transitions],
            [item.id for item in self.media_references],
            [item.id for item in self.curriculum_sources],
        ]
        for records in collections:
            if len(records) != len(set(records)):
                raise ValueError("identifiers must be unique within each entity type")
        groups: dict[str, dict[str, Any]] = {
            "dance_styles": {item.id: item for item in self.dance_styles},
            "timing_profiles": {item.id: item for item in self.timing_profiles},
            "figure_families": {item.id: item for item in self.figure_families},
            "figures": {item.id: item for item in self.figures},
            "states": {item.id: item for item in self.states},
            "transitions": {item.id: item for item in self.transitions},
            "media_references": {item.id: item for item in self.media_references},
            "curriculum_sources": {item.id: item for item in self.curriculum_sources},
        }
        flat_ids: list[str] = []
        for values in groups.values():
            flat_ids.extend(values)
        for transition in self.transitions:
            flat_ids.extend(item.id for item in transition.entry_conditions)
            flat_ids.extend((transition.leader_action.id, transition.follower_response.id,
                             transition.footwork_sequence.id))
        if len(flat_ids) != len(set(flat_ids)):
            raise ValueError("curriculum identifiers must be globally unique")

        styles = groups["dance_styles"]
        timings = groups["timing_profiles"]
        families = groups["figure_families"]
        figures = groups["figures"]
        states = groups["states"]
        for style in self.dance_styles:
            if style.start_state_id not in states:
                raise ValueError(f"style {style.id} has a dangling start state")
            if style.start_state_id in states and states[style.start_state_id].style_id != style.id:
                raise ValueError(f"style {style.id} start state belongs to another dance")
            if not style.timing_profile_ids or any(x not in timings for x in style.timing_profile_ids):
                raise ValueError(f"style {style.id} has an invalid timing profile")
        for family in self.figure_families:
            if family.style_id not in styles:
                raise ValueError(f"figure family {family.id} has a dangling dance style")
        for figure in self.figures:
            if figure.style_id not in styles or figure.family_id not in families:
                raise ValueError(f"figure {figure.id} has a dangling relationship")
            if families[figure.family_id].style_id != figure.style_id:
                raise ValueError(f"figure {figure.id} crosses dance families")
        for state in self.states:
            if state.style_id not in styles or not state.timing_profile_ids or any(
                profile_id not in timings for profile_id in state.timing_profile_ids
            ):
                raise ValueError(f"state {state.id} has a dangling dance or timing profile")
            if any(profile_id not in styles[state.style_id].timing_profile_ids
                   for profile_id in state.timing_profile_ids):
                raise ValueError(f"state {state.id} uses an incompatible timing profile")
            if state.figure_id not in figures or figures[state.figure_id].style_id != state.style_id:
                raise ValueError(f"state {state.id} has a dangling or cross-dance figure")
            _validate_handholds(state)
        for transition in self.transitions:
            source = states.get(transition.source_state_id)
            destination = states.get(transition.destination_state_id)
            if source is None or destination is None:
                raise ValueError(f"transition {transition.id} has a dangling state")
            if transition.figure_id not in figures:
                raise ValueError(f"transition {transition.id} has a dangling figure")
            if any(source_id not in groups["curriculum_sources"] for source_id in transition.source_ids):
                raise ValueError(f"transition {transition.id} has a dangling curriculum source")
            if any(media_id not in groups["media_references"] for media_id in transition.media_ids):
                raise ValueError(f"transition {transition.id} has a dangling media reference")
            if not (source.style_id == destination.style_id == transition.style_id):
                raise ValueError(f"transition {transition.id} crosses dance styles")
            if transition.timing_profile_id not in source.timing_profile_ids or (
                transition.timing_profile_id not in destination.timing_profile_ids
            ):
                raise ValueError(f"transition {transition.id} crosses timing profiles")
            if figures[transition.figure_id].style_id != transition.style_id:
                raise ValueError(f"transition {transition.id} references a figure from another dance")
            if transition.executable and any(
                condition.mandatory and not condition.resolved
                for condition in transition.entry_conditions
            ):
                raise ValueError(f"executable transition {transition.id} has unresolved conditions")
            for condition in transition.entry_conditions:
                unknown_keys = {
                    key for key in condition.state_attribute_requirements
                    if not _valid_attribute_path(key)
                }
                if unknown_keys:
                    raise ValueError(
                        f"transition {transition.id} condition has unknown state attributes: "
                        f"{sorted(unknown_keys)}"
                    )
                if condition.resolved and any(
                    _contains_unknown_requirement(value)
                    for value in condition.state_attribute_requirements.values()
                ):
                    raise ValueError(
                        f"resolved condition {condition.id} has an unknown required value"
                    )
            _validate_weight_transfer(transition, source, destination)
        return self


def _validate_handholds(state: DanceState) -> None:
    if state.attributes.handholds is None:
        return
    leader_hands: set[str] = set()
    follower_hands: set[str] = set()
    pairs: set[tuple[str, str]] = set()
    for hold in state.attributes.handholds:
        pair = (hold.leader_hand, hold.follower_hand)
        if pair in pairs or hold.leader_hand in leader_hands or hold.follower_hand in follower_hands:
            raise ValueError(f"state {state.id} has inconsistent handhold topology")
        pairs.add(pair)
        leader_hands.add(hold.leader_hand)
        follower_hands.add(hold.follower_hand)


def _valid_attribute_path(path: str) -> bool:
    head, separator, tail = path.partition(".")
    if head == "style_specific":
        return bool(separator and tail and all(part for part in tail.split(".")))
    return not separator and head in StateAttributes.model_fields


def _contains_unknown_requirement(value: Any) -> bool:
    if value is None or value == "UNKNOWN":
        return True
    if isinstance(value, dict):
        return any(_contains_unknown_requirement(item) for item in value.values())
    if isinstance(value, list):
        return any(_contains_unknown_requirement(item) for item in value)
    return False


def _validate_weight_transfer(transition: Transition, source: DanceState,
                              destination: DanceState) -> None:
    for role, source_key, destination_key in (
        ("leader", "leader_supporting_foot", "leader_supporting_foot"),
        ("follower", "follower_supporting_foot", "follower_supporting_foot"),
    ):
        transfer = getattr(transition.footwork_sequence, f"{role}_weight_transfer")
        from_foot, separator, to_foot = transfer.partition("->")
        if not separator:
            raise ValueError(f"transition {transition.id} has an invalid {role} transfer")
        from_foot = from_foot.strip()
        to_foot = to_foot.strip()
        if from_foot not in {"UNSPECIFIED", "UNKNOWN", "UNCONSTRAINED"} and from_foot != getattr(source.attributes, source_key):
            raise ValueError(f"transition {transition.id} has an inconsistent {role} start weight")
        if to_foot not in {"UNSPECIFIED", "UNKNOWN", "UNCONSTRAINED"} and to_foot != getattr(destination.attributes, destination_key):
            raise ValueError(f"transition {transition.id} has an inconsistent {role} end weight")
