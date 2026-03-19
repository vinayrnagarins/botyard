import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  getBot,
  createBot,
  updateBot,
  updateBotPrompt,
  deleteBot,
  getMcps,
  type BotConfig,
  type McpConfig,
} from '../api/client';

export default function BotDetail() {
  const { name } = useParams<{ name: string }>();
  const navigate = useNavigate();
  const isNew = name === 'new';

  const [form, setForm] = useState<Partial<BotConfig>>({
    name: '',
    display_name: '',
    description: '',
    system_prompt: '',
    mcps: [],
    context: {},
    use_tool_filter: false,
    created_by: 'web',
  });
  const [availableMcps, setAvailableMcps] = useState<McpConfig[]>([]);
  const [selectedMcpNames, setSelectedMcpNames] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    getMcps().then(setAvailableMcps).catch(() => {});
    if (!isNew && name) {
      getBot(name)
        .then((bot) => {
          setForm(bot);
          setSelectedMcpNames(new Set(bot.mcps.map((m) => m.name)));
        })
        .catch((e) => setError(e.message))
        .finally(() => setLoading(false));
    }
  }, [name, isNew]);

  const set = (field: string, value: unknown) =>
    setForm((prev) => ({ ...prev, [field]: value }));

  const handleSave = async () => {
    setSaving(true);
    setError(undefined);
    try {
      const mcps = availableMcps.filter((m) => selectedMcpNames.has(m.name));
      const payload = { ...form, mcps };
      if (isNew) {
        await createBot(payload);
      } else {
        await updateBot(name!, payload);
        if (form.system_prompt) {
          await updateBotPrompt(name!, form.system_prompt);
        }
      }
      navigate('/');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!confirm('Delete this bot?')) return;
    await deleteBot(name!);
    navigate('/');
  };

  const toggleMcp = (mcpName: string) => {
    setSelectedMcpNames((prev) => {
      const next = new Set(prev);
      if (next.has(mcpName)) next.delete(mcpName);
      else next.add(mcpName);
      return next;
    });
  };

  if (loading) return <p className="text-gray-500">Loading...</p>;

  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-bold text-gray-900 mb-6">
        {isNew ? 'Create Bot' : `Edit: ${form.display_name}`}
      </h1>
      {error && <p className="text-red-500 mb-4">{error}</p>}

      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700">Name</label>
            <input
              className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
              value={form.name ?? ''}
              onChange={(e) => set('name', e.target.value)}
              disabled={!isNew}
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Display Name</label>
            <input
              className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
              value={form.display_name ?? ''}
              onChange={(e) => set('display_name', e.target.value)}
              required
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">Description</label>
          <textarea
            className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
            rows={2}
            value={form.description ?? ''}
            onChange={(e) => set('description', e.target.value)}
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">System Prompt</label>
          <textarea
            className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm font-mono"
            rows={8}
            value={form.system_prompt ?? ''}
            onChange={(e) => set('system_prompt', e.target.value)}
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">MCP Integrations</label>
          {availableMcps.length === 0 ? (
            <p className="text-sm text-gray-400">No MCPs configured yet.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {availableMcps.map((mcp) => (
                <button
                  key={mcp.name}
                  type="button"
                  onClick={() => toggleMcp(mcp.name)}
                  className={`text-sm rounded px-3 py-1 border ${
                    selectedMcpNames.has(mcp.name)
                      ? 'bg-indigo-50 border-indigo-300 text-indigo-700'
                      : 'bg-white border-gray-300 text-gray-600 hover:bg-gray-50'
                  }`}
                >
                  {mcp.display_name}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          <input
            type="checkbox"
            id="use_tool_filter"
            checked={form.use_tool_filter ?? false}
            onChange={(e) => set('use_tool_filter', e.target.checked)}
          />
          <label htmlFor="use_tool_filter" className="text-sm text-gray-700">
            Enable intelligent tool filtering (uses Haiku to pre-filter tools)
          </label>
        </div>

        <div className="flex gap-3 pt-4">
          <button
            onClick={handleSave}
            disabled={saving}
            className="rounded bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {saving ? 'Saving...' : 'Save'}
          </button>
          <button
            onClick={() => navigate('/')}
            className="rounded bg-gray-100 px-4 py-2 text-sm text-gray-700 hover:bg-gray-200"
          >
            Cancel
          </button>
          {!isNew && (
            <button
              onClick={handleDelete}
              className="rounded bg-red-50 px-4 py-2 text-sm text-red-600 hover:bg-red-100 ml-auto"
            >
              Delete
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
