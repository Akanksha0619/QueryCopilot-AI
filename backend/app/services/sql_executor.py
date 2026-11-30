"""Read-only executor restricted to the dedicated synthetic codeagent_test database."""
import json
import time
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import unquote, urlsplit
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.workers.schema.models import Catalog, Column, Table
from app.workers.sql.validator import validate_sql

MAX_ROWS = 200
MAX_RESULT_BYTES = 64 * 1024
TIMEOUT_MS = 3000

SYNTHETIC_CATALOG = Catalog(tables=[
    Table(schema_name="demo", name="employees", columns=[
        Column(name="id", type="INT"), Column(name="full_name", type="TEXT"),
        Column(name="salary", type="NUMERIC"), Column(name="hired_on", type="DATE"),
        Column(name="department_id", type="INT"),
    ]),
    Table(schema_name="demo", name="departments", columns=[
        Column(name="id", type="INT"), Column(name="name", type="TEXT"),
    ]),
    Table(schema_name="demo", name="salaries", columns=[
        Column(name="employee_id", type="INT"), Column(name="salary", type="NUMERIC"),
        Column(name="effective_date", type="DATE"),
    ]),
    Table(schema_name="demo", name="projects", columns=[
        Column(name="id", type="INT"), Column(name="name", type="TEXT"),
        Column(name="budget", type="NUMERIC"),
    ]),
    Table(schema_name="demo", name="employee_projects", columns=[
        Column(name="employee_id", type="INT"), Column(name="project_id", type="INT"),
    ]),
])


def _json_value(value):
    if isinstance(value, (date, datetime, Decimal, UUID)):
        return str(value)
    if isinstance(value, bytes):
        return value[:1024].decode("utf-8", "replace")
    return value


class SqlExecutor:
    def __init__(self, database_url: str):
        if not database_url:
            raise ValueError("SQL_TEST_DATABASE_URL is required.")
        parsed_url = urlsplit(database_url)
        if unquote(parsed_url.path.lstrip("/")).split("/", 1)[0] != "codeagent_test" or parsed_url.hostname != "sql-test-db":
            raise ValueError("SQL_TEST_DATABASE_URL must target codeagent_test on sql-test-db.")
        self._engine = create_async_engine(database_url, pool_size=2, max_overflow=0, pool_timeout=4,
                                           connect_args={"connect_timeout": 3}, pool_pre_ping=True)

    async def close(self):
        await self._engine.dispose()

    async def run(self, query: str, parameters: dict) -> dict:
        validation = validate_sql(query, SYNTHETIC_CATALOG)
        if not validation["passed"]:
            return {"status": "rejected", "error": "The query did not pass the read-only SQL policy.", "validation": validation}
        validation["note"] = "Static policy checks passed. The query will run only against synthetic test data."
        try:
            import sqlglot
            from sqlglot import exp
            tree = sqlglot.parse_one(query, read="postgres")
            existing = tree.args.get("limit")
            if existing is None or int(existing.expression.this) > MAX_ROWS + 1:
                tree.set("limit", exp.Limit(expression=exp.Literal.number(MAX_ROWS + 1)))
            bounded_query = tree.sql(dialect="postgres")
        except Exception:
            return {"status": "rejected", "error": "The query could not be safely bounded.", "validation": validation}

        started = time.monotonic()
        try:
            async with self._engine.connect() as connection:
                async with connection.begin():
                    await connection.execute(text("SET TRANSACTION READ ONLY"))
                    await connection.execute(text("SELECT set_config('statement_timeout', :timeout, true)"), {"timeout": f"{TIMEOUT_MS}ms"})
                    columns, rows = [], []
                    size = 0
                    truncated = False
                    async with connection.stream(text(bounded_query), parameters) as result:
                        columns = list(result.keys())
                        async for record in result:
                            if len(rows) == MAX_ROWS:
                                truncated = True
                                break
                            row = [_json_value(v) for v in record]
                            encoded = json.dumps(row, ensure_ascii=False, default=str).encode("utf-8")
                            if size + len(encoded) > MAX_RESULT_BYTES:
                                truncated = True
                                break
                            size += len(encoded)
                            rows.append(row)
                    return {"status": "success", "columns": columns, "rows": rows, "row_count": len(rows),
                            "execution_time_ms": round((time.monotonic() - started) * 1000), "truncated": truncated,
                            "error": None, "validation": validation}
        except Exception as exc:
            # Do not expose DSNs, server addresses, SQL parameters, or driver internals.
            timeout = "timeout" in type(exc).__name__.lower() or "canceling statement" in str(exc).lower()
            return {"status": "timed_out" if timeout else "failed", "columns": [], "rows": [], "row_count": 0,
                    "execution_time_ms": round((time.monotonic() - started) * 1000), "truncated": False,
                    "error": "The query exceeded the 3-second limit." if timeout else "The synthetic database could not run this query.",
                    "validation": validation}
