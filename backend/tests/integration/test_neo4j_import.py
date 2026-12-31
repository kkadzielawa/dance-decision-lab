import asyncio
import os
from pathlib import Path

import pytest
from neo4j import AsyncGraphDatabase

from app.domain.models import Curriculum
from app.repositories.knowledge import KnowledgeRepository


@pytest.mark.integration
def test_import_is_idempotent_and_reads_back_graph() -> None:
    uri = os.getenv("NEO4J_TEST_URI")
    if not uri:
        pytest.skip("Set NEO4J_TEST_URI to the isolated disposable integration database.")
    asyncio.run(_verify_import(uri))


async def _verify_import(uri: str) -> None:
    driver = AsyncGraphDatabase.driver(
        uri,
        auth=(os.getenv("NEO4J_TEST_USER", "neo4j"),
              os.getenv("NEO4J_TEST_PASSWORD", "test_dance_lab_only")),
    )
    path = Path(os.getenv("KNOWLEDGE_FILE", "../knowledge/curriculum.json")).resolve()
    curriculum = Curriculum.model_validate_json(path.read_text(encoding="utf-8"))
    repository = KnowledgeRepository(driver)
    try:
        await driver.verify_connectivity()
        await repository.import_curriculum(curriculum)
        first_counts = await repository.graph_counts()
        await repository.import_curriculum(curriculum)
        second_counts = await repository.graph_counts()
        assert first_counts == second_counts
        assert first_counts == (426, 553)
        assert len(await repository.records("states", "argentine-tango")) == 18
        assert len(await repository.transitions(state_id="wcs-anchor", direction="OUTGOING")) >= 5
        await driver.close()
        driver = AsyncGraphDatabase.driver(
            uri,
            auth=(os.getenv("NEO4J_TEST_USER", "neo4j"),
                  os.getenv("NEO4J_TEST_PASSWORD", "test_dance_lab_only")),
        )
        repository = KnowledgeRepository(driver)
        assert await repository.graph_counts() == (426, 553)
        assert len(await repository.records("dance_styles")) == 3
    finally:
        await driver.close()
