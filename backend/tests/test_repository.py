from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, cast

from app.services.curriculum import load_curriculum
from app.repositories.knowledge import KnowledgeRepository


class FakeResult:
    async def consume(self) -> None:
        return None


class FakeTransaction:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def run(self, query: str, **params: Any) -> FakeResult:
        self.calls.append((query, params))
        return FakeResult()


class FakeSession:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.transaction = FakeTransaction()

    async def __aenter__(self) -> FakeSession:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def run(self, query: str, **params: Any) -> FakeResult:
        self.calls.append((query, params))
        return FakeResult()

    async def execute_write(self, callback: Any) -> None:
        await callback(self.transaction)


class FakeDriver:
    def __init__(self) -> None:
        self.last_session = FakeSession()

    def session(self) -> FakeSession:
        return self.last_session


def test_importer_builds_all_first_class_nodes_and_relationships() -> None:
    curriculum_path = next(
        parent / "knowledge" / "curriculum.json"
        for parent in Path(__file__).resolve().parents
        if (parent / "knowledge" / "curriculum.json").is_file()
    )
    curriculum = load_curriculum(curriculum_path.resolve())
    driver = FakeDriver()
    result = asyncio.run(KnowledgeRepository(cast(Any, driver)).import_curriculum(curriculum))

    assert result == {"styles": 3, "states": 43, "transitions": 65}
    node_queries = [query for query, _ in driver.last_session.transaction.calls
                    if "MERGE (n:" in query]
    relation_queries = [query for query, _ in driver.last_session.transaction.calls
                        if "MERGE (a)-[r:" in query]
    assert len(node_queries) == 10
    assert len(relation_queries) == 11
    assert any("EntryCondition" in query for query in node_queries)
    assert any("FootworkSequence" in query for query in node_queries)
