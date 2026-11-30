import asyncio
import logging

from app.core.exceptions import SchemaUnavailable

from .inspector import reflect
from .models import Catalog

log = logging.getLogger("schema")


class SchemaWorker:
    """Loads the approved catalog over the dedicated metadata connection."""

    def __init__(self, url: str, schemas: list[str], tables: list[str]):
        self.url, self.schemas, self.tables = url, schemas, tables
        self._engine = None

    def _load_sync(self) -> Catalog:
        from sqlalchemy import create_engine

        if self._engine is None:
            self._engine = create_engine(self.url, pool_pre_ping=True)
        with self._engine.connect() as connection:
            return reflect(connection, self.schemas, self.tables)

    async def load(self) -> Catalog:
        if not self.url:
            raise SchemaUnavailable("No metadata database is configured.")
        try:
            catalog = await asyncio.to_thread(self._load_sync)
        except Exception as exc:
            detail = str(exc).lower()
            if "password authentication failed" in detail or "authentication failed" in detail:
                category = "authentication"
                message = ("Metadata database authentication failed. Check METADATA_PASSWORD; on an existing "
                           "database volume, synchronize the metadata_reader password with the current .env.")
            elif "could not translate host name" in detail or "name or service not known" in detail:
                category = "dns"
                message = "Metadata database host could not be resolved. In Compose, use the database service name."
            elif "connection refused" in detail or "could not connect" in detail:
                category = "connection"
                message = "Metadata database is not accepting connections. Check service health and METADATA_DATABASE_URL."
            elif "permission denied" in detail or "insufficientprivilege" in detail:
                category = "permissions"
                message = "Metadata reader lacks permission to inspect the approved schema. Check schema USAGE grants."
            else:
                category = "other"
                message = "Schema metadata could not be read. Check METADATA_DATABASE_URL and approved schema settings."
            log.warning("Metadata catalog load failed", extra={
                "failure_category": category, "error_type": type(exc).__name__})
            raise SchemaUnavailable(message) from exc
        if not catalog.tables:
            raise SchemaUnavailable("No approved tables were found in the configured schemas.")
        return catalog
