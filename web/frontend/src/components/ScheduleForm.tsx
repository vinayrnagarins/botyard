import { useState } from 'react';
import type { Schedule } from '../api/client';
import CronInput from './CronInput';

interface Props {
  botNames: string[];
  initial?: Partial<Schedule>;
  onSubmit: (schedule: Partial<Schedule>) => void;
  onCancel: () => void;
}

export default function ScheduleForm({ botNames, initial, onSubmit, onCancel }: Props) {
  const [form, setForm] = useState<Partial<Schedule>>({
    bot_name: botNames[0] ?? '',
    cron_expr: '0 9 * * 1-5',
    query: '',
    slack_channel: '',
    enabled: true,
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
          <label className="block text-sm font-medium text-gray-700">Bot</label>
          <select
            className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
            value={form.bot_name ?? ''}
            onChange={(e) => set('bot_name', e.target.value)}
            required
          >
            {botNames.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700">Slack Channel</label>
          <input
            className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
            value={form.slack_channel ?? ''}
            onChange={(e) => set('slack_channel', e.target.value)}
            placeholder="#channel"
            required
          />
        </div>
      </div>
      <CronInput
        value={form.cron_expr ?? ''}
        onChange={(v) => set('cron_expr', v)}
      />
      <div>
        <label className="block text-sm font-medium text-gray-700">Query</label>
        <textarea
          className="mt-1 block w-full rounded border-gray-300 border px-3 py-2 text-sm"
          rows={3}
          value={form.query ?? ''}
          onChange={(e) => set('query', e.target.value)}
          placeholder="What should this bot do on schedule?"
          required
        />
      </div>
      <div className="flex items-center gap-2">
        <input
          type="checkbox"
          id="enabled"
          checked={form.enabled ?? true}
          onChange={(e) => set('enabled', e.target.checked)}
        />
        <label htmlFor="enabled" className="text-sm text-gray-700">Enabled</label>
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
