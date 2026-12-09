import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileText,
  Star,
  Quote,
  Activity,
  UploadCloud,
  Bot,
  Compass,
  FileSpreadsheet,
  ArrowRight,
  Clock,
  Search,
  Sparkles,
  AlertCircle,
  Loader2,
  BookOpen,
} from 'lucide-react';
import { useResearch } from '../context/ResearchContext';
import StatCard from '../components/common/StatCard';
import EmptyState from '../components/common/EmptyState';
import StatusBadge from '../components/common/StatusBadge';

export default function DashboardPage() {
  const navigate = useNavigate();
  const {
    settings,
    stats,
    recentPapers,
    history,
    dataLoading,
    apiError,
    touchPaperAccess,
    logHistory,
  } = useResearch();
  const [discoverInput, setDiscoverInput] = useState('');
  const [assistantPrompt, setAssistantPrompt] = useState('');

  const handleDiscoverSubmit = (e) => {
    e.preventDefault();
    const q = discoverInput.trim();
    if (!q) {
      navigate('/discover');
      return;
    }
    logHistory({
      type: 'search',
      title: `Discovered topic: "${q}"`,
      detail: 'Launched from Dashboard discovery panel',
      route: `/discover?q=${encodeURIComponent(q)}`,
    });
    navigate(`/discover?q=${encodeURIComponent(q)}`);
  };

  const handleAssistantSubmit = (e) => {
    e.preventDefault();
    const q = assistantPrompt.trim();
    if (!q) {
      navigate('/assistant');
      return;
    }
    navigate(`/assistant?prompt=${encodeURIComponent(q)}`);
  };

  const quickActions = [
    {
      label: 'Upload Paper',
      description: 'Add PDF papers to library',
      icon: UploadCloud,
      to: '/upload',
      style: 'bg-[#0B1528] text-white hover:bg-[#13213c]',
    },
    {
      label: 'Ask AI Assistant',
      description: 'Explore concepts & literature',
      icon: Bot,
      to: '/assistant',
      style: 'bg-violet-600 text-white hover:bg-violet-700',
    },
    {
      label: 'Summarize Paper',
      description: 'Extract structured insights',
      icon: FileSpreadsheet,
      to: '/summarizer',
      style: 'bg-white text-[#0B1528] border border-slate-200 hover:border-violet-300 hover:bg-violet-50/40',
    },
    {
      label: 'Generate Citation',
      description: 'APA, IEEE, MLA & BibTeX',
      icon: Quote,
      to: '/citations',
      style: 'bg-white text-[#0B1528] border border-slate-200 hover:border-violet-300 hover:bg-violet-50/40',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#0B1528] via-[#13213c] to-[#2e1065] p-6 text-white shadow-lg sm:p-8">
        <div className="relative z-10 flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-violet-400/30 bg-violet-500/15 px-3 py-1 text-xs font-semibold text-violet-200">
              <Sparkles className="h-3.5 w-3.5" />
              Research Nexus Workspace
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
              Welcome back, {settings.researcherName || 'Researcher'}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-300">
              {settings.institution}. Organize your academic literature, explore research
              topics, generate verified citations, and synthesize papers in one focused workspace.
            </p>
          </div>

          <div className="flex flex-col gap-2 rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur-xs sm:min-w-[240px]">
            <div className="flex items-center gap-2 text-xs font-medium text-violet-200">
              <BookOpen className="h-3.5 w-3.5" />
              <span>Library Snapshot</span>
            </div>
            <p className="text-base font-bold text-white">
              {stats.totalPapers} {stats.totalPapers === 1 ? 'Research Paper' : 'Research Papers'}
            </p>
            <span className="text-xs text-slate-300">
              {stats.citationsGenerated}{' '}
              {stats.citationsGenerated === 1 ? 'saved citation' : 'saved citations'} ·{' '}
              {stats.starredPapers} starred
            </span>
          </div>
        </div>
      </section>

      {apiError ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          <AlertCircle className="h-4 w-4 shrink-0 text-amber-700" />
          <span>{apiError}</span>
        </div>
      ) : null}

      {/* Research Overview Statistics */}
      <section aria-label="Workspace statistics">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-semibold tracking-wider text-slate-500 uppercase">
            Research Overview
          </h2>
          {dataLoading ? (
            <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-violet-600" />
              Loading workspace...
            </span>
          ) : null}
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Uploaded Papers"
            value={stats.totalPapers}
            helper={
              stats.totalPapers === 0
                ? 'No papers added yet'
                : `${stats.totalStorageKb} KB in your library`
            }
            icon={FileText}
            accent="navy"
          />
          <StatCard
            label="Starred Papers"
            value={stats.starredPapers}
            helper="Bookmarked in your workspace"
            icon={Star}
            accent="violet"
          />
          <StatCard
            label="Saved Citations"
            value={stats.citationsGenerated}
            helper="Formatted APA, IEEE, MLA & BibTeX"
            icon={Quote}
            accent="purple"
          />
          <StatCard
            label="Research Activities"
            value={stats.historyEvents}
            helper="Recent workspace actions"
            icon={Activity}
            accent="emerald"
          />
        </div>
      </section>

      {/* Quick Actions */}
      <section>
        <h2 className="mb-3 text-sm font-semibold tracking-wider text-slate-500 uppercase">
          Quick Actions
        </h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {quickActions.map((action) => {
            const Icon = action.icon;
            return (
              <button
                key={action.to}
                type="button"
                onClick={() => navigate(action.to)}
                className={`flex items-center justify-between rounded-2xl p-4 text-left shadow-xs transition duration-150 ${action.style}`}
              >
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/15">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold">{action.label}</p>
                    <p className="text-xs opacity-80">{action.description}</p>
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 opacity-75" />
              </button>
            );
          })}
        </div>
      </section>

      {/* Main Content Grid: Recent Papers + Discovery + AI Access */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Recently Uploaded Papers */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-[#0B1528]">Recently Uploaded Papers</h2>
              <p className="text-xs text-slate-500">
                Your latest academic papers and references
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/library')}
              className="text-xs font-semibold text-violet-700 hover:text-violet-800"
            >
              View Library →
            </button>
          </div>

          {dataLoading ? (
            <div className="flex items-center justify-center py-12 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
              Loading papers...
            </div>
          ) : recentPapers.length === 0 ? (
            <EmptyState
              icon={UploadCloud}
              title="No research papers yet"
              description="Upload your first PDF paper to build your personal research library and generate citations."
              action={
                <button
                  type="button"
                  onClick={() => navigate('/upload')}
                  className="inline-flex items-center gap-2 rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-violet-700"
                >
                  <UploadCloud className="h-4 w-4" />
                  Upload First Paper
                </button>
              }
            />
          ) : (
            <ul className="divide-y divide-slate-100">
              {recentPapers.map((paper) => (
                <li
                  key={paper.id}
                  className="flex flex-col justify-between gap-3 py-3.5 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0">
                    <button
                      type="button"
                      onClick={() => {
                        touchPaperAccess(paper.id);
                        navigate(`/library?selected=${paper.id}`);
                      }}
                      className="truncate text-left text-sm font-semibold text-[#0B1528] hover:text-violet-700"
                    >
                      {paper.title}
                    </button>
                    <p className="mt-0.5 truncate text-xs text-slate-500">
                      {paper.authors}
                      {paper.year ? ` · ${paper.year}` : ''}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <StatusBadge tone="neutral">{paper.fileType}</StatusBadge>
                    <button
                      type="button"
                      onClick={() => navigate(`/citations?paperId=${paper.id}`)}
                      className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
                    >
                      Cite
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Right Column: Discovery + AI Assistant Access */}
        <div className="space-y-6">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-50 text-violet-700">
                <Compass className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-[#0B1528]">Research Discovery</h2>
                <p className="text-xs text-slate-500">Search papers & topics</p>
              </div>
            </div>

            <form onSubmit={handleDiscoverSubmit} className="mt-4 space-y-2.5">
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={discoverInput}
                  onChange={(e) => setDiscoverInput(e.target.value)}
                  placeholder="e.g., Retrieval-Augmented Generation"
                  className="w-full rounded-xl border border-slate-200 py-2 pr-3 pl-9 text-sm text-slate-900 placeholder-slate-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                className="w-full rounded-xl bg-[#0B1528] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#13213c]"
              >
                Explore Literature
              </button>
            </form>
          </section>

          <section className="rounded-2xl border border-violet-200 bg-gradient-to-br from-violet-50 via-white to-purple-50 p-5 shadow-xs">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-600 text-white">
                <Bot className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-[#0B1528]">AI Research Assistant</h2>
                <p className="text-xs text-slate-600">Concept explanations & synthesis</p>
              </div>
            </div>

            <form onSubmit={handleAssistantSubmit} className="mt-4 space-y-2.5">
              <textarea
                rows={2}
                value={assistantPrompt}
                onChange={(e) => setAssistantPrompt(e.target.value)}
                placeholder="Ask a research question to open in the AI Assistant..."
                className="w-full resize-none rounded-xl border border-violet-200 bg-white p-3 text-sm text-slate-900 placeholder-slate-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
              <button
                type="submit"
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-violet-700"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Open AI Assistant
              </button>
            </form>
          </section>
        </div>
      </div>

      {/* Research Activity Overview */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-violet-600" />
            <h2 className="text-base font-bold text-[#0B1528]">Recent Research Activity</h2>
          </div>
          <button
            type="button"
            onClick={() => navigate('/history')}
            className="text-xs font-semibold text-violet-700 hover:text-violet-800"
          >
            Full History →
          </button>
        </div>

        {history.length === 0 ? (
          <p className="rounded-xl bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
            No research activity recorded yet. Uploading a paper, exploring a topic, or saving a
            citation will appear here.
          </p>
        ) : (
          <ul className="space-y-2.5">
            {history.slice(0, 5).map((item) => (
              <li
                key={item.id}
                className="flex flex-col justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 px-4 py-3 sm:flex-row sm:items-center"
              >
                <div>
                  <p className="text-sm font-medium text-[#0B1528]">{item.title}</p>
                  {item.detail ? <p className="text-xs text-slate-500">{item.detail}</p> : null}
                </div>
                <span className="shrink-0 text-xs text-slate-400">
                  {new Date(item.timestamp).toLocaleString()}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
