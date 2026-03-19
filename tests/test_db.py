from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from config.settings import DATABASE_URL
from storage.db import BotStore, metadata
from storage.models import BotConfig, McpConfig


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


@pytest.fixture
def sample_bot():
    return BotConfig(
        name="cataloginterfaces",
        display_name="Catalog Interfaces Bot",
        description="Track work for the Catalog Interfaces team",
        mcps=[
            McpConfig(
                name="atlassian",
                display_name="Atlassian",
                transport="http",
                url="https://example.com/mcp",
                auth="runlayer_oauth",
                capabilities=["jira_search"],
            )
        ],
        system_prompt="You help track work.",
        context={"jira_component": "Catalog Interfaces"},
        created_by="U12345",
        created_at=datetime.now(timezone.utc),
    )


@pytest.mark.asyncio
async def test_save_and_get(setup_db, sample_bot):
    store = BotStore(setup_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    result = await store.get_bot("cataloginterfaces")
    assert result is not None
    assert result.name == "cataloginterfaces"
    assert result.mcps[0].name == "atlassian"


@pytest.mark.asyncio
async def test_get_nonexistent(setup_db):
    store = BotStore(setup_db)
    await store.initialize()
    result = await store.get_bot("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_list_bots(setup_db, sample_bot):
    store = BotStore(setup_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    bots = await store.list_bots()
    assert len(bots) == 1
    assert bots[0].name == "cataloginterfaces"


@pytest.mark.asyncio
async def test_delete_bot(setup_db, sample_bot):
    store = BotStore(setup_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    deleted = await store.delete_bot("cataloginterfaces")
    assert deleted is True
    result = await store.get_bot("cataloginterfaces")
    assert result is None


@pytest.mark.asyncio
async def test_save_duplicate_raises(setup_db, sample_bot):
    store = BotStore(setup_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    with pytest.raises(ValueError, match="already exists"):
        await store.save_bot(sample_bot)
