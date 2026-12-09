import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { History, Trash2, ArrowUpRight, Filter, Loader2, AlertCircle } from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import EmptyState from '../components/common/EmptyState';
import StatusBadge from '../components/common/StatusBadge';
import { useResearch } from '../context/ResearchContext';

const TYPE_TONES = {
  upload: 'emerald',
  paper_create: 'emerald',
  paper_delete: 'neutral',
  search: 'violet',
  citation: 'navy',
  assistant: 'violet',
  summary: 'amber',
  topic: 'violet',
  library: 'neutral',
};

export default function HistoryPage() {
  const navigate = useNavigate();
  const { history, dataLoading, apiError, clearHistory } = useResearch();
  const [typeFilter, setTypeFilter] = useState('all');
  const [clearing, setClearing] = useState(false);

  const filtered = useMemo(() => {
    if (typeFilter === 'all') return history;
    return history.filter((item) => item.type === typeFilter);
  }, [history, typeFilter]);

  const handleClear = async () => {
    setClearing(true);
    await clearHistory();
    setClearing(false);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Research History"
        description="Chronological log of your research activities in this workspace."
        badge={`${history.length} Events`}
        actions={
          history.length > 0 ? (
            <button
              type="button"
              onClick={handleClear}
              disabled={clearing}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100 disabled:opacity-60"
            >
              <Trash2 className="h-3.5 w-3.5" />
              {clearing ? 'Clearing...' : 'Clear History'}
            </button>
          ) : null
        }
      />

      {apiError ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          <AlertCircle className="h-4 w-4 shrink-0 text-amber-700" />
          <span>{apiError}</span>
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <Filter className="mr-1 h-4 w-4 text-slate-400" />
        {['all', 'upload', 'search', 'citation', 'assistant', 'summary', 'topic', 'library'].map(
          (type) => (
            <button
              key={type}
              type="button"
              onClick={() => setTypeFilter(type)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold capitalize transition ${
                typeFilter === type
                  ? 'bg-[#0B1528] text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {type}
            </button>
          )
        )}
      </div>

      {dataLoading ? (
        <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white py-16 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-violet-600" />
          Loading research history...
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={History}
          title="No activity recorded yet"
          description="Actions such as uploading papers, exploring topics, and saving citations will appear here."
        />
      ) : (
        <ul className="space-y-3">
          {filtered.map((item) => (
            <li
              key={item.id}
              className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge tone={TYPE_TONES[item.type] || 'neutral'}>
                    {item.type}
                  </StatusBadge>
                  <p className="text-sm font-semibold text-[#0B1528]">{item.title}</p>
                </div>
                {item.detail ? <p className="text-xs text-slate-500">{item.detail}</p> : null}
              </div>

              <div className="flex shrink-0 items-center gap-3">
                <span className="text-xs text-slate-400">
                  {new Date(item.timestamp).toLocaleString()}
                </span>
                {item.route ? (
                  <button
                    type="button"
                    onClick={() => navigate(item.route)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Open
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
