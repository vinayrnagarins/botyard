import json
from pathlib import Path
from unittest.mock import patch

import pytest

from mcp_client.auth import FileTokenStorage, resolve_runlayer_token


@pytest.fixture
def token_file(tmp_path):
    return tmp_path / "tokens.json"


@pytest.mark.asyncio
async def test_token_storage_empty(token_file):
    storage = FileTokenStorage(token_file)
    assert await storage.get_tokens() is None
    assert await storage.get_client_info() is None


def test_token_storage_roundtrip(token_file):
    storage = FileTokenStorage(token_file)
    storage._data["tokens"] = {
        "access_token": "test-token",
        "token_type": "bearer",
    }
    storage._save()

    storage2 = FileTokenStorage(token_file)
    assert storage2._data["tokens"]["access_token"] == "test-token"


def test_resolve_runlayer_token_from_env():
    with patch.dict("os.environ", {"RUNLAYER_TOKEN": "env-token"}):
        token = resolve_runlayer_token()
        assert token == "env-token"


def test_resolve_runlayer_token_from_credentials(tmp_path):
    creds = {
        "mcpOAuth": {
            "key1": {
                "serverUrl": "https://mcp.instacart.tools/something",
                "accessToken": "creds-token",
            }
        }
    }
    creds_path = tmp_path / ".credentials.json"
    creds_path.write_text(json.dumps(creds))

    with patch.dict("os.environ", {}, clear=False):
        # Remove RUNLAYER_TOKEN if it exists
        import os
        old = os.environ.pop("RUNLAYER_TOKEN", None)
        try:
            token = resolve_runlayer_token(creds_path=creds_path)
            assert token == "creds-token"
        finally:
            if old is not None:
                os.environ["RUNLAYER_TOKEN"] = old


def test_resolve_runlayer_token_none(tmp_path):
    creds_path = tmp_path / "nonexistent.json"
    import os
    old = os.environ.pop("RUNLAYER_TOKEN", None)
    try:
        token = resolve_runlayer_token(creds_path=creds_path)
        assert token is None
    finally:
        if old is not None:
            os.environ["RUNLAYER_TOKEN"] = old


def test_resolve_runlayer_token_exact_url_match(tmp_path):
    """Exact serverUrl match takes priority."""
    creds = {
        "mcpOAuth": {
            "key1": {
                "serverUrl": "https://mcp.instacart.tools/api/v1/proxy/aaa/mcp",
                "accessToken": "token-aaa",
            },
            "key2": {
                "serverUrl": "https://mcp.instacart.tools/api/v1/proxy/bbb/mcp",
                "accessToken": "token-bbb",
            },
        }
    }
    creds_path = tmp_path / ".credentials.json"
    creds_path.write_text(json.dumps(creds))

    import os
    old = os.environ.pop("RUNLAYER_TOKEN", None)
    try:
        # Exact match for bbb
        token = resolve_runlayer_token(
            mcp_url="https://mcp.instacart.tools/api/v1/proxy/bbb/mcp",
            creds_path=creds_path,
        )
        assert token == "token-bbb"
    finally:
        if old is not None:
            os.environ["RUNLAYER_TOKEN"] = old


def test_resolve_runlayer_token_domain_fallback(tmp_path):
    """When no exact match, falls back to any mcp.instacart.tools entry with a token."""
    creds = {
        "mcpOAuth": {
            "key1": {
                "serverUrl": "https://mcp.instacart.tools/api/v1/proxy/aaa/mcp",
                "accessToken": "fallback-token",
            },
        }
    }
    creds_path = tmp_path / ".credentials.json"
    creds_path.write_text(json.dumps(creds))

    import os
    old = os.environ.pop("RUNLAYER_TOKEN", None)
    try:
        # No exact match for ccc, but aaa has a token on the same domain
        token = resolve_runlayer_token(
            mcp_url="https://mcp.instacart.tools/api/v1/proxy/ccc/mcp",
            creds_path=creds_path,
        )
        assert token == "fallback-token"
    finally:
        if old is not None:
            os.environ["RUNLAYER_TOKEN"] = old


def test_resolve_runlayer_token_skips_empty_tokens(tmp_path):
    """Entries with empty accessToken are skipped."""
    creds = {
        "mcpOAuth": {
            "key1": {
                "serverUrl": "https://mcp.instacart.tools/api/v1/proxy/aaa/mcp",
                "accessToken": "",
            },
        }
    }
    creds_path = tmp_path / ".credentials.json"
    creds_path.write_text(json.dumps(creds))

    import os
    old = os.environ.pop("RUNLAYER_TOKEN", None)
    try:
        token = resolve_runlayer_token(
            mcp_url="https://mcp.instacart.tools/api/v1/proxy/aaa/mcp",
            creds_path=creds_path,
        )
        assert token is None
    finally:
        if old is not None:
            os.environ["RUNLAYER_TOKEN"] = old
