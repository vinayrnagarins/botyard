"""Tests for PostgreSQL storage layer. Requires running Postgres (docker compose up -d)."""

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncEngine

from storage.db import BotStore, McpStore, ScheduleStore, get_engine, metadata
from storage.models import BotConfig, McpConfig, Schedule

TEST_DB_URL = "postgresql+asyncpg://botyard:botyard@localhost:5433/botyard"


@pytest_asyncio.fixture
async def engine():
    eng = get_engine(TEST_DB_URL)
    async with eng.begin() as conn:
        await conn.run_sync(metadata.create_all)
    yield eng
    # Clean up tables after each test
    async with eng.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def bot_store(engine: AsyncEngine):
    return BotStore(engine)


@pytest_asyncio.fixture
async def mcp_store(engine: AsyncEngine):
    return McpStore(engine)


@pytest_asyncio.fixture
async def schedule_store(engine: AsyncEngine, bot_store: BotStore):
    # schedules FK requires a bot
    return ScheduleStore(engine)


def make_bot(name: str = "test-bot", **overrides) -> BotConfig:
    defaults = dict(
        name=name,
        display_name="Test Bot",
        description="A test bot",
        mcps=[],
        system_prompt="You are a test bot.",
        context={},
        created_by="tester",
        created_at=datetime.now(timezone.utc),
    )
    defaults.update(overrides)
    return BotConfig(**defaults)


def make_mcp(name: str = "test-mcp", **overrides) -> McpConfig:
    defaults = dict(
        name=name,
        display_name="Test MCP",
        description="A test MCP",
        transport="http",
        url="https://example.com/mcp",
    )
    defaults.update(overrides)
    return McpConfig(**defaults)


def make_schedule(bot_name: str = "test-bot", **overrides) -> Schedule:
    defaults = dict(
        id=uuid.uuid4(),
        bot_name=bot_name,
        cron_expr="*/5 * * * *",
        query="test query",
        slack_channel="#test",
        enabled=True,
        next_run_at=datetime.now(timezone.utc),
        created_by="tester",
        created_at=datetime.now(timezone.utc),
    )
    defaults.update(overrides)
    return Schedule(**defaults)


# === BotStore Tests ===


@pytest.mark.asyncio
async def test_save_and_get_bot(bot_store: BotStore):
    bot = make_bot()
    await bot_store.save_bot(bot)
    result = await bot_store.get_bot("test-bot")
    assert result is not None
    assert result.name == "test-bot"
    assert result.display_name == "Test Bot"


@pytest.mark.asyncio
async def test_save_duplicate_bot_raises(bot_store: BotStore):
    bot = make_bot()
    await bot_store.save_bot(bot)
    with pytest.raises(ValueError, match="already exists"):
        await bot_store.save_bot(bot)


@pytest.mark.asyncio
async def test_get_nonexistent_bot(bot_store: BotStore):
    result = await bot_store.get_bot("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_list_bots(bot_store: BotStore):
    await bot_store.save_bot(make_bot("bot-a"))
    await bot_store.save_bot(make_bot("bot-b"))
    bots = await bot_store.list_bots()
    assert len(bots) == 2
    names = {b.name for b in bots}
    assert names == {"bot-a", "bot-b"}


@pytest.mark.asyncio
async def test_delete_bot(bot_store: BotStore):
    await bot_store.save_bot(make_bot())
    deleted = await bot_store.delete_bot("test-bot")
    assert deleted is True
    assert await bot_store.get_bot("test-bot") is None


@pytest.mark.asyncio
async def test_delete_nonexistent_bot(bot_store: BotStore):
    deleted = await bot_store.delete_bot("nonexistent")
    assert deleted is False


@pytest.mark.asyncio
async def test_update_bot(bot_store: BotStore):
    bot = make_bot()
    await bot_store.save_bot(bot)
    bot.description = "Updated description"
    await bot_store.update_bot("test-bot", bot)
    result = await bot_store.get_bot("test-bot")
    assert result is not None
    assert result.description == "Updated description"
    assert result.updated_at is not None


# === McpStore Tests ===


@pytest.mark.asyncio
async def test_save_and_get_mcp(mcp_store: McpStore):
    mcp = make_mcp()
    await mcp_store.save_mcp(mcp)
    result = await mcp_store.get_mcp("test-mcp")
    assert result is not None
    assert result.display_name == "Test MCP"


@pytest.mark.asyncio
async def test_save_duplicate_mcp_raises(mcp_store: McpStore):
    mcp = make_mcp()
    await mcp_store.save_mcp(mcp)
    with pytest.raises(ValueError, match="already exists"):
        await mcp_store.save_mcp(mcp)


@pytest.mark.asyncio
async def test_list_mcps(mcp_store: McpStore):
    await mcp_store.save_mcp(make_mcp("mcp-a"))
    await mcp_store.save_mcp(make_mcp("mcp-b"))
    mcps = await mcp_store.list_mcps()
    assert len(mcps) == 2


@pytest.mark.asyncio
async def test_delete_mcp(mcp_store: McpStore):
    await mcp_store.save_mcp(make_mcp())
    deleted = await mcp_store.delete_mcp("test-mcp")
    assert deleted is True
    assert await mcp_store.get_mcp("test-mcp") is None


@pytest.mark.asyncio
async def test_update_mcp(mcp_store: McpStore):
    mcp = make_mcp()
    await mcp_store.save_mcp(mcp)
    mcp.description = "Updated"
    await mcp_store.update_mcp("test-mcp", mcp)
    result = await mcp_store.get_mcp("test-mcp")
    assert result is not None
    assert result.description == "Updated"


# === ScheduleStore Tests ===


@pytest.mark.asyncio
async def test_save_and_get_schedule(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot())
    sched = make_schedule()
    await schedule_store.save_schedule(sched)
    result = await schedule_store.get_schedule(sched.id)
    assert result is not None
    assert result.bot_name == "test-bot"
    assert result.cron_expr == "*/5 * * * *"


@pytest.mark.asyncio
async def test_list_schedules(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot())
    await schedule_store.save_schedule(make_schedule())
    await schedule_store.save_schedule(make_schedule())
    schedules = await schedule_store.list_schedules()
    assert len(schedules) == 2


@pytest.mark.asyncio
async def test_list_schedules_by_bot(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot("bot-a"))
    await bot_store.save_bot(make_bot("bot-b"))
    await schedule_store.save_schedule(make_schedule(bot_name="bot-a"))
    await schedule_store.save_schedule(make_schedule(bot_name="bot-b"))
    schedules = await schedule_store.list_schedules(bot_name="bot-a")
    assert len(schedules) == 1
    assert schedules[0].bot_name == "bot-a"


@pytest.mark.asyncio
async def test_delete_schedule(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot())
    sched = make_schedule()
    await schedule_store.save_schedule(sched)
    deleted = await schedule_store.delete_schedule(sched.id)
    assert deleted is True
    assert await schedule_store.get_schedule(sched.id) is None


@pytest.mark.asyncio
async def test_update_schedule(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot())
    sched = make_schedule()
    await schedule_store.save_schedule(sched)
    await schedule_store.update_schedule(sched.id, enabled=False)
    result = await schedule_store.get_schedule(sched.id)
    assert result is not None
    assert result.enabled is False


@pytest.mark.asyncio
async def test_claim_due_schedule(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot())
    sched = make_schedule(next_run_at=datetime(2020, 1, 1, tzinfo=timezone.utc))
    await schedule_store.save_schedule(sched)
    claimed = await schedule_store.claim_due_schedule("worker-1")
    assert claimed is not None
    assert claimed.id == sched.id
    assert claimed.locked_by == "worker-1"


@pytest.mark.asyncio
async def test_claim_skips_locked(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot())
    sched = make_schedule(
        next_run_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        locked_by="worker-1",
        locked_at=datetime.now(timezone.utc),
    )
    await schedule_store.save_schedule(sched)
    claimed = await schedule_store.claim_due_schedule("worker-2")
    assert claimed is None


@pytest.mark.asyncio
async def test_release_schedule(bot_store: BotStore, schedule_store: ScheduleStore):
    await bot_store.save_bot(make_bot())
    sched = make_schedule(next_run_at=datetime(2020, 1, 1, tzinfo=timezone.utc))
    await schedule_store.save_schedule(sched)
    claimed = await schedule_store.claim_due_schedule("worker-1")
    assert claimed is not None

    new_next = datetime(2025, 1, 1, tzinfo=timezone.utc)
    await schedule_store.release_schedule(claimed.id, new_next)
    result = await schedule_store.get_schedule(claimed.id)
    assert result is not None
    assert result.locked_by is None
    assert result.last_run_at is not None
    assert result.next_run_at == new_next
