"""One-shot migration job: application schema (Alembic) plus LangGraph's own checkpoint tables."""
import asyncio

from alembic import command
from alembic.config import Config

from app.core.config import get_settings
from app.graph.checkpointer import open_checkpointer


async def setup_checkpoints() -> None:
    async with open_checkpointer(get_settings().database_url) as saver:
        await saver.setup()


def main() -> None:
    command.upgrade(Config("alembic.ini"), "head")
    asyncio.run(setup_checkpoints())


if __name__ == "__main__":
    main()
