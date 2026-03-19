"""Tool Selector Agent — uses Haiku to pre-filter tools relevant to a query."""
import json
import logging

import anthropic

logger = logging.getLogger(__name__)


async def select_tools(
    query: str,
    available_tools: list[dict[str, str]],
    model: str = "claude-haiku-4-5-20251001",
) -> list[str]:
    """Use a cheap model to select relevant tools for a query.

    Args:
        query: The user's query.
        available_tools: List of dicts with "name" and "description" keys.
        model: Model to use for selection.

    Returns:
        List of tool names deemed relevant. On failure, returns ALL tool names.
    """
    all_names = [t["name"] for t in available_tools]

    if not available_tools:
        return []

    tool_list = "\n".join(
        f"- {t['name']}: {t['description']}" for t in available_tools
    )

    prompt = (
        f"Given this user query:\n\n\"{query}\"\n\n"
        f"And these available tools:\n{tool_list}\n\n"
        "Return a JSON array of tool names that are relevant to answering "
        "the query. Only include tools that would actually be useful. "
        "Respond with ONLY a JSON array, no other text."
    )

    try:
        client = anthropic.AsyncAnthropic()
        response = await client.messages.create(
            model=model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text.strip()
        selected = json.loads(text)

        if not isinstance(selected, list):
            logger.warning("Tool selector returned non-list: %s", type(selected))
            return all_names

        # Filter to only valid tool names
        valid = [name for name in selected if name in set(all_names)]
        if not valid:
            logger.warning("Tool selector returned no valid tools, using all")
            return all_names

        logger.info("Tool selector: %d/%d tools selected", len(valid), len(all_names))
        return valid

    except json.JSONDecodeError as e:
        logger.warning("Tool selector returned invalid JSON: %s", e)
        return all_names
    except Exception as e:
        logger.warning("Tool selector failed: %s", e)
        return all_names
