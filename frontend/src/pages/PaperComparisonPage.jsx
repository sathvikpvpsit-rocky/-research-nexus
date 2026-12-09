import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  GitCompare,
  CheckSquare,
  Square,
  Loader2,
  AlertCircle,
  FileText,
  Layers,
  Trash2,
  Sparkles,
  Download,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import EmptyState from '../components/common/EmptyState';
import StatusBadge from '../components/common/StatusBadge';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import { useResearch } from '../context/ResearchContext';
import {
  comparePaperMethodologiesRequest,
  deleteSavedComparisonRequest,
  downloadExportFile,
  fetchSavedComparisons,
} from '../services/apiClient';

export default function PaperComparisonPage() {
  const navigate = useNavigate();
  const { papers, settings, syncWorkspaceFromBackend } = useResearch();

  const [selectedIds, setSelectedIds] = useState([]);
  const [focus, setFocus] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [activeResult, setActiveResult] = useState(null);
  const [savedList, setSavedList] = useState([]);
  const [loadingSaved, setLoadingSaved] = useState(true);

  const loadSaved = useCallback(async () => {
    setLoadingSaved(true);
    const res = await fetchSavedComparisons(settings.apiBaseUrl, 30);
    setLoadingSaved(false);
    if (res.ok && res.data) {
      setSavedList(Array.isArray(res.data.comparisons) ? res.data.comparisons : []);
    }
  }, [settings.apiBaseUrl]);

  useEffect(() => {
    loadSaved();
  }, [loadSaved]);

  const togglePaper = (id) => {
    const numId = Number(id);
    if (selectedIds.includes(numId)) {
      setSelectedIds(selectedIds.filter((item) => item !== numId));
      return;
    }
    if (selectedIds.length >= 4) return;
    setSelectedIds([...selectedIds, numId]);
  };

  const handleCompare = async (e) => {
    e.preventDefault();
    setError('');
    if (selectedIds.length < 2) {
      setError('Select between 2 and 4 papers from your library to compare.');
      return;
    }

    setLoading(true);
    const res = await comparePaperMethodologiesRequest(settings.apiBaseUrl, {
      paper_ids: selectedIds,
      focus: focus.trim(),
    });
    setLoading(false);

    if (!res.ok) {
      setError(res.error || 'Unable to generate paper comparison right now.');
      return;
    }

    setActiveResult(res.data);
    await loadSaved();
    syncWorkspaceFromBackend();
  };

  const handleDeleteSaved = async (comparisonId) => {
    const res = await deleteSavedComparisonRequest(settings.apiBaseUrl, comparisonId);
    if (res.ok) {
      setSavedList((prev) => prev.filter((item) => item.id !== comparisonId));
      if (activeResult?.id === comparisonId) {
        setActiveResult(null);
      }
    }
  };

  const handleExportComparison = async (format) => {
    if (!activeResult) return;
    await downloadExportFile(settings.apiBaseUrl, {
      item_type: 'comparison',
      format,
      item_id: activeResult.id || null,
      title: (activeResult.papers || []).map((p) => p.title).join(' vs. ') || 'Paper Comparison',
      paper_title: (activeResult.papers || []).map((p) => p.title).join(', '),
      content: activeResult.comparison || activeResult.overall_summary || '',
      source_info: `Focus: ${activeResult.focus || ''}`,
    });
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Research Paper Comparison"
        description="Compare 2 to 4 uploaded papers across 10 scholarly dimensions: objectives, problem statements, methodologies, datasets, models, results, strengths, limitations, contributions, and future work."
        badge="10-Dimension Matrix"
      />

      <form
        onSubmit={handleCompare}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-[#0B1528]">Select Papers to Compare</h2>
            <p className="text-xs text-slate-500">
              Choose 2 to 4 papers from your research library. Full extracted text and semantic passages are used automatically when indexed.
            </p>
          </div>
          <StatusBadge tone="violet">{selectedIds.length} / 4 Selected</StatusBadge>
        </div>

        {papers.length < 2 ? (
          <EmptyState
            icon={GitCompare}
            title="At least two library papers are required"
            description="Upload two or more PDF research papers or metadata records to unlock side-by-side comparison."
            action={
              <button
                type="button"
                onClick={() => navigate('/upload')}
                className="rounded-xl bg-[#0B1528] px-4 py-2 text-xs font-semibold text-white hover:bg-[#13213c]"
              >
                Upload Research Papers
              </button>
            }
          />
        ) : (
          <>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {papers.map((paper) => {
                const checked = selectedIds.includes(Number(paper.id));
                return (
                  <button
                    key={paper.id}
                    type="button"
                    onClick={() => togglePaper(paper.id)}
                    className={`flex items-start gap-3 rounded-xl border p-3.5 text-left transition ${
                      checked
                        ? 'border-violet-500 bg-violet-50/70 shadow-xs'
                        : 'border-slate-200 bg-slate-50/50 hover:border-slate-300'
                    }`}
                  >
                    {checked ? (
                      <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-violet-600" />
                    ) : (
                      <Square className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                    )}
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-bold text-[#0B1528]">{paper.title}</p>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        {paper.authors}
                        {paper.year ? ` · ${paper.year}` : ''}
                      </p>
                      <div className="mt-1.5">
                        <StatusBadge
                          tone={paper.processingStatus === 'indexed' ? 'emerald' : 'slate'}
                        >
                          {paper.processingStatus === 'indexed'
                            ? `Full Text (${paper.pageCount || 1} pages)`
                            : 'Abstract Only'}
                        </StatusBadge>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="flex flex-col gap-3 md:flex-row">
              <input
                type="text"
                value={focus}
                onChange={(e) => setFocus(e.target.value)}
                placeholder="Optional comparison emphasis (e.g., latency vs recall, datasets, fairness limitations)..."
                className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 focus:border-violet-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={loading || selectedIds.length < 2}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-50"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Comparing Papers...
                  </>
                ) : (
                  <>
                    <GitCompare className="h-4 w-4" />
                    Compare Selected Papers
                  </>
                )}
              </button>
            </div>
          </>
        )}
      </form>

      {error ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>{error}</span>
        </div>
      ) : null}

      {activeResult ? (
        <div className="space-y-5">
          {/* Structured 10-Dimension Table */}
          {Array.isArray(activeResult.dimensions) && activeResult.dimensions.length > 0 ? (
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-[#0B1528]">
                    Structured 10-Dimension Comparison Matrix
                  </h2>
                  <p className="text-xs text-slate-500">Focus: {activeResult.focus}</p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleExportComparison('pdf')}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => handleExportComparison('txt')}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export TXT
                  </button>
                  {(activeResult.papers || []).map((p) => (
                    <StatusBadge
                      key={p.id}
                      tone={p.evidence_basis === 'full_text' ? 'emerald' : 'amber'}
                    >
                      {p.title.slice(0, 26)}
                      {p.title.length > 26 ? '…' : ''}:{' '}
                      {p.evidence_basis === 'full_text' ? 'Full Text' : 'Abstract'}
                    </StatusBadge>
                  ))}
                </div>
              </div>

              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                  <thead className="bg-[#0B1528] text-white">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Comparison Dimension</th>
                      {(activeResult.papers || []).map((p) => (
                        <th key={p.id} className="min-w-[200px] px-4 py-3 font-semibold">
                          {p.title}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 bg-white">
                    {activeResult.dimensions.map((dim) => (
                      <tr key={dim.key} className="align-top hover:bg-slate-50/70">
                        <td className="bg-slate-50/80 px-4 py-3 font-bold text-[#0B1528]">
                          {dim.label}
                        </td>
                        {(activeResult.papers || []).map((p) => (
                          <td key={`${dim.key}-${p.id}`} className="px-4 py-3 leading-relaxed text-slate-700">
                            {dim.values?.[String(p.id)] || 'Not reported in available text'}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {activeResult.overall_summary ? (
                <div className="mt-5 rounded-xl border border-violet-200 bg-violet-50/40 p-4">
                  <div className="mb-1.5 flex items-center gap-2">
                    <Sparkles className="h-4 w-4 text-violet-600" />
                    <h3 className="text-sm font-bold text-[#0B1528]">
                      Overall Comparison Summary
                    </h3>
                  </div>
                  <MarkdownRenderer content={activeResult.overall_summary} compact />
                </div>
              ) : null}
            </section>
          ) : (
            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <MarkdownRenderer content={activeResult.comparison} />
            </section>
          )}

          {/* Grounded Source References */}
          {Array.isArray(activeResult.sources) && activeResult.sources.length > 0 ? (
            <section className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5">
              <div className="mb-3 flex items-center gap-2">
                <FileText className="h-4 w-4 text-emerald-700" />
                <h3 className="text-sm font-bold text-[#0B1528]">
                  Grounded Source Passages Used ({activeResult.sources.length})
                </h3>
              </div>
              <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
                {activeResult.sources.map((src, idx) => (
                  <div
                    key={src.chunk_id || idx}
                    className="rounded-xl border border-emerald-200/80 bg-white p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[#0B1528]">{src.title}</span>
                      {src.page_number ? (
                        <StatusBadge tone="violet">Page {src.page_number}</StatusBadge>
                      ) : null}
                    </div>
                    <p className="mt-1.5 line-clamp-3 leading-relaxed text-slate-600">
                      “{src.snippet}”
                    </p>
                  </div>
                ))}
              </div>
            </section>
          ) : null}
        </div>
      ) : null}

      {/* Saved Comparisons */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-3 flex items-center gap-2">
          <Layers className="h-4 w-4 text-violet-600" />
          <h2 className="text-base font-bold text-[#0B1528]">
            Saved Paper Comparisons ({savedList.length})
          </h2>
        </div>

        {loadingSaved ? (
          <div className="flex items-center justify-center py-6 text-sm text-slate-500">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
            Loading saved comparisons...
          </div>
        ) : savedList.length === 0 ? (
          <p className="text-xs text-slate-500">
            Completed comparisons are saved automatically so you can revisit them anytime.
          </p>
        ) : (
          <div className="space-y-2.5">
            {savedList.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/60 p-3.5"
              >
                <button
                  type="button"
                  onClick={() =>
                    setActiveResult({
                      id: item.id,
                      papers: (item.paper_ids || []).map((pid, idx) => ({
                        id: pid,
                        title: item.paper_titles?.[idx] || `Paper ${pid}`,
                        evidence_basis: 'saved',
                      })),
                      focus: item.focus,
                      dimensions: item.dimensions,
                      overall_summary: item.overall_summary,
                      sources: item.sources,
                      comparison: item.comparison,
                    })
                  }
                  className="min-w-0 flex-1 text-left"
                >
                  <p className="truncate text-xs font-bold text-[#0B1528]">
                    {(item.paper_titles || []).join(' vs. ')}
                  </p>
                  <p className="mt-0.5 truncate text-[11px] text-slate-500">
                    Focus: {item.focus}
                  </p>
                </button>
                <button
                  type="button"
                  onClick={() => handleDeleteSaved(item.id)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                  aria-label="Delete comparison"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
