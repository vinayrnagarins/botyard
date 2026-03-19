"""Tools available to the Intent Agent for building bots."""
import json
from datetime import datetime, timezone
from pathlib import Path

from config.catalog import McpCatalog
from storage.models import BotConfig, McpConfig


def lookup_mcp_catalog(names: list[str], catalog_path: str) -> dict:
    """Look up MCP servers by name in the catalog.

    Args:
        names: List of MCP names to look up (e.g., ["atlassian", "github"]).
        catalog_path: Path to the MCP catalog JSON file.

    Returns:
        Dict with "found" (list of MCP details) and "not_found" (list of names).
    """
    catalog = McpCatalog(Path(catalog_path))
    result = catalog.lookup(names)
    return {
        "found": [
            {
                "name": m.name,
                "display_name": m.display_name,
                "description": m.capabilities or [],
                "url": m.url,
                "transport": m.transport,
                "auth": m.auth,
            }
            for m in result["found"]
        ],
        "not_found": result["not_found"],
    }


def recommend_mcps(goal: str, catalog_path: str) -> list[dict]:
    """Recommend MCPs based on the user's goal description.

    Args:
        goal: Description of what the user wants to accomplish.
        catalog_path: Path to the MCP catalog JSON file.

    Returns:
        List of recommended MCPs with their details.
    """
    catalog = McpCatalog(Path(catalog_path))
    recs = catalog.recommend(goal)
    return [
        {
            "name": m.name,
            "display_name": m.display_name,
            "capabilities": m.capabilities or [],
        }
        for m in recs
    ]


async def save_bot_config(
    name: str,
    display_name: str,
    description: str,
    mcp_configs_json: str,
    system_prompt: str,
    context_json: str,
    created_by: str,
    db_url: str | None = None,
) -> str:
    """Save a new bot configuration to the database.

    Args:
        name: Bot keyword name (lowercase, no spaces).
        display_name: Human-readable name.
        description: What the bot does.
        mcp_configs_json: JSON string of McpConfig list.
        system_prompt: The system instruction for the execution agent.
        context_json: JSON string of context dict (e.g., {"jira_component": "..."}).
        created_by: Slack user ID.
        db_url: Optional database URL. Defaults to DATABASE_URL from settings.

    Returns:
        Success or error message.
    """
    try:
        from storage.db import BotStore, get_engine

        mcps = [McpConfig(**m) for m in json.loads(mcp_configs_json)]
        context = json.loads(context_json)

        config = BotConfig(
            name=name.lower().strip(),
            display_name=display_name,
            description=description,
            mcps=mcps,
            system_prompt=system_prompt,
            context=context,
            created_by=created_by,
            created_at=datetime.now(timezone.utc),
        )

        engine = get_engine(db_url)
        store = BotStore(engine)
        await store.initialize()
        await store.save_bot(config)
        await engine.dispose()
        return f"Successfully created bot '{name}'."
    except ValueError as e:
        return f"Error: {e}"
    except Exception as e:
        return f"Error saving bot: {e}"
