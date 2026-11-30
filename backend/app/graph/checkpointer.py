from contextlib import asynccontextmanager


@asynccontextmanager
async def open_checkpointer(database_url: str):
    """Official LangGraph PostgreSQL saver over a small psycopg pool."""
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import AsyncConnectionPool

    dsn = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    async with AsyncConnectionPool(dsn, max_size=5, open=False,
                                   kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}) as pool:
        yield AsyncPostgresSaver(pool)
