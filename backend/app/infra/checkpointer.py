from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)
checkpoint_pool: AsyncConnectionPool | None = None


async def init_checkpointer() -> AsyncPostgresSaver:
    global checkpoint_pool
    checkpoint_pool = AsyncConnectionPool(
        conninfo=settings.db.checkpoint_url, min_size=1, max_size=5,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}, open=False,
    )
    await checkpoint_pool.open(wait=True)
    checkpointer = AsyncPostgresSaver(checkpoint_pool)
    await checkpointer.setup()
    logger.info("Checkpointer 初始化完成")
    return checkpointer


async def close_checkpointer() -> None:
    global checkpoint_pool
    if checkpoint_pool is not None:
        await checkpoint_pool.close()
        checkpoint_pool = None
        logger.info("Checkpointer 连接池已关闭")
