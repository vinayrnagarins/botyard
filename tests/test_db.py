from datetime import datetime, timezone

import pytest

from storage.db import BotStore
from storage.models import BotConfig, McpConfig


@pytest.fixture
def tmp_db(tmp_path):
    return tmp_path / "test.db"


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
async def test_save_and_get(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    result = await store.get_bot("cataloginterfaces")
    assert result is not None
    assert result.name == "cataloginterfaces"
    assert result.mcps[0].name == "atlassian"


@pytest.mark.asyncio
async def test_get_nonexistent(tmp_db):
    store = BotStore(tmp_db)
    await store.initialize()
    result = await store.get_bot("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_list_bots(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    bots = await store.list_bots()
    assert len(bots) == 1
    assert bots[0].name == "cataloginterfaces"


@pytest.mark.asyncio
async def test_delete_bot(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    deleted = await store.delete_bot("cataloginterfaces")
    assert deleted is True
    result = await store.get_bot("cataloginterfaces")
    assert result is None


@pytest.mark.asyncio
async def test_save_duplicate_raises(tmp_db, sample_bot):
    store = BotStore(tmp_db)
    await store.initialize()
    await store.save_bot(sample_bot)
    with pytest.raises(ValueError, match="already exists"):
        await store.save_bot(sample_bot)
