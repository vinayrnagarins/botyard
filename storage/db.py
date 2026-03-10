from pathlib import Path

import aiosqlite

from storage.models import BotConfig


class BotStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path

    async def initialize(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS bots (
                    name TEXT PRIMARY KEY,
                    config JSON NOT NULL,
                    created_by TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.commit()

    async def save_bot(self, config: BotConfig):
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT 1 FROM bots WHERE name = ?", (config.name,)
            )
            if await cursor.fetchone():
                raise ValueError(f"Bot '{config.name}' already exists")
            await db.execute(
                "INSERT INTO bots (name, config, created_by, created_at) VALUES (?, ?, ?, ?)",
                (config.name, config.model_dump_json(), config.created_by, config.created_at.isoformat()),
            )
            await db.commit()

    async def get_bot(self, name: str) -> BotConfig | None:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT config FROM bots WHERE name = ?", (name,))
            row = await cursor.fetchone()
            if row is None:
                return None
            return BotConfig.model_validate_json(row[0])

    async def list_bots(self) -> list[BotConfig]:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT config FROM bots ORDER BY created_at DESC")
            rows = await cursor.fetchall()
            return [BotConfig.model_validate_json(row[0]) for row in rows]

    async def delete_bot(self, name: str) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("DELETE FROM bots WHERE name = ?", (name,))
            await db.commit()
            return cursor.rowcount > 0
