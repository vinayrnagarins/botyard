import { useEffect, useState } from 'react';
import {
  getMcps,
  createMcp,
  updateMcp,
  deleteMcp,
  testMcpConnection,
  type McpConfig,
} from '../api/client';
import McpForm from '../components/McpForm';

export default function McpIntegrations() {
  const [mcps, setMcps] = useState<McpConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [testResults, setTestResults] = useState<Record<string, { success: boolean; message: string }>>({});

  const load = () => {
    getMcps()
      .then(setMcps)
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleCreate = async (mcp: Partial<McpConfig>) => {
    await createMcp(mcp);
    setCreating(false);
    load();
  };

  const handleUpdate = async (name: string, mcp: Partial<McpConfig>) => {
    await updateMcp(name, mcp);
    setEditing(null);
    load();
  };

  const handleDelete = async (name: string) => {
    if (!confirm(`Delete MCP "${name}"?`)) return;
    await deleteMcp(name);
    load();
  };

  const handleTest = async (name: string) => {
    setTestResults((prev) => ({ ...prev, [name]: { success: false, message: 'Testing...' } }));
    try {
      const result = await testMcpConnection(name);
      setTestResults((prev) => ({
        ...prev,
        [name]: {
          success: result.success,
          message: result.success
            ? `Connected! ${result.tools?.length ?? 0} tools found.`
            : result.error ?? 'Connection failed',
        },
      }));
    } catch (e: unknown) {
      setTestResults((prev) => ({
        ...prev,
        [name]: { success: false, message: e instanceof Error ? e.message : String(e) },
      }));
    }
  };

  if (loading) return <p className="text-gray-500">Loading...</p>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">MCP Integrations</h1>
        <button
          onClick={() => setCreating(true)}
          className="rounded bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-700"
        >
          Add MCP
        </button>
      </div>

      {creating && (
        <div className="mb-6 rounded-lg border border-gray-200 bg-white p-6">
          <h2 className="text-lg font-semibold mb-4">New MCP Integration</h2>
          <McpForm onSubmit={handleCreate} onCancel={() => setCreating(false)} />
        </div>
      )}

      <div className="space-y-4">
        {mcps.map((mcp) => (
          <div key={mcp.name} className="rounded-lg border border-gray-200 bg-white p-6">
            {editing === mcp.name ? (
              <>
                <h2 className="text-lg font-semibold mb-4">Edit: {mcp.display_name}</h2>
                <McpForm
                  initial={mcp}
                  onSubmit={(updated) => handleUpdate(mcp.name, updated)}
                  onCancel={() => setEditing(null)}
                />
              </>
            ) : (
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-lg font-semibold text-gray-900">{mcp.display_name}</h3>
                  <p className="text-sm text-gray-500">{mcp.description}</p>
                  <p className="text-xs text-gray-400 mt-1">
                    {mcp.transport} &mdash; {mcp.transport === 'http' ? mcp.url : mcp.command}
                  </p>
                  {testResults[mcp.name] && (
                    <p
                      className={`text-xs mt-2 ${
                        testResults[mcp.name].success ? 'text-green-600' : 'text-red-500'
                      }`}
                    >
                      {testResults[mcp.name].message}
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleTest(mcp.name)}
                    className="rounded bg-green-50 px-3 py-1.5 text-xs text-green-700 hover:bg-green-100"
                  >
                    Test
                  </button>
                  <button
                    onClick={() => setEditing(mcp.name)}
                    className="rounded bg-gray-100 px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-200"
                  >
                    Edit
                  </button>
                  <button
                    onClick={() => handleDelete(mcp.name)}
                    className="rounded bg-red-50 px-3 py-1.5 text-xs text-red-600 hover:bg-red-100"
                  >
                    Delete
                  </button>
                </div>
              </div>
            )}
          </div>
        ))}
        {mcps.length === 0 && !creating && (
          <p className="text-gray-500">No MCP integrations configured.</p>
        )}
      </div>
    </div>
  );
}
