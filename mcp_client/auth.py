"""OAuth token storage and credential resolution for Runlayer MCP connections.

Ported from runlayer-experiments/test_atlassian_mcp.py.
"""
import json
import os
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse, parse_qs


class FileTokenStorage:
    """Store MCP OAuth tokens in a local JSON file.

    All methods are async to satisfy the MCP SDK's OAuthClientProvider interface.
    """

    def __init__(self, path: Path):
        self.path = path
        self._data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            try:
                return json.loads(self.path.read_text())
            except json.JSONDecodeError:
                return {}
        return {}

    def _save(self):
        self.path.write_text(json.dumps(self._data, indent=2, default=str))

    async def get_tokens(self):
        from mcp.shared.auth import OAuthToken
        tokens_data = self._data.get("tokens")
        if tokens_data:
            return OAuthToken(**tokens_data)
        return None

    async def set_tokens(self, tokens):
        self._data["tokens"] = tokens.model_dump()
        self._save()

    async def get_client_info(self):
        from mcp.shared.auth import OAuthClientInformationFull
        client_data = self._data.get("client_info")
        if client_data:
            return OAuthClientInformationFull(**client_data)
        return None

    async def set_client_info(self, client_info):
        self._data["client_info"] = client_info.model_dump()
        self._save()


def resolve_runlayer_token(
    mcp_url: str | None = None,
    creds_path: Path | None = None,
) -> str | None:
    """Resolve a bearer token from env var or Claude Code credentials.

    Args:
        mcp_url: The specific MCP server URL to find a token for.
                 Used to match against serverUrl in Claude Code credentials.
        creds_path: Path to Claude Code credentials file. Defaults to
                    ~/.claude/.credentials.json.

    Resolution order:
        1. RUNLAYER_TOKEN env var (global override)
        2. Exact serverUrl match in mcpOAuth entries
        3. Any mcp.instacart.tools entry with a valid token (domain fallback)
    """
    token = os.getenv("RUNLAYER_TOKEN")
    if token:
        return token

    if creds_path is None:
        creds_path = Path.home() / ".claude" / ".credentials.json"

    if not creds_path.exists():
        return None

    try:
        creds = json.loads(creds_path.read_text())
        mcp_oauth = creds.get("mcpOAuth", {})

        # Pass 1: exact serverUrl match
        if mcp_url:
            for _key, value in mcp_oauth.items():
                server_url = value.get("serverUrl", "")
                if server_url == mcp_url:
                    access_token = value.get("accessToken", "")
                    if access_token:
                        return access_token

        # Pass 2: domain fallback — any mcp.instacart.tools entry with a token
        for _key, value in mcp_oauth.items():
            server_url = value.get("serverUrl", "")
            if "mcp.instacart.tools" in server_url:
                access_token = value.get("accessToken", "")
                if access_token:
                    return access_token

    except (json.JSONDecodeError, KeyError):
        pass

    return None


class _OAuthCallbackHandler(BaseHTTPRequestHandler):
    """HTTP handler to receive OAuth callback with auth code."""
    auth_code = None
    state = None

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)
        _OAuthCallbackHandler.auth_code = params.get("code", [None])[0]
        _OAuthCallbackHandler.state = params.get("state", [None])[0]
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()
        self.wfile.write(b"<html><body><h2>Authentication successful!</h2>"
                         b"<p>You can close this tab.</p></body></html>")

    def log_message(self, format, *args):
        pass


def create_oauth_provider(server_url: str, token_storage_path: Path, callback_port: int = 8765):
    """Create an MCP OAuthClientProvider for browser-based OAuth flow."""
    from mcp.client.auth import OAuthClientProvider
    from mcp.shared.auth import OAuthClientMetadata

    storage = FileTokenStorage(token_storage_path)

    client_metadata = OAuthClientMetadata(
        redirect_uris=[f"http://localhost:{callback_port}/callback"],
        client_name="Botyard MCP Client",
        grant_types=["authorization_code", "refresh_token"],
        response_types=["code"],
        token_endpoint_auth_method="none",
    )

    async def redirect_handler(authorization_url: str) -> None:
        webbrowser.open(authorization_url)

    async def callback_handler() -> tuple[str, str | None]:
        server = HTTPServer(("localhost", callback_port), _OAuthCallbackHandler)
        thread = Thread(target=server.handle_request, daemon=True)
        thread.start()
        thread.join(timeout=300)
        server.server_close()
        code = _OAuthCallbackHandler.auth_code
        state = _OAuthCallbackHandler.state
        if not code:
            raise RuntimeError("No auth code received from OAuth callback")
        return code, state

    return OAuthClientProvider(
        server_url=server_url,
        client_metadata=client_metadata,
        storage=storage,
        redirect_handler=redirect_handler,
        callback_handler=callback_handler,
    )
