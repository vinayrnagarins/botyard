"""Intent Agent — understands bot-building requests and creates bot configs."""
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.tools import FunctionTool

from config import settings


INTENT_INSTRUCTION = """You are the Botyard Intent Agent. Your job is to understand requests to build new bots and create their configurations.

When a user asks to build a bot:
1. Extract the bot name, requested MCPs, and the user's goal from their message.
2. Call lookup_mcps to check which MCPs are available in the catalog.
3. Call recommend_mcps with the user's goal to suggest additional useful MCPs.
4. Compose a clear summary for the user showing:
   - Bot name (confirm it's a valid keyword — lowercase, no spaces, no special characters)
   - Found MCPs and their capabilities
   - Any MCPs that weren't found (suggest alternatives from the catalog)
   - Recommended additional MCPs with reasons
   - The system prompt you'll generate for the execution agent
   - Any context extracted (e.g., JIRA component, team name)
5. Ask the user to confirm with "yes" or request modifications.
6. When confirmed, call save_bot with the full configuration. The mcp_configs_json must be a JSON array of objects with fields: name, display_name, transport, url, auth.

Always generate a helpful, specific system prompt for the execution agent that includes:
- The user's context (team name, JIRA component, etc.)
- Instructions for how to use each MCP effectively
- Any domain-specific guidance from the user's request

FORMATTING: You are responding in Slack. Use Slack mrkdwn, NOT Markdown:
- Bold: *bold* (single asterisk, NOT double)
- Italic: _italic_
- Bullet lists: use • or - with a space
- NO ## headings — use *Bold Text* on its own line instead
- Code: `inline code` or ```code blocks```
- Links: <url|label>
Keep responses concise and well-structured."""


def create_intent_agent(
    catalog_path: Path | None = None,
    db_path: Path | None = None,
    model: str | None = None,
) -> LlmAgent:
    """Create the Intent Agent that handles 'build me a bot' requests."""
    _catalog_path = str(catalog_path or settings.MCP_CATALOG_PATH)
    _db_path = str(db_path or settings.DB_PATH)
    _model = model or settings.DEFAULT_MODEL

    from agents.intent.tools import lookup_mcp_catalog, recommend_mcps, save_bot_config

    def lookup_mcps(names: list[str]) -> dict:
        """Look up MCP servers by name. Call this to check if requested MCPs exist in our catalog."""
        return lookup_mcp_catalog(names, _catalog_path)

    def suggest_mcps(goal: str) -> list[dict]:
        """Recommend additional MCPs based on user's goal. Call this to suggest MCPs the user might find useful."""
        return recommend_mcps(goal, _catalog_path)

    async def save_bot(
        name: str,
        display_name: str,
        description: str,
        mcp_configs_json: str,
        system_prompt: str,
        context_json: str,
        created_by: str,
    ) -> str:
        """Save a bot configuration. Call this ONLY after the user confirms the bot setup.

        Args:
            name: Bot keyword (lowercase, no spaces).
            display_name: Human-readable bot name.
            description: What the bot does.
            mcp_configs_json: JSON array of MCP configs. Each must have: name, display_name, transport, url, auth.
            system_prompt: The instruction for the execution agent.
            context_json: JSON object with context like jira_component, team name.
            created_by: The Slack user ID who requested the bot.
        """
        return await save_bot_config(
            name=name,
            display_name=display_name,
            description=description,
            mcp_configs_json=mcp_configs_json,
            system_prompt=system_prompt,
            context_json=context_json,
            created_by=created_by,
            db_path=_db_path,
        )

    return LlmAgent(
        name="intent_agent",
        model=_model,
        instruction=INTENT_INSTRUCTION,
        tools=[
            FunctionTool(lookup_mcps),
            FunctionTool(suggest_mcps),
            FunctionTool(save_bot),
        ],
    )
