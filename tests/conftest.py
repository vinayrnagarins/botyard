import sys
from pathlib import Path

# Add project root to Python path so imports work
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from config.settings import DATABASE_URL
from storage.db import BotStore, McpStore, ScheduleStore, metadata
from web.api.deps import get_bot_store, get_mcp_store, get_schedule_store
from web.api.main import app


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    engine = create_async_engine(DATABASE_URL, echo=False, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
        await conn.run_sync(metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def client(setup_db):
    engine = setup_db

    async def _bot_store():
        return BotStore(engine)

    async def _mcp_store():
        return McpStore(engine)

    async def _schedule_store():
        return ScheduleStore(engine)

    app.dependency_overrides[get_bot_store] = _bot_store
    app.dependency_overrides[get_mcp_store] = _mcp_store
    app.dependency_overrides[get_schedule_store] = _schedule_store

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c

    app.dependency_overrides.clear()
