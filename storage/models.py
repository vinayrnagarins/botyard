from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class McpConfig(BaseModel):
    name: str
    display_name: str
    description: str = ""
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
    tool_filter: list[str] | None = None  # if set, only include tools matching these names


class BotConfig(BaseModel):
    name: str
    display_name: str
    description: str
    mcps: list[McpConfig]
    system_prompt: str
    context: dict[str, str]
    model: str | None = None
    use_tool_filter: bool = False
    created_by: str
    created_at: datetime
    updated_at: datetime | None = None


class Schedule(BaseModel):
    id: UUID
    bot_name: str
    cron_expr: str
    query: str
    slack_channel: str
    enabled: bool = True
    next_run_at: datetime
    last_run_at: datetime | None = None
    locked_by: str | None = None
    locked_at: datetime | None = None
    created_by: str
    created_at: datetime
