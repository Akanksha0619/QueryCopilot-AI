"""Persist user-edited source while preserving original generated code."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("messages", sa.Column("edited_code", sa.Text(), nullable=True))
    op.add_column("messages", sa.Column("ai_edited_code", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("messages", "ai_edited_code")
    op.drop_column("messages", "edited_code")
