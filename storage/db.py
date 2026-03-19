from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON, UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from config.settings import DATABASE_URL
from storage.models import BotConfig, McpConfig, Schedule

metadata = sa.MetaData()

bots_table = sa.Table(
    "bots",
    metadata,
    sa.Column("name", sa.Text, primary_key=True),
    sa.Column("config", JSON, nullable=False),
    sa.Column("created_by", sa.Text, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
)

mcp_integrations_table = sa.Table(
    "mcp_integrations",
    metadata,
    sa.Column("name", sa.Text, primary_key=True),
    sa.Column("config", JSON, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
)

schedules_table = sa.Table(
    "schedules",
    metadata,
    sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
    sa.Column("bot_name", sa.Text, sa.ForeignKey("bots.name"), nullable=False),
    sa.Column("cron_expr", sa.Text, nullable=False),
    sa.Column("query", sa.Text, nullable=False),
    sa.Column("slack_channel", sa.Text, nullable=False),
    sa.Column("enabled", sa.Boolean, server_default=sa.text("true")),
    sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("locked_by", sa.Text, nullable=True),
    sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("created_by", sa.Text, nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
)


def get_engine(url: str | None = None) -> AsyncEngine:
    return create_async_engine(url or DATABASE_URL, echo=False)


class BotStore:
    def __init__(self, engine: AsyncEngine):
        self.engine = engine

    async def initialize(self):
        async with self.engine.begin() as conn:
            await conn.run_sync(metadata.create_all)

    async def save_bot(self, config: BotConfig):
        async with self.engine.begin() as conn:
            existing = await conn.execute(
                sa.select(bots_table.c.name).where(bots_table.c.name == config.name)
            )
            if existing.fetchone():
                raise ValueError(f"Bot '{config.name}' already exists")
            await conn.execute(
                bots_table.insert().values(
                    name=config.name,
                    config=config.model_dump(mode="json"),
                    created_by=config.created_by,
                    created_at=config.created_at,
                )
            )

    async def get_bot(self, name: str) -> BotConfig | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(bots_table.c.config).where(bots_table.c.name == name)
                )
            ).fetchone()
            if row is None:
                return None
            return BotConfig.model_validate(row[0])

    async def list_bots(self) -> list[BotConfig]:
        async with self.engine.connect() as conn:
            rows = (
                await conn.execute(
                    sa.select(bots_table.c.config).order_by(bots_table.c.created_at.desc())
                )
            ).fetchall()
            return [BotConfig.model_validate(r[0]) for r in rows]

    async def delete_bot(self, name: str) -> bool:
        async with self.engine.begin() as conn:
            result = await conn.execute(
                bots_table.delete().where(bots_table.c.name == name)
            )
            return result.rowcount > 0

    async def update_bot(self, name: str, config: BotConfig):
        now = datetime.now(timezone.utc)
        config.updated_at = now
        async with self.engine.begin() as conn:
            result = await conn.execute(
                bots_table.update()
                .where(bots_table.c.name == name)
                .values(
                    config=config.model_dump(mode="json"),
                    updated_at=now,
                )
            )
            if result.rowcount == 0:
                raise ValueError(f"Bot '{name}' not found")


class McpStore:
    def __init__(self, engine: AsyncEngine):
        self.engine = engine

    async def save_mcp(self, config: McpConfig):
        async with self.engine.begin() as conn:
            existing = await conn.execute(
                sa.select(mcp_integrations_table.c.name).where(
                    mcp_integrations_table.c.name == config.name
                )
            )
            if existing.fetchone():
                raise ValueError(f"MCP '{config.name}' already exists")
            await conn.execute(
                mcp_integrations_table.insert().values(
                    name=config.name,
                    config=config.model_dump(mode="json"),
                )
            )

    async def get_mcp(self, name: str) -> McpConfig | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(mcp_integrations_table.c.config).where(
                        mcp_integrations_table.c.name == name
                    )
                )
            ).fetchone()
            if row is None:
                return None
            return McpConfig.model_validate(row[0])

    async def list_mcps(self) -> list[McpConfig]:
        async with self.engine.connect() as conn:
            rows = (
                await conn.execute(
                    sa.select(mcp_integrations_table.c.config).order_by(
                        mcp_integrations_table.c.created_at.desc()
                    )
                )
            ).fetchall()
            return [McpConfig.model_validate(r[0]) for r in rows]

    async def delete_mcp(self, name: str) -> bool:
        async with self.engine.begin() as conn:
            result = await conn.execute(
                mcp_integrations_table.delete().where(
                    mcp_integrations_table.c.name == name
                )
            )
            return result.rowcount > 0

    async def update_mcp(self, name: str, config: McpConfig):
        now = datetime.now(timezone.utc)
        async with self.engine.begin() as conn:
            result = await conn.execute(
                mcp_integrations_table.update()
                .where(mcp_integrations_table.c.name == name)
                .values(
                    config=config.model_dump(mode="json"),
                    updated_at=now,
                )
            )
            if result.rowcount == 0:
                raise ValueError(f"MCP '{name}' not found")


class ScheduleStore:
    def __init__(self, engine: AsyncEngine):
        self.engine = engine

    async def save_schedule(self, schedule: Schedule):
        async with self.engine.begin() as conn:
            await conn.execute(
                schedules_table.insert().values(
                    id=schedule.id,
                    bot_name=schedule.bot_name,
                    cron_expr=schedule.cron_expr,
                    query=schedule.query,
                    slack_channel=schedule.slack_channel,
                    enabled=schedule.enabled,
                    next_run_at=schedule.next_run_at,
                    last_run_at=schedule.last_run_at,
                    locked_by=schedule.locked_by,
                    locked_at=schedule.locked_at,
                    created_by=schedule.created_by,
                    created_at=schedule.created_at,
                )
            )

    async def get_schedule(self, schedule_id: UUID) -> Schedule | None:
        async with self.engine.connect() as conn:
            row = (
                await conn.execute(
                    sa.select(schedules_table).where(schedules_table.c.id == schedule_id)
                )
            ).fetchone()
            if row is None:
                return None
            return Schedule.model_validate(dict(row._mapping))

    async def list_schedules(self, bot_name: str | None = None) -> list[Schedule]:
        async with self.engine.connect() as conn:
            q = sa.select(schedules_table).order_by(schedules_table.c.created_at.desc())
            if bot_name:
                q = q.where(schedules_table.c.bot_name == bot_name)
            rows = (await conn.execute(q)).fetchall()
            return [Schedule.model_validate(dict(r._mapping)) for r in rows]

    async def delete_schedule(self, schedule_id: UUID) -> bool:
        async with self.engine.begin() as conn:
            result = await conn.execute(
                schedules_table.delete().where(schedules_table.c.id == schedule_id)
            )
            return result.rowcount > 0

    async def update_schedule(self, schedule_id: UUID, **kwargs):
        async with self.engine.begin() as conn:
            result = await conn.execute(
                schedules_table.update()
                .where(schedules_table.c.id == schedule_id)
                .values(**kwargs)
            )
            if result.rowcount == 0:
                raise ValueError(f"Schedule '{schedule_id}' not found")

    async def claim_due_schedule(self, instance_id: str) -> Schedule | None:
        now = datetime.now(timezone.utc)
        stale_threshold = datetime(
            now.year, now.month, now.day, now.hour, now.minute, now.second,
            tzinfo=timezone.utc
        )
        from datetime import timedelta
        stale_threshold = now - timedelta(minutes=5)

        async with self.engine.begin() as conn:
            row = (
                await conn.execute(
                    sa.text(
                        """
                        UPDATE schedules
                        SET locked_by = :instance_id, locked_at = :now
                        WHERE id = (
                            SELECT id FROM schedules
                            WHERE enabled = true
                              AND next_run_at <= :now
                              AND (locked_by IS NULL OR locked_at < :stale)
                            ORDER BY next_run_at
                            FOR UPDATE SKIP LOCKED
                            LIMIT 1
                        )
                        RETURNING *
                        """
                    ),
                    {"instance_id": instance_id, "now": now, "stale": stale_threshold},
                )
            ).fetchone()
            if row is None:
                return None
            return Schedule.model_validate(dict(row._mapping))

    async def release_schedule(self, schedule_id: UUID, next_run_at: datetime):
        now = datetime.now(timezone.utc)
        async with self.engine.begin() as conn:
            await conn.execute(
                schedules_table.update()
                .where(schedules_table.c.id == schedule_id)
                .values(
                    locked_by=None,
                    locked_at=None,
                    last_run_at=now,
                    next_run_at=next_run_at,
                )
            )
