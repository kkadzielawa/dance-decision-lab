from __future__ import annotations

import json
from typing import Any, Literal

from neo4j import AsyncDriver

from app.domain.models import Curriculum


LABELS = {
    "dance_styles": "DanceStyle",
    "timing_profiles": "TimingProfile",
    "figure_families": "FigureFamily",
    "figures": "Figure",
    "states": "DanceState",
    "transitions": "Transition",
    "entry_conditions": "EntryCondition",
    "leader_actions": "LeaderAction",
    "follower_responses": "FollowerResponse",
    "footwork_sequences": "FootworkSequence",
    "media_references": "MediaReference",
    "curriculum_sources": "CurriculumSource",
}


class KnowledgeRepository:
    def __init__(self, driver: AsyncDriver) -> None:
        self.driver = driver

    async def _read(self, query: str, **params: Any) -> list[dict[str, Any]]:
        async with self.driver.session() as session:
            result = await session.run(query, **params)
            return [record.data() async for record in result]

    async def records(self, category: str, style_id: str | None = None) -> list[dict[str, Any]]:
        label = LABELS.get(category)
        if label is None:
            raise ValueError("unsupported curriculum category")
        if category == "states":
            query = """MATCH (style:DanceStyle)-[:HAS_STATE {owner:'CURATED'}]->(node:DanceState)
            WHERE ($style_id IS NULL OR style.id=$style_id)
            RETURN node.payload AS payload ORDER BY node.name,node.id"""
        elif category in {"figure_families", "figures"}:
            query = f"""MATCH (node:{label}) WHERE ($style_id IS NULL OR node.style_id=$style_id)
            RETURN node.payload AS payload ORDER BY node.name,node.id"""
        else:
            query = f"MATCH (node:{label}) RETURN node.payload AS payload ORDER BY node.name,node.id"
        rows = await self._read(query, style_id=style_id)
        return [json.loads(row["payload"]) for row in rows]

    async def transitions(
        self,
        style_id: str | None = None,
        state_id: str | None = None,
        direction: Literal["INCOMING", "OUTGOING"] | None = None,
        transition_id: str | None = None,
    ) -> list[dict[str, Any]]:
        state_predicate = (
            "($state_id IS NULL OR source.id=$state_id)" if direction == "OUTGOING" else
            "($state_id IS NULL OR destination.id=$state_id)" if direction == "INCOMING" else
            "($state_id IS NULL OR source.id=$state_id OR destination.id=$state_id)"
        )
        rows = await self._read(
            f"""MATCH (source:DanceState)-[:SOURCE_OF {{owner:'CURATED'}}]->(item:Transition)
            -[:DESTINATION {{owner:'CURATED'}}]->(destination:DanceState)
            WHERE ($style_id IS NULL OR item.style_id=$style_id)
              AND ($transition_id IS NULL OR item.id=$transition_id)
              AND {state_predicate}
            RETURN item.payload AS transition,source.payload AS source,
                   destination.payload AS destination ORDER BY item.id LIMIT 500""",
            style_id=style_id,
            state_id=state_id,
            transition_id=transition_id,
        )
        result = []
        for row in rows:
            item = json.loads(row["transition"])
            item["source"] = json.loads(row["source"])
            item["destination"] = json.loads(row["destination"])
            result.append(item)
        return result

    async def import_curriculum(self, curriculum: Curriculum) -> dict[str, int | str]:
        records: dict[str, list[dict[str, Any]]] = {
            "dance_styles": [x.model_dump(mode="json") for x in curriculum.dance_styles],
            "timing_profiles": [x.model_dump(mode="json") for x in curriculum.timing_profiles],
            "figure_families": [x.model_dump(mode="json") for x in curriculum.figure_families],
            "figures": [x.model_dump(mode="json") for x in curriculum.figures],
            "states": [x.model_dump(mode="json") for x in curriculum.states],
            "transitions": [x.model_dump(mode="json") for x in curriculum.transitions],
            "entry_conditions": [],
            "leader_actions": [],
            "follower_responses": [],
            "footwork_sequences": [],
            "media_references": [x.model_dump(mode="json") for x in curriculum.media_references],
            "curriculum_sources": [x.model_dump(mode="json") for x in curriculum.curriculum_sources],
        }
        for item in records["transitions"]:
            for key, category in (("entry_conditions", "entry_conditions"),):
                records[category].extend(item[key])
            for key, category in (("leader_action", "leader_actions"), ("follower_response", "follower_responses"), ("footwork_sequence", "footwork_sequences")):
                records[category].append(item[key])

        async with self.driver.session() as session:
            for label in LABELS.values():
                result = await session.run(
                    f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS "
                    f"FOR (n:{label}) REQUIRE n.id IS UNIQUE"
                )
                await result.consume()

            async def write(tx: Any) -> None:
                for category, label in LABELS.items():
                    items = records.get(category, [])
                    rows = [{"id": item["id"], "name": item.get("name", item.get("title", item["id"])),
                             "style_id": item.get("style_id"), "payload": json.dumps(item, separators=(",", ":"))}
                            for item in items]
                    if rows:
                        result = await tx.run(
                            f"UNWIND $rows AS row MERGE (n:{label} {{id:row.id}}) "
                            "SET n.owner='CURATED', n.name=row.name, n.payload=row.payload, "
                            "n.style_id=row.style_id",
                            rows=rows,
                        )
                        await result.consume()
                result = await tx.run("MATCH ()-[r {owner:'CURATED'}]->() DELETE r")
                await result.consume()
                relations: dict[str, list[tuple[str, str]]] = {}

                def link(rel: str, a: str, b: str) -> None:
                    relations.setdefault(rel, []).append((a, b))

                for style in curriculum.dance_styles:
                    for timing_id in style.timing_profile_ids:
                        link("USES_TIMING", style.id, timing_id)
                    for family in curriculum.figure_families:
                        if family.style_id == style.id:
                            link("HAS_FAMILY", style.id, family.id)
                    for state in curriculum.states:
                        if state.style_id == style.id:
                            link("HAS_STATE", style.id, state.id)
                for figure in curriculum.figures:
                    link("HAS_FIGURE", figure.family_id, figure.id)
                for item in curriculum.transitions:
                    link("SOURCE_OF", item.source_state_id, item.id)
                    link("DESTINATION", item.id, item.destination_state_id)
                    link("USES_FIGURE", item.id, item.figure_id)
                    for entry in item.entry_conditions:
                        link("HAS_ENTRY_CONDITION", item.id, entry.id)
                    link("HAS_LEADER_ACTION", item.id, item.leader_action.id)
                    link("HAS_FOLLOWER_RESPONSE", item.id, item.follower_response.id)
                    link("HAS_FOOTWORK", item.id, item.footwork_sequence.id)
                    for source_id in item.source_ids:
                        link("CITES_SOURCE", item.id, source_id)
                    for media_id in item.media_ids:
                        link("USES_MEDIA", item.id, media_id)
                for rel, pairs in relations.items():
                    result = await tx.run(
                        f"UNWIND $pairs AS pair MATCH (a {{id:pair.a_id}}),(b {{id:pair.b_id}}) "
                        f"MERGE (a)-[r:{rel} {{owner:'CURATED'}}]->(b)",
                        pairs=[{"a_id": left, "b_id": right} for left, right in pairs],
                    )
                    await result.consume()
            await session.execute_write(write)
        return {"styles": len(curriculum.dance_styles), "states": len(curriculum.states),
                "transitions": len(curriculum.transitions)}

    async def graph_counts(self) -> tuple[int, int]:
        rows = await self._read("MATCH (n) OPTIONAL MATCH (n)-[r]->() RETURN count(DISTINCT n) AS nodes, count(r) AS relationships")
        if not rows:
            return 0, 0
        return int(rows[0]["nodes"]), int(rows[0]["relationships"])

