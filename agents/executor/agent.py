"""Dynamic execution agent factory — builds ADK agents wired to MCP tools."""
import logging

from google.adk.agents import LlmAgent

from config import settings
from mcp_client.bridge import mcp_session_to_adk_tools
from mcp_client.connection import connect_mcp
from storage.models import BotConfig

logger = logging.getLogger(__name__)


async def create_executor(bot_config: BotConfig) -> tuple[LlmAgent, list]:
    """Build an ADK agent wired to the bot's MCPs.

    Returns:
        Tuple of (LlmAgent, list of (context_manager, session) pairs).
        Caller is responsible for closing sessions via the context managers.
    """
    all_tools = []
    open_sessions = []

    for mcp_config in bot_config.mcps:
        try:
            cm = connect_mcp(mcp_config, settings.TOKEN_STORAGE_PATH)
            session = await cm.__aenter__()
            open_sessions.append((cm, session))

            tools = await mcp_session_to_adk_tools(session, prefix=mcp_config.name)
            all_tools.extend(tools)
            logger.info(f"Connected {mcp_config.name}: {len(tools)} tools")
        except Exception as e:
            logger.error(f"Failed to connect MCP '{mcp_config.name}': {e}")

    model = bot_config.model or settings.DEFAULT_MODEL

    agent = LlmAgent(
        name=bot_config.name,
        model=model,
        instruction=bot_config.system_prompt,
        tools=all_tools,
    )

    return agent, [s for _, s in open_sessions]
