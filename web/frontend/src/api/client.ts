export interface McpConfig {
  name: string;
  display_name: string;
  description: string;
  transport: 'stdio' | 'http';
  command?: string;
  args?: string[];
  url?: string;
  headers?: Record<string, string>;
  auth?: string;
  env_vars?: string[];
  capabilities?: string[];
  tool_filter?: string[];
}

export interface BotConfig {
  name: string;
  display_name: string;
  description: string;
  mcps: McpConfig[];
  system_prompt: string;
  context: Record<string, string>;
  model?: string;
  use_tool_filter: boolean;
  created_by: string;
  created_at: string;
  updated_at?: string;
}

export interface Schedule {
  id: string;
  bot_name: string;
  cron_expr: string;
  query: string;
  slack_channel: string;
  enabled: boolean;
  next_run_at: string;
  last_run_at?: string;
  created_by: string;
  created_at: string;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json();
}

// Bots
export const getBots = () => request<BotConfig[]>('/bots');
export const getBot = (name: string) => request<BotConfig>(`/bots/${name}`);
export const createBot = (bot: Partial<BotConfig>) =>
  request<BotConfig>('/bots', { method: 'POST', body: JSON.stringify(bot) });
export const updateBot = (name: string, bot: Partial<BotConfig>) =>
  request<BotConfig>(`/bots/${name}`, { method: 'PUT', body: JSON.stringify(bot) });
export const deleteBot = (name: string) =>
  request<void>(`/bots/${name}`, { method: 'DELETE' });
export const updateBotPrompt = (name: string, prompt: string) =>
  request<BotConfig>(`/bots/${name}/prompt`, { method: 'PUT', body: JSON.stringify({ system_prompt: prompt }) });

// MCPs
export const getMcps = () => request<McpConfig[]>('/mcps');
export const getMcp = (name: string) => request<McpConfig>(`/mcps/${name}`);
export const createMcp = (mcp: Partial<McpConfig>) =>
  request<McpConfig>('/mcps', { method: 'POST', body: JSON.stringify(mcp) });
export const updateMcp = (name: string, mcp: Partial<McpConfig>) =>
  request<McpConfig>(`/mcps/${name}`, { method: 'PUT', body: JSON.stringify(mcp) });
export const deleteMcp = (name: string) =>
  request<void>(`/mcps/${name}`, { method: 'DELETE' });
export const testMcpConnection = (name: string) =>
  request<{ success: boolean; tools?: string[]; error?: string }>(`/mcps/${name}/test`, { method: 'POST' });

// Schedules
export const getSchedules = () => request<Schedule[]>('/schedules');
export const getSchedule = (id: string) => request<Schedule>(`/schedules/${id}`);
export const createSchedule = (schedule: Partial<Schedule>) =>
  request<Schedule>('/schedules', { method: 'POST', body: JSON.stringify(schedule) });
export const updateSchedule = (id: string, schedule: Partial<Schedule>) =>
  request<Schedule>(`/schedules/${id}`, { method: 'PUT', body: JSON.stringify(schedule) });
export const deleteSchedule = (id: string) =>
  request<void>(`/schedules/${id}`, { method: 'DELETE' });
