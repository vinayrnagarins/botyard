import { useEffect, useState } from 'react';
import {
  getSchedules,
  createSchedule,
  updateSchedule,
  deleteSchedule,
  getBots,
  type Schedule,
} from '../api/client';
import ScheduleForm from '../components/ScheduleForm';

export default function Schedules() {
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [botNames, setBotNames] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);

  const load = () => {
    Promise.all([getSchedules(), getBots()])
      .then(([s, b]) => {
        setSchedules(s);
        setBotNames(b.map((bot) => bot.name));
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const handleCreate = async (schedule: Partial<Schedule>) => {
    await createSchedule(schedule);
    setCreating(false);
    load();
  };

  const handleUpdate = async (id: string, schedule: Partial<Schedule>) => {
    await updateSchedule(id, schedule);
    setEditing(null);
    load();
  };

  const handleDelete = async (id: string) => {
    if (!confirm('Delete this schedule?')) return;
    await deleteSchedule(id);
    load();
  };

  if (loading) return <p className="text-gray-500">Loading...</p>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Schedules</h1>
        <button
          onClick={() => setCreating(true)}
          disabled={botNames.length === 0}
          className="rounded bg-indigo-600 px-4 py-2 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          Add Schedule
        </button>
      </div>

      {creating && (
        <div className="mb-6 rounded-lg border border-gray-200 bg-white p-6">
          <h2 className="text-lg font-semibold mb-4">New Schedule</h2>
          <ScheduleForm
            botNames={botNames}
            onSubmit={handleCreate}
            onCancel={() => setCreating(false)}
          />
        </div>
      )}

      <div className="space-y-4">
        {schedules.map((schedule) => (
          <div key={schedule.id} className="rounded-lg border border-gray-200 bg-white p-6">
            {editing === schedule.id ? (
              <>
                <h2 className="text-lg font-semibold mb-4">Edit Schedule</h2>
                <ScheduleForm
                  botNames={botNames}
                  initial={schedule}
                  onSubmit={(updated) => handleUpdate(schedule.id, updated)}
                  onCancel={() => setEditing(null)}
                />
              </>
            ) : (
              <div className="flex items-start justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-lg font-semibold text-gray-900">{schedule.bot_name}</h3>
                    <span
                      className={`text-xs rounded px-2 py-0.5 ${
                        schedule.enabled
                          ? 'bg-green-50 text-green-700'
                          : 'bg-gray-100 text-gray-500'
                      }`}
                    >
                      {schedule.enabled ? 'Active' : 'Disabled'}
                    </span>
                  </div>
                  <p className="text-sm text-gray-500 mt-1">{schedule.query}</p>
                  <div className="flex gap-4 text-xs text-gray-400 mt-2">
                    <span className="font-mono">{schedule.cron_expr}</span>
                    <span>{schedule.slack_channel}</span>
                    {schedule.last_run_at && (
                      <span>Last run: {new Date(schedule.last_run_at).toLocaleString()}</span>
                    )}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => setEditing(schedule.id)}
                    className="rounded bg-gray-100 px-3 py-1.5 text-xs text-gray-700 hover:bg-gray-200"
                  >
                    Edit
                  </button>
                  <button
                    onClick={() => handleDelete(schedule.id)}
                    className="rounded bg-red-50 px-3 py-1.5 text-xs text-red-600 hover:bg-red-100"
                  >
                    Delete
                  </button>
                </div>
              </div>
            )}
          </div>
        ))}
        {schedules.length === 0 && !creating && (
          <p className="text-gray-500">
            No schedules configured.{' '}
            {botNames.length === 0 && 'Create a bot first.'}
          </p>
        )}
      </div>
    </div>
  );
}
