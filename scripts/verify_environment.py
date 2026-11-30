"""Reports which backend dependencies are importable on this machine."""
import importlib.util
import shutil
import sys

MODULES = ["fastapi", "pydantic", "sqlalchemy", "alembic", "psycopg", "psycopg_pool", "langgraph",
           "langgraph.checkpoint.postgres", "langchain_core", "groq", "sqlglot",
           "av", "multipart", "uvicorn", "pytest"]


def available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


missing = [m for m in MODULES if not available(m)]
for module in MODULES:
    print(f"{'MISSING' if module in missing else 'ok     '} {module}")
print(f"{'ok     ' if shutil.which('ruff') else 'MISSING'} ruff (command)")
sys.exit(1 if missing else 0)
