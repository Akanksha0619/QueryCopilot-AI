POLICY_VERSION = "2026.11.1"
PROMPT_VERSION = "v1"

SQL_POLICY = (
    "Return exactly one read-only PostgreSQL SELECT statement (CTEs allowed). "
    "Use only the tables and columns in the supplied schema, with schema-qualified table names. "
    "No data or schema changes, no system catalogs, no administrative functions."
)
PYTHON_POLICY = (
    "Return self-contained Python 3.11 code. Allowed imports only: {imports}. "
    "No file, network, process, environment or dynamic-code access."
)
