import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).parent.parent
DB_PATH = PROJECT_ROOT / "botyard.db"
MCP_CATALOG_PATH = PROJECT_ROOT / "config" / "mcp_catalog.json"
TOKEN_STORAGE_PATH = PROJECT_ROOT / ".mcp_tokens.json"

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://botyard:botyard@localhost:5433/botyard",
)

DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "anthropic/claude-sonnet-4-20250514")
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN", "")

OAUTH_CALLBACK_PORT = int(os.getenv("OAUTH_CALLBACK_PORT", "8765"))


def get_anthropic_api_key() -> str:
    """Get Anthropic API key from env var or Claude Code's stored credentials."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        return key

    creds_path = Path.home() / ".claude" / ".credentials.json"
    if creds_path.exists():
        try:
            creds = json.loads(creds_path.read_text())
            oauth = creds.get("claudeAiOauth", {})
            token = oauth.get("accessToken", "")
            if token:
                return token
        except (json.JSONDecodeError, KeyError):
            pass

    print("[settings] ERROR: No Anthropic API key found.", file=sys.stderr)
    print("  Option 1: Set ANTHROPIC_API_KEY in .env", file=sys.stderr)
    print("  Option 2: Ensure Claude Code is authenticated", file=sys.stderr)
    sys.exit(1)
