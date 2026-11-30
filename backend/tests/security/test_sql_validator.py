import pytest

pytest.importorskip("sqlglot")

from app.workers.sql.validator import validate_sql  # noqa: E402
from app.services.sql_executor import SqlExecutor  # noqa: E402
from tests.harness import CATALOG  # noqa: E402


@pytest.mark.parametrize("sql", [
    "SELECT e.id, e.salary FROM demo.employees AS e WHERE e.salary > 50000",
    "WITH h AS (SELECT id FROM demo.employees) SELECT id FROM h",
    "SELECT COUNT(*) AS n FROM demo.employees",
])
def test_allowed(sql):
    result = validate_sql(sql, CATALOG)
    assert result["passed"], result["errors"]


@pytest.mark.parametrize("sql", [
    "SELEC FROM", "DELETE FROM demo.employees", "UPDATE demo.employees SET salary=1",
    "DROP TABLE demo.employees", "SELECT 1; DROP TABLE demo.employees",
    "SELECT * FROM demo.payroll", "SELECT * FROM employees", "SELECT e.ssn FROM demo.employees e",
    "SELECT * FROM pg_catalog.pg_authid", "SELECT * FROM information_schema.tables",
    "SELECT pg_sleep(10)", "SELECT pg_read_file('x')", "SELECT * INTO t FROM demo.employees",
    "SELECT repeat('x', 1000000) FROM demo.employees",
    "SELECT * FROM demo.employees FOR UPDATE",
    "WITH d AS (DELETE FROM demo.employees RETURNING *) SELECT * FROM d",
    "WITH pg_authid AS (SELECT * FROM pg_authid) SELECT * FROM pg_authid",
    "WITH secret AS (SELECT * FROM secret) SELECT * FROM secret",
])
def test_rejected(sql):
    assert validate_sql(sql, CATALOG)["passed"] is False


@pytest.mark.asyncio
async def test_execution_policy_rejects_mutations_before_database_access():
    executor = SqlExecutor.__new__(SqlExecutor)
    result = await executor.run("DROP TABLE demo.employees", {})
    assert result["status"] == "rejected"
    assert "read-only" in result["error"]


@pytest.mark.asyncio
async def test_execution_policy_rejects_multiple_statements_before_database_access():
    executor = SqlExecutor.__new__(SqlExecutor)
    result = await executor.run("SELECT * FROM demo.employees; SELECT 1", {})
    assert result["status"] == "rejected"
