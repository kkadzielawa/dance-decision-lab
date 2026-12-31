from __future__ import annotations

import argparse
import asyncio
import json

from app.config import settings
from app.infrastructure.neo4j.driver import create_driver
from app.repositories.knowledge import KnowledgeRepository
from app.services.curriculum import inspect_curriculum, load_curriculum


async def run() -> None:
    parser = argparse.ArgumentParser(description="Validate or import Dance Decision Lab curriculum")
    parser.add_argument("command", choices=("validate", "import", "check"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    curriculum = load_curriculum(settings.curriculum_path)
    if args.command == "validate":
        print(json.dumps(inspect_curriculum(curriculum), indent=2, sort_keys=True))
        return
    driver = create_driver()
    try:
        repository = KnowledgeRepository(driver)
        if args.command == "import":
            result: dict[str, int | str | bool]
            if args.dry_run:
                result = {"ok": True, "dry_run": True, "states": len(curriculum.states),
                          "transitions": len(curriculum.transitions)}
            else:
                result = await repository.import_curriculum(curriculum)
            print(json.dumps(result, indent=2))
            return
        report = inspect_curriculum(curriculum)
        nodes, relationships = await repository.graph_counts()
        report["database_node_count"] = nodes
        report["database_relationship_count"] = relationships
        print(json.dumps(report, indent=2, sort_keys=True))
        if not report["ok"]:
            raise SystemExit(1)
    finally:
        await driver.close()


if __name__ == "__main__":
    asyncio.run(run())
