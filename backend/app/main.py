from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from neo4j import AsyncDriver
from strawberry.fastapi import GraphQLRouter

from app.config import Settings, settings
from app.infrastructure.neo4j.driver import create_driver
from app.repositories.knowledge import KnowledgeRepository
from app.services.curriculum import load_curriculum
from app.graphql.schema import schema


def create_app(app_settings: Settings = settings, initialize_runtime: bool = True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        driver: AsyncDriver | None = None
        if initialize_runtime:
            driver = create_driver(app_settings)
            await driver.verify_connectivity()
            repository = KnowledgeRepository(driver)
            curriculum = load_curriculum(app_settings.curriculum_path)
            await repository.import_curriculum(curriculum)
            application.state.driver = driver
            application.state.repository = repository
        else:
            application.state.repository = None
        yield
        if driver is not None:
            await driver.close()

    application = FastAPI(title="Dance Decision Lab API", version="0.1.0", lifespan=lifespan)
    application.state.settings = app_settings
    application.add_middleware(
        CORSMiddleware, allow_origins=app_settings.allowed_origins, allow_credentials=False,
        allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
    )

    async def context_getter() -> dict[str, object]:
        return {"repository": application.state.repository}

    application.include_router(GraphQLRouter(schema, context_getter=context_getter), prefix="/graphql")

    @application.get("/healthz", include_in_schema=False)
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/readyz", include_in_schema=False)
    async def readyz(response: Response) -> dict[str, str]:
        driver = getattr(application.state, "driver", None)
        if driver is None:
            response.status_code = 503
            return {"status": "unavailable"}
        try:
            await driver.verify_connectivity()
            return {"status": "ready"}
        except Exception:
            response.status_code = 503
            return {"status": "unavailable"}

    return application


app = create_app()
