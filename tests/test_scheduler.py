"""Tests for the Postgres polling scheduler."""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
import pytest_asyncio

from config.settings import DATABASE_URL
from scheduler.loop import scheduler_loop
from scheduler.utils import compute_next_run, validate_cron_expr
from storage.db import BotStore, ScheduleStore, get_engine, metadata
from storage.models import BotConfig, McpConfig, Schedule


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def engine():
    eng = get_engine(DATABASE_URL)
    async with eng.begin() as conn:
        await conn.run_sync(metadata.create_all)
    yield eng
    async with eng.begin() as conn:
        await conn.run_sync(metadata.drop_all)
    await eng.dispose()


@pytest_asyncio.fixture
async def schedule_store(engine):
    return ScheduleStore(engine)


@pytest_asyncio.fixture
async def bot_store(engine):
    return BotStore(engine)


def _make_bot(name: str = "test-bot") -> BotConfig:
    return BotConfig(
        name=name,
        display_name="Test Bot",
        description="A test bot",
        mcps=[
            McpConfig(
                name="test-mcp",
                display_name="Test MCP",
                transport="stdio",
                command="echo",
                args=["hello"],
            )
        ],
        system_prompt="You are a test bot.",
        context={},
        created_by="test",
        created_at=datetime.now(timezone.utc),
    )


def _make_schedule(
    bot_name: str = "test-bot",
    cron_expr: str = "*/5 * * * *",
    next_run_at: datetime | None = None,
) -> Schedule:
    return Schedule(
        id=uuid4(),
        bot_name=bot_name,
        cron_expr=cron_expr,
        query="What is the status?",
        slack_channel="#test",
        enabled=True,
        next_run_at=next_run_at or datetime.now(timezone.utc) - timedelta(minutes=1),
        created_by="test",
        created_at=datetime.now(timezone.utc),
    )


# ---------------------------------------------------------------------------
# Tests: compute_next_run
# ---------------------------------------------------------------------------

class TestComputeNextRun:
    def test_every_5_minutes(self):
        base = datetime(2026, 3, 19, 10, 0, 0, tzinfo=timezone.utc)
        nxt = compute_next_run("*/5 * * * *", base)
        assert nxt == datetime(2026, 3, 19, 10, 5, 0, tzinfo=timezone.utc)

    def test_hourly(self):
        base = datetime(2026, 3, 19, 10, 30, 0, tzinfo=timezone.utc)
        nxt = compute_next_run("0 * * * *", base)
        assert nxt == datetime(2026, 3, 19, 11, 0, 0, tzinfo=timezone.utc)

    def test_daily_at_midnight(self):
        base = datetime(2026, 3, 19, 0, 0, 0, tzinfo=timezone.utc)
        nxt = compute_next_run("0 0 * * *", base)
        assert nxt == datetime(2026, 3, 20, 0, 0, 0, tzinfo=timezone.utc)

    def test_weekly_monday(self):
        # 2026-03-19 is a Thursday
        base = datetime(2026, 3, 19, 12, 0, 0, tzinfo=timezone.utc)
        nxt = compute_next_run("0 9 * * 1", base)
        # Next Monday is 2026-03-23
        assert nxt == datetime(2026, 3, 23, 9, 0, 0, tzinfo=timezone.utc)

    def test_every_minute(self):
        base = datetime(2026, 3, 19, 10, 0, 0, tzinfo=timezone.utc)
        nxt = compute_next_run("* * * * *", base)
        assert nxt == datetime(2026, 3, 19, 10, 1, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Tests: validate_cron_expr
# ---------------------------------------------------------------------------

class TestValidateCronExpr:
    def test_valid_expressions(self):
        assert validate_cron_expr("*/5 * * * *") is True
        assert validate_cron_expr("0 0 * * *") is True
        assert validate_cron_expr("0 9 * * 1") is True
        assert validate_cron_expr("* * * * *") is True
        assert validate_cron_expr("30 2 1 * *") is True

    def test_invalid_expressions(self):
        assert validate_cron_expr("not a cron") is False
        assert validate_cron_expr("") is False
        assert validate_cron_expr("60 * * * *") is False
        assert validate_cron_expr("* * * *") is False  # too few fields


# ---------------------------------------------------------------------------
# Tests: scheduler_loop — claim and execute
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_scheduler_claims_and_executes(bot_store, schedule_store):
    """Scheduler claims a due schedule and calls the executor."""
    bot = _make_bot()
    await bot_store.save_bot(bot)

    schedule = _make_schedule()
    await schedule_store.save_schedule(schedule)

    mock_app = MagicMock()
    mock_app.client.chat_postMessage = AsyncMock()

    with patch("scheduler.loop._execute_schedule", new_callable=AsyncMock) as mock_exec:
        async def _run_one_tick():
            claimed = await schedule_store.claim_due_schedule("test-instance")
            assert claimed is not None
            assert claimed.id == schedule.id
            await mock_exec(claimed, bot_store, mock_app)
            nxt = compute_next_run(claimed.cron_expr, datetime.now(timezone.utc))
            await schedule_store.release_schedule(claimed.id, nxt)

        await _run_one_tick()
        mock_exec.assert_called_once()

    # Verify schedule was released
    updated = await schedule_store.get_schedule(schedule.id)
    assert updated.locked_by is None
    assert updated.last_run_at is not None
    assert updated.next_run_at > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_scheduler_skips_when_no_due(schedule_store, bot_store):
    """Scheduler returns None when no schedules are due."""
    claimed = await schedule_store.claim_due_schedule("test-instance")
    assert claimed is None


@pytest.mark.asyncio
async def test_scheduler_skips_future_schedule(bot_store, schedule_store):
    """Scheduler does not claim a schedule with future next_run_at."""
    bot = _make_bot()
    await bot_store.save_bot(bot)

    schedule = _make_schedule(
        next_run_at=datetime.now(timezone.utc) + timedelta(hours=1)
    )
    await schedule_store.save_schedule(schedule)

    claimed = await schedule_store.claim_due_schedule("test-instance")
    assert claimed is None


# ---------------------------------------------------------------------------
# Tests: stale lock recovery
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_stale_lock_recovery(bot_store, schedule_store):
    """A schedule locked more than 5 minutes ago can be reclaimed."""
    bot = _make_bot()
    await bot_store.save_bot(bot)

    schedule = _make_schedule()
    await schedule_store.save_schedule(schedule)

    # Simulate stale lock by directly updating the row
    await schedule_store.update_schedule(
        schedule.id,
        locked_by="old-instance",
        locked_at=datetime.now(timezone.utc) - timedelta(minutes=6),
    )

    # Another instance should be able to claim it
    claimed = await schedule_store.claim_due_schedule("new-instance")
    assert claimed is not None
    assert claimed.id == schedule.id
    assert claimed.locked_by == "new-instance"


@pytest.mark.asyncio
async def test_fresh_lock_not_reclaimed(bot_store, schedule_store):
    """A schedule locked less than 5 minutes ago cannot be reclaimed."""
    bot = _make_bot()
    await bot_store.save_bot(bot)

    schedule = _make_schedule()
    await schedule_store.save_schedule(schedule)

    # Simulate fresh lock
    await schedule_store.update_schedule(
        schedule.id,
        locked_by="active-instance",
        locked_at=datetime.now(timezone.utc) - timedelta(minutes=2),
    )

    claimed = await schedule_store.claim_due_schedule("other-instance")
    assert claimed is None


# ---------------------------------------------------------------------------
# Tests: scheduler_loop integration (with mocked executor)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_scheduler_loop_runs_once(bot_store, schedule_store):
    """scheduler_loop claims and executes one schedule, then we cancel it."""
    bot = _make_bot()
    await bot_store.save_bot(bot)

    schedule = _make_schedule()
    await schedule_store.save_schedule(schedule)

    mock_app = MagicMock()
    mock_app.client.chat_postMessage = AsyncMock()

    executed = asyncio.Event()

    async def fake_execute(sched, bs, sa):
        executed.set()

    released = asyncio.Event()
    original_release = schedule_store.release_schedule

    async def release_and_signal(sid, nra):
        await original_release(sid, nra)
        released.set()

    schedule_store.release_schedule = release_and_signal

    with patch("scheduler.loop._execute_schedule", side_effect=fake_execute):
        task = asyncio.create_task(
            scheduler_loop("loop-test", schedule_store, bot_store, mock_app)
        )

        try:
            await asyncio.wait_for(released.wait(), timeout=5)
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

    assert executed.is_set()

    # Verify schedule was released with a future next_run_at
    updated = await schedule_store.get_schedule(schedule.id)
    assert updated.locked_by is None
    assert updated.next_run_at > datetime.now(timezone.utc)
