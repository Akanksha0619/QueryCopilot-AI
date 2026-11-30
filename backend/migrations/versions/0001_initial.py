"""initial application tables"""
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql"


def _run(filename: str) -> None:
    for statement in (SQL / filename).read_text().split(";"):
        if statement.strip():
            op.execute(statement)


def upgrade() -> None:
    _run("0001_up.sql")


def downgrade() -> None:
    _run("0001_down.sql")
