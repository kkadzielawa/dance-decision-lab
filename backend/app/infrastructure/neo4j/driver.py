from neo4j import AsyncDriver, AsyncGraphDatabase

from app.config import Settings, settings


def create_driver(app_settings: Settings = settings) -> AsyncDriver:
    return AsyncGraphDatabase.driver(
        app_settings.neo4j_uri,
        auth=(app_settings.neo4j_user, app_settings.neo4j_password),
        connection_timeout=5,
        max_transaction_retry_time=10,
    )
