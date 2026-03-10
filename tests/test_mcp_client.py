import json
from pathlib import Path
from unittest.mock import patch

import pytest

from mcp_client.auth import FileTokenStorage, resolve_runlayer_token


@pytest.fixture
def token_file(tmp_path):
    return tmp_path / "tokens.json"


def test_token_storage_empty(token_file):
    storage = FileTokenStorage(token_file)
    assert storage.get_tokens() is None
    assert storage.get_client_info() is None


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
