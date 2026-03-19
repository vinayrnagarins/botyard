"""MCP connection manager — connects to Runlayer HTTP or stdio MCP servers."""
import hashlib
import logging
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from mcp_client.auth import resolve_runlayer_token, create_oauth_provider
from storage.models import McpConfig

logger = logging.getLogger(__name__)


def _token_path_for_mcp(base_path: Path, mcp_url: str) -> Path:
    """Generate a unique token storage path per MCP URL."""
    url_hash = hashlib.md5(mcp_url.encode()).hexdigest()[:12]
    return base_path.parent / f".mcp_tokens_{url_hash}.json"


@asynccontextmanager
async def connect_mcp(mcp_config: McpConfig, token_storage_path: Path):
    """Open an MCP session for the given config. Yields a ClientSession."""
    if mcp_config.transport == "http":
        async with _connect_http(mcp_config, token_storage_path) as session:
            yield session
    elif mcp_config.transport == "stdio":
        async with _connect_stdio(mcp_config) as session:
            yield session
    else:
        raise ValueError(f"Unknown transport: {mcp_config.transport}")


@asynccontextmanager
async def _connect_http(mcp_config: McpConfig, token_storage_path: Path):
    """Connect to an HTTP MCP server (Runlayer)."""
    url = mcp_config.url
    if not url:
        raise ValueError(f"MCP '{mcp_config.name}' has transport=http but no url")

    connect_kwargs = {
        "url": url,
        "timeout": timedelta(seconds=30),
        "sse_read_timeout": timedelta(seconds=120),
    }

    # Resolve auth — try bearer token first, fall back to OAuth
    token = resolve_runlayer_token(mcp_url=url)

    if token:
        logger.info(f"Using bearer token for {mcp_config.name}")
        connect_kwargs["headers"] = {"Authorization": f"Bearer {token}"}
    else:
        # Use per-MCP token storage to avoid OAuth state conflicts
        per_mcp_path = _token_path_for_mcp(token_storage_path, url)
        logger.warning(
            f"No bearer token found for {mcp_config.name} ({url}). "
            f"Falling back to OAuth flow — a browser window may open."
        )
        connect_kwargs["auth"] = create_oauth_provider(
            server_url=url,
            token_storage_path=per_mcp_path,
        )

    async with streamablehttp_client(**connect_kwargs) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            logger.info(f"Connected to MCP: {mcp_config.name} at {url}")
            yield session


@asynccontextmanager
async def _connect_stdio(mcp_config: McpConfig):
    """Connect to a stdio MCP server (local process)."""
    from mcp.client.stdio import stdio_client, StdioServerParameters

    if not mcp_config.command:
        raise ValueError(f"MCP '{mcp_config.name}' has transport=stdio but no command")

    server_params = StdioServerParameters(
        command=mcp_config.command,
        args=mcp_config.args or [],
    )

    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            logger.info(f"Connected to MCP: {mcp_config.name} via stdio")
            yield session
