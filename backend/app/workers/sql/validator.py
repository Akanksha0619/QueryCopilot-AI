"""SQLGlot AST validation with an allowlist built from the approved catalog. SQL is never executed."""
from app.workers.schema.models import Catalog

# Functions SQLGlot does not model are rejected unless listed here (blocks pg_sleep, dblink, ...).
ALLOWED_ANONYMOUS_FUNCTIONS = frozenset({"age", "date_part", "make_date", "btrim", "to_number"})
# SQLGlot models many PostgreSQL functions as dedicated AST nodes rather than Anonymous.
# Keep these deliberately bounded; functions that can expand input (repeat/lpad/replace),
# perform I/O, inspect catalogs, sleep, or mutate state are not admitted by default.
ALLOWED_NATIVE_FUNCTIONS = frozenset({
    "abs", "avg", "bit_and", "bit_or", "bool_and", "bool_or", "cast", "ceil", "ceiling", "coalesce",
    "concat", "concat_ws", "count", "current_date", "current_timestamp", "date_part", "date_trunc", "extract",
    "floor", "greatest", "least", "length", "char_length", "lower", "upper", "ltrim", "rtrim", "trim",
    "max", "min", "mod", "now", "nullif", "round", "sign", "string_agg", "substring", "sum", "variance",
    "stddev", "stddev_pop", "stddev_samp", "var_pop", "var_samp", "json_agg", "jsonb_agg", "age", "make_date",
    "btrim", "to_number",
})
MAX_SQL_CHARS = 20_000


def _result(errors: list[dict]) -> dict:
    return {"passed": not errors, "errors": errors, "warnings": [],
            "checks": ["sqlglot_parse", "single_statement", "read_only_policy", "table_allowlist",
                       "column_allowlist", "function_policy"],
            "note": "Static validation only. The SQL was not executed against any database."}


def _error(code: str, message: str) -> dict:
    return {"code": code, "message": message, "line": None}


def validate_sql(sql: str, catalog: Catalog) -> dict:
    try:
        import sqlglot
        from sqlglot import exp
        from sqlglot.errors import SqlglotError
        from sqlglot.optimizer.qualify import qualify
        from sqlglot.optimizer.scope import traverse_scope
    except ImportError:
        return _result([_error("validator_unavailable", "SQLGlot is not installed, so SQL cannot be approved.")])

    if len(sql) > MAX_SQL_CHARS:
        return _result([_error("too_large", "Generated SQL is too large.")])
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except (SqlglotError, RecursionError):
        return _result([_error("sql_syntax_error", "SQL syntax error.")])
    if len(statements) != 1:
        return _result([_error("multiple_statements", "Exactly one SQL statement is allowed.")])
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        return _result([_error("disallowed_statement", "Only read-only SELECT statements are allowed.")])

    errors: list[dict] = []
    forbidden = tuple(getattr(exp, n) for n in (
        "Insert", "Update", "Delete", "Merge", "Create", "Drop", "Alter", "AlterTable", "TruncateTable",
        "Command", "Into", "Lock", "Copy", "Grant", "Set", "Transaction", "Commit", "Rollback") if hasattr(exp, n))
    for node in tree.walk():
        if isinstance(node, forbidden):
            errors.append(_error("disallowed_construct", f"Disallowed construct: {type(node).__name__}"))
        elif isinstance(node, exp.With) and node.args.get("recursive"):
            errors.append(_error("disallowed_construct", "Recursive CTEs are not allowed."))
        elif isinstance(node, exp.Anonymous) and node.name.lower() not in ALLOWED_ANONYMOUS_FUNCTIONS:
            errors.append(_error("disallowed_function", f"Function is not allowed: {node.name}"))
        elif isinstance(node, exp.Func) and not isinstance(node, exp.Anonymous):
            function_name = node.sql_name().lower()
            if function_name not in ALLOWED_NATIVE_FUNCTIONS:
                errors.append(_error("disallowed_function", f"Function is not allowed: {function_name}"))
        elif isinstance(node, exp.Table):
            # Checked on every table node so a CTE cannot shadow a system object.
            schema, name = node.db.lower(), node.name.lower()
            if name.startswith("pg_") or schema.startswith("pg_") or schema == "information_schema" or node.catalog:
                errors.append(_error("unauthorized_table", "System or cross-database references are not allowed."))
    if errors:
        return _result(errors)

    allowed = {(t.schema_name.lower(), t.name.lower()): t for t in catalog.tables}
    try:
        for scope in traverse_scope(tree):
            for source in scope.sources.values():
                if isinstance(source, exp.Table):
                    if not isinstance(source.this, exp.Identifier):
                        errors.append(_error("disallowed_construct", "Table functions are not allowed."))
                    elif (source.db.lower(), source.name.lower()) not in allowed:
                        label = f"{source.db}.{source.name}" if source.db else source.name
                        errors.append(_error("unauthorized_table",
                                             f"Unauthorized or unqualified table reference: {label}"))
        if errors:
            return _result(errors)
        mapping: dict = {}
        for (schema, name), table in allowed.items():
            mapping.setdefault(schema, {})[name] = {c.name.lower(): c.type for c in table.columns}
        qualify(tree.copy(), dialect="postgres", schema=mapping, validate_qualify_columns=True)
    except (SqlglotError, RecursionError, KeyError, ValueError):
        return _result(errors + [_error("unauthorized_column", "A column reference is unknown, ambiguous or not allowed.")])
    return _result(errors)
