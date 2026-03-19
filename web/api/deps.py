from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncEngine

from config.settings import DATABASE_URL
from storage.db import BotStore, McpStore, ScheduleStore, get_engine


@lru_cache
def _get_engine() -> AsyncEngine:
    return get_engine(DATABASE_URL)


async def get_bot_store() -> BotStore:
    return BotStore(_get_engine())


async def get_mcp_store() -> McpStore:
    return McpStore(_get_engine())


async def get_schedule_store() -> ScheduleStore:
    return ScheduleStore(_get_engine())
