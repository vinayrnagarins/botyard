import { useState } from 'react';
import type { McpConfig } from '../api/client';

interface Props {
  initial?: Partial<McpConfig>;
  onSubmit: (mcp: Partial<McpConfig>) => void;
  onCancel: () => void;
}

export default function McpForm({ initial, onSubmit, onCancel }: Props) {
  const [form, setForm] = useState<Partial<McpConfig>>({
    name: '',
    display_name: '',
    description: '',
    transport: 'http',
    url: '',
    command: '',
    args: [],
    ...initial,
  });

  const set = (field: string, value: unknown) =>
    setForm((prev) => ({ ...prev, [field]: value }));

  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(form);
      }}
    >
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">Name</label>
          <input
            className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
            value={form.name ?? ''}
            onChange={(e) => set('name', e.target.value)}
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
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700">Transport</label>
          <select
            className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
            value={form.transport ?? 'http'}
            onChange={(e) => set('transport', e.target.value)}
          >
            <option value="http">HTTP</option>
            <option value="stdio">Stdio</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">
            {form.transport === 'http' ? 'URL' : 'Command'}
          </label>
          <input
            className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
            value={form.transport === 'http' ? (form.url ?? '') : (form.command ?? '')}
            onChange={(e) =>
              set(form.transport === 'http' ? 'url' : 'command', e.target.value)
            }
          />
        </div>
      </div>
      <div className="flex gap-3 justify-end">
        <button
          type="button"
          onClick={onCancel}
          className="rounded bg-gray-100 px-4 py-2 text-sm text-gray-700 hover:bg-gray-200"
        >
          Cancel
        </button>
        <button
          type="submit"
          className="rounded bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-700"
        >
          Save
        </button>
      </div>
    </form>
  );
}
