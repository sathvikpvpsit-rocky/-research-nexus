import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Briefcase,
  BookOpen,
  FileSpreadsheet,
  Lightbulb,
  Quote,
  GitCompare,
  BarChart3,
  Plus,
  Trash2,
  Loader2,
  AlertCircle,
  Download,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import StatCard from '../components/common/StatCard';
import StatusBadge from '../components/common/StatusBadge';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import { useResearch } from '../context/ResearchContext';
import {
  createResearchFindingRequest,
  deleteResearchFindingRequest,
  deleteSavedSummaryRequest,
  downloadExportFile,
  fetchWorkspaceOverview,
} from '../services/apiClient';

export default function WorkspacePage() {
  const navigate = useNavigate();
  const { papers, settings, currentUser, syncWorkspaceFromBackend } = useResearch();

  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [findingTitle, setFindingTitle] = useState('');
  const [findingText, setFindingText] = useState('');
  const [findingTopic, setFindingTopic] = useState('');
  const [findingPaperId, setFindingPaperId] = useState('');
  const [savingFinding, setSavingFinding] = useState(false);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError('');
    const res = await fetchWorkspaceOverview(settings.apiBaseUrl);
    setLoading(false);
    if (!res.ok) {
      setError(res.error || 'Unable to load your personal workspace.');
      return;
    }
    setOverview(res.data);
  }, [settings.apiBaseUrl]);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleAddFinding = async (e) => {
    e.preventDefault();
    setError('');
    if (!findingTitle.trim() || !findingText.trim()) {
      setError('Enter both a finding title and research finding summary.');
      return;
    }

    setSavingFinding(true);
    const res = await createResearchFindingRequest(settings.apiBaseUrl, {
      paper_id: findingPaperId ? Number(findingPaperId) : null,
      title: findingTitle.trim(),
      finding_text: findingText.trim(),
      topic: findingTopic.trim(),
    });
    setSavingFinding(false);

    if (!res.ok) {
      setError(res.error || 'Unable to save research finding.');
      return;
    }

    setFindingTitle('');
    setFindingText('');
    setFindingTopic('');
    setFindingPaperId('');
    await loadOverview();
    syncWorkspaceFromBackend();
  };

  const handleDeleteSummary = async (id) => {
    const res = await deleteSavedSummaryRequest(settings.apiBaseUrl, id);
    if (res.ok) {
      await loadOverview();
    }
  };

  const handleDeleteFinding = async (id) => {
    const res = await deleteResearchFindingRequest(settings.apiBaseUrl, id);
    if (res.ok) {
      await loadOverview();
    }
  };

  const counts = overview?.counts || {
    papers: 0,
    indexed_papers: 0,
    summaries: 0,
    findings: 0,
    citations: 0,
    comparisons: 0,
    evaluations: 0,
    history: 0,
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Personal Research Workspace"
        description={`Private academic workspace for ${
          currentUser?.full_name || 'Researcher'
        }${currentUser?.institution ? ` · ${currentUser.institution}` : ''}.`}
        badge="Private Workspace"
      />

      {error ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>{error}</span>
        </div>
      ) : null}

      {/* Personal Counts */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard
          label="My Papers"
          value={counts.papers}
          subtitle={`${counts.indexed_papers} search ready`}
          icon={BookOpen}
        />
        <StatCard
          label="Saved Summaries"
          value={counts.summaries}
          subtitle="Structured digests"
          icon={FileSpreadsheet}
        />
        <StatCard
          label="Research Findings"
          value={counts.findings}
          subtitle="Key takeaways"
          icon={Lightbulb}
        />
        <StatCard
          label="Citations & Reviews"
          value={counts.citations + counts.comparisons + counts.evaluations}
          subtitle={`${counts.citations} citations · ${counts.comparisons} comparisons`}
          icon={Briefcase}
        />
      </div>

      {loading ? (
        <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white py-12 text-sm text-slate-500">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
          Loading personal workspace...
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Save Research Finding Form + List */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-6">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Lightbulb className="h-4 w-4 text-violet-600" />
                <h2 className="text-base font-bold text-[#0B1528]">
                  Saved Research Findings ({overview?.research_findings?.length || 0})
                </h2>
              </div>
            </div>

            <form onSubmit={handleAddFinding} className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <input
                type="text"
                value={findingTitle}
                onChange={(e) => setFindingTitle(e.target.value)}
                placeholder="Finding headline (e.g., Overlapping 900-char chunks boost recall by 18.4%)"
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs focus:border-violet-500 focus:outline-none"
              />
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  value={findingTopic}
                  onChange={(e) => setFindingTopic(e.target.value)}
                  placeholder="Topic tag (optional)"
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs focus:border-violet-500 focus:outline-none"
                />
                <select
                  value={findingPaperId}
                  onChange={(e) => setFindingPaperId(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 focus:border-violet-500 focus:outline-none"
                >
                  <option value="">Link to library paper (optional)</option>
                  {papers.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title}
                    </option>
                  ))}
                </select>
              </div>
              <textarea
                rows={3}
                value={findingText}
                onChange={(e) => setFindingText(e.target.value)}
                placeholder="Write key evidence, quantitative result, or synthesis finding..."
                className="w-full rounded-xl border border-slate-200 bg-white p-3 text-xs focus:border-violet-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={savingFinding}
                className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white hover:bg-violet-700 disabled:opacity-50"
              >
                {savingFinding ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Plus className="h-3.5 w-3.5" />
                )}
                Save Finding
              </button>
            </form>

            <div className="space-y-2.5">
              {(overview?.research_findings || []).length === 0 ? (
                <p className="text-xs text-slate-500">
                  No saved findings yet. Record key evidence from your literature above.
                </p>
              ) : (
                overview.research_findings.map((item) => (
                  <div
                    key={item.id}
                    className="rounded-xl border border-slate-200 bg-white p-3.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-xs font-bold text-[#0B1528]">{item.title}</p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          {item.topic ? <StatusBadge tone="violet">{item.topic}</StatusBadge> : null}
                          {item.paper_title ? (
                            <StatusBadge tone="slate">{item.paper_title}</StatusBadge>
                          ) : null}
                        </div>
                      </div>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() =>
                            downloadExportFile(settings.apiBaseUrl, {
                              item_type: 'finding',
                              item_id: item.id,
                              format: 'pdf',
                            })
                          }
                          className="rounded-lg px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-100"
                        >
                          PDF
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            downloadExportFile(settings.apiBaseUrl, {
                              item_type: 'finding',
                              item_id: item.id,
                              format: 'txt',
                            })
                          }
                          className="rounded-lg px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-100"
                        >
                          TXT
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteFinding(item.id)}
                          className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                          aria-label="Delete finding"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-slate-600">
                      {item.finding_text}
                    </p>
                  </div>
                ))
              )}
            </div>
          </section>

          {/* Saved Summaries */}
          <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-6">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="h-4 w-4 text-violet-600" />
                <h2 className="text-base font-bold text-[#0B1528]">
                  Saved Summaries ({overview?.saved_summaries?.length || 0})
                </h2>
              </div>
              <button
                type="button"
                onClick={() => navigate('/summarizer')}
                className="text-xs font-semibold text-violet-700 hover:text-violet-800"
              >
                + New Summary
              </button>
            </div>

            {(overview?.saved_summaries || []).length === 0 ? (
              <p className="text-xs text-slate-500">
                No saved summaries yet. Generate a summary in Paper Summarizer and click Save to Workspace.
              </p>
            ) : (
              <div className="space-y-3">
                {overview.saved_summaries.map((sum) => (
                  <article
                    key={sum.id}
                    className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
                  >
                    <div className="mb-2 flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-xs font-bold text-[#0B1528]">{sum.paper_title}</h3>
                        <StatusBadge tone="slate" className="mt-1">
                          {sum.summary_mode}
                        </StatusBadge>
                      </div>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() =>
                            downloadExportFile(settings.apiBaseUrl, {
                              item_type: 'summary',
                              item_id: sum.id,
                              format: 'pdf',
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          <Download className="h-3 w-3" />
                          PDF
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            downloadExportFile(settings.apiBaseUrl, {
                              item_type: 'summary',
                              item_id: sum.id,
                              format: 'txt',
                            })
                          }
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          <Download className="h-3 w-3" />
                          TXT
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteSummary(sum.id)}
                          className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                          aria-label="Delete saved summary"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                    <MarkdownRenderer content={sum.summary_markdown} compact />
                  </article>
                ))}
              </div>
            )}

            {/* Quick Workspace Shortcuts */}
            <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={() => navigate('/citations')}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <Quote className="h-3.5 w-3.5 text-violet-600" />
                Citations ({counts.citations})
              </button>
              <button
                type="button"
                onClick={() => navigate('/compare')}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <GitCompare className="h-3.5 w-3.5 text-violet-600" />
                Comparisons ({counts.comparisons})
              </button>
              <button
                type="button"
                onClick={() => navigate('/evaluation')}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <BarChart3 className="h-3.5 w-3.5 text-violet-600" />
                Evaluations ({counts.evaluations})
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
