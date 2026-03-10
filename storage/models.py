from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class McpConfig(BaseModel):
    name: str
    display_name: str
    transport: Literal["stdio", "http"]
    # stdio fields
    command: str | None = None
    args: list[str] | None = None
    # http fields
    url: str | None = None
    headers: dict[str, str] | None = None
    auth: str | None = None  # e.g., "runlayer_oauth", "bearer"
    # common
    env_vars: list[str] | None = None
    capabilities: list[str] | None = None


class BotConfig(BaseModel):
    name: str
    display_name: str
    description: str
    mcps: list[McpConfig]
    system_prompt: str
    context: dict[str, str]
    model: str | None = None
    created_by: str
    created_at: datetime
