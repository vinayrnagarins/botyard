"""Seed mcp_integrations table from config/mcp_catalog.json (idempotent)."""

import json

from config.settings import MCP_CATALOG_PATH
from storage.db import McpStore, get_engine
from storage.models import McpConfig


async def seed_mcp_catalog():
    catalog = json.loads(MCP_CATALOG_PATH.read_text())
    engine = get_engine()
    store = McpStore(engine)

    for name, data in catalog.items():
        existing = await store.get_mcp(name)
        if existing is None:
            config = McpConfig(name=name, **data)
            await store.save_mcp(config)

    await engine.dispose()


if __name__ == "__main__":
    import asyncio

    asyncio.run(seed_mcp_catalog())
