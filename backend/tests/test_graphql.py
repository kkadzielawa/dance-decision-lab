from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any, Literal

from graphql import build_schema, parse, validate

from app.domain.models import Curriculum
from app.graphql.schema import schema


class FixtureRepository:
    def __init__(self) -> None:
        path = next(
            parent / "knowledge" / "curriculum.json"
            for parent in Path(__file__).resolve().parents
            if (parent / "knowledge" / "curriculum.json").is_file()
        )
        self.curriculum = Curriculum.model_validate_json(path.resolve().read_text(encoding="utf-8"))
        self.records_by_type: dict[str, list[dict[str, Any]]] = {
            "dance_styles": [x.model_dump(mode="json") for x in self.curriculum.dance_styles],
            "timing_profiles": [x.model_dump(mode="json") for x in self.curriculum.timing_profiles],
            "figure_families": [x.model_dump(mode="json") for x in self.curriculum.figure_families],
            "figures": [x.model_dump(mode="json") for x in self.curriculum.figures],
            "states": [x.model_dump(mode="json") for x in self.curriculum.states],
            "transitions": [x.model_dump(mode="json") for x in self.curriculum.transitions],
            "media_references": [],
            "curriculum_sources": [],
        }
        self.state_by_id = {item["id"]: item for item in self.records_by_type["states"]}

    async def records(self, category: str, style_id: str | None = None) -> list[dict[str, Any]]:
        values = self.records_by_type[category]
        if style_id is not None and category in {"states", "figures", "figure_families"}:
            values = [item for item in values if item["style_id"] == style_id]
        return values

    async def transitions(
        self,
        style_id: str | None = None,
        state_id: str | None = None,
        direction: Literal["INCOMING", "OUTGOING"] | None = None,
        transition_id: str | None = None,
    ) -> list[dict[str, Any]]:
        output = []
        for item in self.records_by_type["transitions"]:
            if style_id is not None and item["style_id"] != style_id:
                continue
            if transition_id is not None and item["id"] != transition_id:
                continue
            if direction == "OUTGOING" and item["source_state_id"] != state_id:
                continue
            if direction == "INCOMING" and item["destination_state_id"] != state_id:
                continue
            if direction is None and state_id is not None and state_id not in {
                item["source_state_id"], item["destination_state_id"]
            }:
                continue
            output.append({**item, "source": self.state_by_id[item["source_state_id"]],
                           "destination": self.state_by_id[item["destination_state_id"]]})
        return output

    async def graph_counts(self) -> tuple[int, int]:
        return 426, 553


def test_graphql_exposes_curriculum_transitions_paths_and_diagnostics() -> None:
    repository = FixtureRepository()
    query = """
    query Explore {
      availableDances { id timingProfiles { id countLabels } }
      states(danceStyleId: "argentine-tango") {
        id attributes { leaderSupportingFoot handholds { leaderHand followerHand crossed } }
      }
      outgoingTransitions(stateId: "tango-neutral") {
        id verificationStatus source { id } destination { id } leaderAction { action }
      }
      incomingTransitions(stateId: "tango-weight") { id sourceStateId }
      transitionDetails(transitionId: "transition-001") { id figure { name } footworkSequence { leaderWeightTransfer } }
      stateCompatibility(firstStateId: "salsa-open", secondStateId: "salsa-open-two") { compatible reasons }
      verified: validPaths(fromStateId: "tango-neutral", toStateId: "tango-cruzada-parallel") { paths { states { id } } }
      exploratory: validPaths(fromStateId: "tango-neutral", toStateId: "tango-cruzada-parallel", onlyVerified: false) { paths { states { id } } }
      draftOptions: transitionOptions(stateId: "tango-neutral", mode: "DRAFT") { available compatibility { status } transition { id } }
      verifiedOptions: transitionOptions(stateId: "tango-neutral", mode: "VERIFIED") { available availabilityReasonCodes }
      requiredPreparation: transitionCompatibility(stateId: "tango-weight", transitionId: "transition-003") {
        compatibility { status reasonCodes requiredPreparationTransitions { id name } }
      }
      curriculumVerificationStatus { totalTransitions verified draft }
      graphIntegrityDiagnostics { ok nodeCount relationshipCount stateCount transitionCount }
    }
    """
    result = asyncio.run(schema.execute(query, context_value={"repository": repository}))
    assert result.errors is None
    assert result.data is not None
    assert len(result.data["availableDances"]) == 3
    assert result.data["outgoingTransitions"][0]["verificationStatus"] == "DRAFT"
    assert result.data["stateCompatibility"]["compatible"] is False
    assert result.data["verified"]["paths"] == []
    assert result.data["exploratory"]["paths"]
    assert result.data["draftOptions"][0]["available"] is True
    assert result.data["draftOptions"][0]["compatibility"]["status"] == "COMPATIBLE"
    assert result.data["verifiedOptions"][0]["available"] is False
    assert "TRANSITION_NOT_VERIFIED" in result.data["verifiedOptions"][0]["availabilityReasonCodes"]
    assert result.data["requiredPreparation"]["compatibility"]["reasonCodes"]
    assert result.data["requiredPreparation"]["compatibility"]["requiredPreparationTransitions"][0]["id"] == "transition-002"
    assert result.data["graphIntegrityDiagnostics"]["nodeCount"] == 426
    assert result.data["curriculumVerificationStatus"]["draft"] == 65


def test_frontend_graphql_operations_match_the_schema() -> None:
    project_root = next(
        parent for parent in Path(__file__).resolve().parents
        if (parent / "frontend" / "src" / "app" / "api.ts").is_file()
    )
    frontend_source = (project_root / "frontend" / "src" / "app" / "api.ts").read_text(
        encoding="utf-8"
    )

    def template(name: str) -> str:
        match = re.search(rf"(?:const|export const) {name} = `([\s\S]*?)`", frontend_source)
        assert match is not None, f"query template {name} is missing"
        return match.group(1)

    state_fields = template("STATE_FIELDS")
    transition_fields = template("TRANSITION_FIELDS").replace("${STATE_FIELDS}", state_fields)
    operation_names = (
        "DANCES_QUERY", "STATES_QUERY", "FIGURE_SEARCH_QUERY", "OUTGOING_QUERY",
        "INCOMING_QUERY", "OPTIONS_QUERY", "TRANSITION_COMPATIBILITY_QUERY", "STATUS_QUERY",
    )
    graph_schema = build_schema(schema.as_str())
    for name in operation_names:
        operation = template(name).replace("${STATE_FIELDS}", state_fields)
        operation = operation.replace("${TRANSITION_FIELDS}", transition_fields)
        operation = operation.replace("${COMPATIBILITY_FIELDS}", template("COMPATIBILITY_FIELDS"))
        assert validate(graph_schema, parse(operation)) == [], name
