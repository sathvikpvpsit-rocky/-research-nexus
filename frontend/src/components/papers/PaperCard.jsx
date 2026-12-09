import { FileText, Star, Trash2, Quote, Sparkles, Calendar } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import StatusBadge from '../common/StatusBadge';

const STATUS_BADGE = {
  indexed: { tone: 'emerald', label: 'Search Ready' },
  scanned_no_text: { tone: 'amber', label: 'Scanned PDF' },
  failed: { tone: 'rose', label: 'Indexing Issue' },
  pending: { tone: 'neutral', label: 'Pending' },
};

export default function PaperCard({ paper, onToggleStar, onDelete, onSelect }) {
  const navigate = useNavigate();
  const sizeKb = Math.max(1, Math.round((paper.fileSize || 0) / 1024));
  const statusMeta = STATUS_BADGE[paper.processingStatus];

  return (
    <div className="group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition duration-200 hover:border-violet-300 hover:shadow-md">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#0B1528] text-violet-300">
              <FileText className="h-5 w-5" />
            </div>
            <div>
              <button
                type="button"
                onClick={() => onSelect?.(paper)}
                className="text-left text-base font-semibold text-[#0B1528] transition group-hover:text-violet-700"
              >
                {paper.title}
              </button>
              <p className="mt-0.5 text-xs text-slate-600">{paper.authors}</p>
            </div>
          </div>

          {onToggleStar ? (
            <button
              type="button"
              onClick={() => onToggleStar(paper.id)}
              title={paper.starred ? 'Remove from favorites' : 'Star paper'}
              className={`rounded-lg p-1.5 transition ${
                paper.starred
                  ? 'bg-amber-50 text-amber-500'
                  : 'text-slate-400 hover:bg-slate-100 hover:text-slate-600'
              }`}
            >
              <Star className={`h-4 w-4 ${paper.starred ? 'fill-amber-400' : ''}`} />
            </button>
          ) : null}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          {paper.year ? (
            <StatusBadge tone="violet">
              <Calendar className="h-3 w-3" />
              {paper.year}
            </StatusBadge>
          ) : null}
          <StatusBadge tone="neutral">{paper.fileType || 'Document'}</StatusBadge>
          <StatusBadge tone="neutral">{sizeKb} KB</StatusBadge>
          {paper.pageCount > 0 ? (
            <StatusBadge tone="neutral">
              {paper.pageCount} {paper.pageCount === 1 ? 'page' : 'pages'}
            </StatusBadge>
          ) : null}
          {statusMeta ? <StatusBadge tone={statusMeta.tone}>{statusMeta.label}</StatusBadge> : null}
          {paper.tags?.map((tag) => (
            <StatusBadge key={tag} tone="neutral">
              #{tag}
            </StatusBadge>
          ))}
        </div>

        {paper.notes ? (
          <p className="mt-3 line-clamp-2 text-xs leading-relaxed text-slate-600">{paper.notes}</p>
        ) : null}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => navigate(`/summarizer?paperId=${paper.id}`)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-violet-50 px-2.5 py-1.5 text-xs font-semibold text-violet-700 transition hover:bg-violet-100"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Summarize
          </button>
          <button
            type="button"
            onClick={() => navigate(`/citations?paperId=${paper.id}`)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-100 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-200"
          >
            <Quote className="h-3.5 w-3.5" />
            Cite
          </button>
        </div>

        {onDelete ? (
          <button
            type="button"
            onClick={() => onDelete(paper.id)}
            title="Remove paper from library"
            className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-medium text-slate-500 transition hover:bg-rose-50 hover:text-rose-600"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Remove
          </button>
        ) : null}
      </div>
    </div>
  );
}
