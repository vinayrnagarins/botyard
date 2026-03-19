from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


# --- Bot schemas ---

class BotCreate(BaseModel):
    name: str
    display_name: str
    description: str
    mcps: list[str] = []  # MCP names to attach
    system_prompt: str = ""
    context: dict[str, str] = {}
    model: str | None = None
    use_tool_filter: bool = False
    created_by: str = "web"


class BotUpdate(BaseModel):
    display_name: str | None = None
    description: str | None = None
    mcps: list[str] | None = None
    system_prompt: str | None = None
    context: dict[str, str] | None = None
    model: str | None = None
    use_tool_filter: bool | None = None


class BotResponse(BaseModel):
    name: str
    display_name: str
    description: str
    mcps: list[str]
    system_prompt: str
    context: dict[str, str]
    model: str | None = None
    use_tool_filter: bool = False
    created_by: str
    created_at: datetime
    updated_at: datetime | None = None


# --- MCP schemas ---

class McpCreate(BaseModel):
    name: str
    display_name: str
    description: str = ""
    transport: Literal["stdio", "http"]
    command: str | None = None
    args: list[str] | None = None
    url: str | None = None
    headers: dict[str, str] | None = None
    auth: str | None = None
    env_vars: list[str] | None = None
    capabilities: list[str] | None = None
    tool_filter: list[str] | None = None


class McpUpdate(BaseModel):
    display_name: str | None = None
    description: str | None = None
    transport: Literal["stdio", "http"] | None = None
    command: str | None = None
    args: list[str] | None = None
    url: str | None = None
    headers: dict[str, str] | None = None
    auth: str | None = None
    env_vars: list[str] | None = None
    capabilities: list[str] | None = None
    tool_filter: list[str] | None = None


class McpResponse(BaseModel):
    name: str
    display_name: str
    description: str
    transport: Literal["stdio", "http"]
    command: str | None = None
    args: list[str] | None = None
    url: str | None = None
    headers: dict[str, str] | None = None
    auth: str | None = None
    env_vars: list[str] | None = None
    capabilities: list[str] | None = None
    tool_filter: list[str] | None = None


class McpTestResponse(BaseModel):
    success: bool
    tools: list[str] = []
    error: str | None = None


# --- Schedule schemas ---

class ScheduleCreate(BaseModel):
    bot_name: str
    cron_expr: str
    query: str
    slack_channel: str
    enabled: bool = True
    created_by: str = "web"


class ScheduleUpdate(BaseModel):
    cron_expr: str | None = None
    query: str | None = None
    slack_channel: str | None = None
    enabled: bool | None = None


class ScheduleResponse(BaseModel):
    id: UUID
    bot_name: str
    cron_expr: str
    query: str
    slack_channel: str
    enabled: bool
    next_run_at: datetime
    last_run_at: datetime | None = None
    created_by: str
    created_at: datetime
