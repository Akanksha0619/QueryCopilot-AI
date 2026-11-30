"""Metadata-only reflection through SQLAlchemy Inspector. No table rows are ever selected."""
from .models import Catalog, Column, ForeignKey, Table

SYSTEM_SCHEMAS = {"information_schema", "pg_catalog", "pg_toast"}
APP_TABLES = {"conversations", "messages", "audit_logs", "chat_requests", "alembic_version",
              "checkpoints", "checkpoint_blobs", "checkpoint_writes", "checkpoint_migrations"}


def reflect(connection, schemas: list[str], allowed_tables: list[str] | None = None) -> Catalog:
    from sqlalchemy import inspect

    inspector = inspect(connection)
    tables: list[Table] = []
    for schema in schemas:
        if schema.lower() in SYSTEM_SCHEMAS or schema.lower().startswith("pg_"):
            continue
        for name in inspector.get_table_names(schema=schema) + inspector.get_view_names(schema=schema):
            if name in APP_TABLES or (allowed_tables and f"{schema}.{name}" not in allowed_tables):
                continue
            tables.append(Table(
                schema_name=schema, name=name,
                columns=[Column(name=c["name"], type=str(c["type"])) for c in inspector.get_columns(name, schema=schema)],
                primary_key=inspector.get_pk_constraint(name, schema=schema).get("constrained_columns") or [],
                foreign_keys=[ForeignKey(columns=f["constrained_columns"],
                                         target=f"{f.get('referred_schema') or schema}.{f['referred_table']}",
                                         target_columns=f["referred_columns"])
                              for f in inspector.get_foreign_keys(name, schema=schema)]))
    return Catalog(tables=tables)
