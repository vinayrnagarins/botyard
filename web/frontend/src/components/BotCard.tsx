import { Link } from 'react-router-dom';
import type { BotConfig } from '../api/client';

export default function BotCard({ bot }: { bot: BotConfig }) {
  return (
    <Link
      to={`/bots/${bot.name}`}
      className="block rounded-lg border border-gray-200 bg-white p-6 shadow-sm hover:shadow-md transition-shadow"
    >
      <h3 className="text-lg font-semibold text-gray-900">{bot.display_name}</h3>
      <p className="mt-1 text-sm text-gray-500 line-clamp-2">{bot.description}</p>
      <div className="mt-4 flex items-center gap-2 text-xs text-gray-400">
        <span>{bot.mcps.length} MCP{bot.mcps.length !== 1 ? 's' : ''}</span>
        {bot.use_tool_filter && (
          <span className="rounded bg-indigo-50 px-2 py-0.5 text-indigo-600">Tool Filter</span>
        )}
      </div>
    </Link>
  );
}
