"""Keyword-based message router. No LLM — pure Python string matching."""
import re


def route(text: str) -> dict:
    """Route a Slack message to the appropriate handler.

    Returns a dict with:
      {"type": "build", "text": str} — for bot creation requests
      {"type": "query", "keyword": str, "query": str} — for bot queries
      {"type": "help"} — for help or empty messages
    """
    # Strip bot mention (e.g., <@U12345>)
    cleaned = re.sub(r"<@\w+>\s*", "", text).strip()

    if not cleaned:
        return {"type": "help"}

    # Check for build command
    if cleaned.lower().startswith("build"):
        return {"type": "build", "text": cleaned}

    # Check for help
    if cleaned.lower() in ("help", "list", "list bots"):
        return {"type": "help"}

    # Extract keyword (first word) and query (rest)
    parts = cleaned.split(None, 1)
    keyword = parts[0].lower()
    query = parts[1] if len(parts) > 1 else ""

    return {"type": "query", "keyword": keyword, "query": query}
