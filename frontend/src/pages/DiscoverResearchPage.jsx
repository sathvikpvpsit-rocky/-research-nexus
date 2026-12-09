import { useEffect, useMemo, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Compass,
  Search,
  SlidersHorizontal,
  AlertCircle,
  BookOpen,
  FileText,
  Sparkles,
  Loader2,
  Lightbulb,
  GitCompare,
  Layers,
  CheckSquare,
  Square,
  ArrowUpDown,
  Download,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import EmptyState from '../components/common/EmptyState';
import PaperCard from '../components/papers/PaperCard';
import StatusBadge from '../components/common/StatusBadge';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import PromptStrategySelector from '../components/common/PromptStrategySelector';
import { useResearch } from '../context/ResearchContext';
import {
  comparePaperMethodologiesRequest,
  discoverPapersRequest,
  downloadExportFile,
  extractResearchInsightsRequest,
  recommendPapersRequest,
} from '../services/apiClient';

const TABS = [
  { id: 'search', label: 'Search & Recommendations', icon: Search },
  { id: 'insights', label: 'Concepts & Research Gaps', icon: Lightbulb },
  { id: 'compare', label: 'Compare Methodologies', icon: GitCompare },
];

export default function DiscoverResearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const {
    papers,
    settings,
    syncWorkspaceFromBackend,
    toggleStarPaper,
    touchPaperAccess,
  } = useResearch();

  const initialTab = searchParams.get('tab') || 'search';
  const [activeTab, setActiveTab] = useState(
    TABS.some((t) => t.id === initialTab) ? initialTab : 'search'
  );

  // Tab 1: Semantic Search & Paper Recommendations
  const initialQuery = searchParams.get('q') || '';
  const [query, setQuery] = useState(initialQuery);
  const [yearFilter, setYearFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [sortBy, setSortBy] = useState('relevance');
  const [scope, setScope] = useState('all');
  const [loading, setLoading] = useState(false);
  const [recommendLoading, setRecommendLoading] = useState(false);
  const [remoteError, setRemoteError] = useState('');
  const [remoteResults, setRemoteResults] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [relatedTopics, setRelatedTopics] = useState([]);
  const [recommendNote, setRecommendNote] = useState('');
  const [hasRecommended, setHasRecommended] = useState(false);
  const [indexedPapersCount, setIndexedPapersCount] = useState(0);
  const [hasSearched, setHasSearched] = useState(Boolean(initialQuery));

  // Tab 2: Concepts & Research Gaps
  const [insightQuery, setInsightQuery] = useState('');
  const [insightPaperIds, setInsightPaperIds] = useState([]);
  const [insightTechnique, setInsightTechnique] = useState('contextual');
  const [insightRole, setInsightRole] = useState('academic_researcher');
  const [insightLoading, setInsightLoading] = useState(false);
  const [insightError, setInsightError] = useState('');
  const [insightResult, setInsightResult] = useState(null);

  // Tab 3: Compare Methodologies
  const [comparePaperIds, setComparePaperIds] = useState([]);
  const [compareFocus, setCompareFocus] = useState('');
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareError, setCompareError] = useState('');
  const [compareResult, setCompareResult] = useState(null);

  useEffect(() => {
    const qParam = searchParams.get('q') || '';
    const tabParam = searchParams.get('tab');
    setQuery(qParam);
    if (qParam) {
      setHasSearched(true);
    }
    if (tabParam && TABS.some((t) => t.id === tabParam)) {
      setActiveTab(tabParam);
    }
  }, [searchParams]);

  const availableYears = useMemo(() => {
    const base = new Set(['2026', '2025', '2024', '2023']);
    papers.forEach((p) => {
      if (p.year) base.add(String(p.year));
    });
    return Array.from(base).sort((a, b) => Number(b) - Number(a));
  }, [papers]);

  const localMatches = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = papers.filter((paper) => {
      const matchesYear = yearFilter === 'all' || String(paper.year) === yearFilter;
      if (!matchesYear) return false;
      if (statusFilter === 'indexed' && paper.processingStatus !== 'indexed') return false;
      if (statusFilter === 'needs_attention' && paper.processingStatus === 'indexed') return false;
      if (!q) return true;
      const haystack = `${paper.title} ${paper.authors} ${paper.abstract} ${paper.venue}`.toLowerCase();
      return haystack.includes(q);
    });

    return [...filtered].sort((a, b) => {
      if (sortBy === 'year_desc') return Number(b.year || 0) - Number(a.year || 0);
      if (sortBy === 'year_asc') return Number(a.year || 9999) - Number(b.year || 9999);
      if (sortBy === 'title') return (a.title || '').localeCompare(b.title || '');
      return 0;
    });
  }, [papers, query, yearFilter, statusFilter, sortBy]);

  const switchTab = (tabId) => {
    setActiveTab(tabId);
    const next = new URLSearchParams(searchParams);
    if (tabId === 'search') {
      next.delete('tab');
    } else {
      next.set('tab', tabId);
    }
    setSearchParams(next);
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    setHasSearched(true);
    setRemoteError('');

    if (trimmed) {
      setSearchParams({ q: trimmed });
    } else {
      setSearchParams({});
      setRemoteResults([]);
      return;
    }

    if (scope === 'local') {
      setRemoteResults([]);
      return;
    }

    setLoading(true);
    const res = await discoverPapersRequest(settings.apiBaseUrl, trimmed, {
      year: yearFilter,
      scope,
      status: statusFilter,
      sort: sortBy === 'relevance' ? 'newest' : sortBy,
    });
    setLoading(false);

    if (!res.ok) {
      setRemoteResults([]);
      setRemoteError(
        res.error || 'Semantic search is temporarily unavailable. Matching library titles are shown below.'
      );
      return;
    }

    setRemoteResults(Array.isArray(res.data?.results) ? res.data.results : []);
    setIndexedPapersCount(res.data?.indexed_papers_count ?? 0);
    if (res.data?.semantic_warning) {
      setRemoteError(res.data.semantic_warning);
    }
    syncWorkspaceFromBackend();
  };

  const handleRecommend = async (overrideQuery = null) => {
    const targetQuery = (overrideQuery ?? query).trim();
    if (!targetQuery) {
      setRemoteError('Enter a research question or topic first to generate recommendations.');
      return;
    }
    if (overrideQuery !== null) {
      setQuery(overrideQuery);
      setSearchParams({ q: overrideQuery });
    }

    setRemoteError('');
    setRecommendNote('');
    setHasRecommended(true);
    setRecommendLoading(true);
    const res = await recommendPapersRequest(settings.apiBaseUrl, {
      query: targetQuery,
      year: yearFilter,
      status: statusFilter,
      sort: sortBy,
      top_k: 8,
    });
    setRecommendLoading(false);

    if (!res.ok) {
      setRecommendations([]);
      setRelatedTopics([]);
      setRemoteError(res.error || 'Unable to generate paper recommendations right now.');
      return;
    }

    setRecommendations(Array.isArray(res.data?.recommendations) ? res.data.recommendations : []);
    setRelatedTopics(Array.isArray(res.data?.related_topics) ? res.data.related_topics : []);
    setIndexedPapersCount(res.data?.indexed_papers_count ?? 0);
    if (res.data?.semantic_warning || res.data?.ai_note) {
      setRecommendNote(res.data?.semantic_warning || res.data?.ai_note || '');
    }
    syncWorkspaceFromBackend();
  };

  const toggleSelection = (id, currentList, setList, maxCount = 4) => {
    const numId = Number(id);
    if (currentList.includes(numId)) {
      setList(currentList.filter((item) => item !== numId));
      return;
    }
    if (currentList.length >= maxCount) return;
    setList([...currentList, numId]);
  };

  const handleExtractInsights = async (e) => {
    e.preventDefault();
    setInsightError('');
    if (!insightQuery.trim() && insightPaperIds.length === 0) {
      setInsightError('Enter a research area or select at least one paper from your library.');
      return;
    }

    setInsightLoading(true);
    const res = await extractResearchInsightsRequest(settings.apiBaseUrl, {
      query: insightQuery.trim(),
      paper_ids: insightPaperIds,
      year: yearFilter,
      prompt_technique: insightTechnique,
      prompt_role: insightRole,
    });
    setInsightLoading(false);

    if (!res.ok) {
      setInsightError(res.error || 'Research insights are temporarily unavailable. Please try again.');
      return;
    }

    setInsightResult(res.data);
    syncWorkspaceFromBackend();
  };

  const handleCompareMethodologies = async (e) => {
    e.preventDefault();
    setCompareError('');
    if (comparePaperIds.length < 2) {
      setCompareError('Select between 2 and 4 papers from your library to compare methodologies.');
      return;
    }

    setCompareLoading(true);
    const res = await comparePaperMethodologiesRequest(settings.apiBaseUrl, {
      paper_ids: comparePaperIds,
      focus: compareFocus.trim(),
    });
    setCompareLoading(false);

    if (!res.ok) {
      setCompareError(res.error || 'Methodology comparison is temporarily unavailable. Please try again.');
      return;
    }

    setCompareResult(res.data);
    syncWorkspaceFromBackend();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Discover Research"
        description="Search passages, rank relevant papers, identify research gaps, and compare methodologies across your academic library."
        badge="Research Discovery"
      />

      {/* Mode Switcher Tabs */}
      <div className="flex flex-wrap gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-xs">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => switchTab(tab.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                active
                  ? 'bg-[#0B1528] text-white shadow-xs'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              <Icon className={`h-4 w-4 ${active ? 'text-violet-300' : 'text-slate-400'}`} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: SEARCH & RECOMMENDATIONS */}
      {activeTab === 'search' ? (
        <div className="space-y-6">
          <form
            onSubmit={handleSearch}
            className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex flex-col gap-3 md:flex-row">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Ask a research concept, methodology, or keyword..."
                  className="w-full rounded-xl border border-slate-200 py-2.5 pr-4 pl-10 text-sm text-slate-900 placeholder-slate-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="submit"
                  disabled={loading || recommendLoading}
                  className="inline-flex items-center gap-2 rounded-xl bg-violet-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-60"
                >
                  {loading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Compass className="h-4 w-4" />
                  )}
                  {loading ? 'Searching...' : 'Search Passages'}
                </button>
                <button
                  type="button"
                  onClick={() => handleRecommend()}
                  disabled={loading || recommendLoading}
                  className="inline-flex items-center gap-2 rounded-xl border border-violet-200 bg-violet-50 px-4 py-2.5 text-sm font-semibold text-violet-700 transition hover:bg-violet-100 disabled:opacity-60"
                >
                  {recommendLoading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Sparkles className="h-4 w-4" />
                  )}
                  {recommendLoading ? 'Ranking...' : 'Recommend Papers'}
                </button>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5 pt-1">
              <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5">
                <SlidersHorizontal className="h-3.5 w-3.5 text-slate-500" />
                <select
                  value={yearFilter}
                  onChange={(e) => setYearFilter(e.target.value)}
                  aria-label="Filter by publication year"
                  className="bg-transparent text-xs font-medium text-slate-700 focus:outline-none"
                >
                  <option value="all">All Years</option>
                  {availableYears.map((yr) => (
                    <option key={yr} value={yr}>
                      {yr}
                    </option>
                  ))}
                </select>
              </div>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                aria-label="Filter by indexing status"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 focus:outline-none"
              >
                <option value="all">All Statuses</option>
                <option value="indexed">Search Ready Only</option>
                <option value="needs_attention">Needs Attention</option>
              </select>

              <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5">
                <ArrowUpDown className="h-3.5 w-3.5 text-slate-500" />
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value)}
                  aria-label="Sort results"
                  className="bg-transparent text-xs font-medium text-slate-700 focus:outline-none"
                >
                  <option value="relevance">Sort: Relevance</option>
                  <option value="year_desc">Sort: Newest Year</option>
                  <option value="year_asc">Sort: Oldest Year</option>
                  <option value="title">Sort: Title (A–Z)</option>
                </select>
              </div>

              <select
                value={scope}
                onChange={(e) => setScope(e.target.value)}
                aria-label="Search scope"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 focus:outline-none"
              >
                <option value="all">Semantic Passages + Library</option>
                <option value="local">Metadata Only</option>
              </select>
            </div>
          </form>

          {remoteError || recommendNote ? (
            <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <p className="text-xs leading-relaxed text-amber-900">
                {remoteError || recommendNote}
              </p>
            </div>
          ) : null}

          {/* Ranked Paper Recommendations & Related Topics */}
          {hasRecommended ? (
            <section className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-[#0B1528]">
                    Recommended Papers for Your Query ({recommendations.length})
                  </h2>
                  <p className="text-xs text-slate-500">
                    Ranked using full-text passage relevance when available, with metadata matching as fallback.
                  </p>
                </div>
              </div>

              {recommendLoading ? (
                <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white py-10 text-sm text-slate-500">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
                  Evaluating relevance across your library...
                </div>
              ) : recommendations.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 p-5 text-center text-xs text-slate-600">
                  No library papers matched this topic closely yet. Try uploading relevant PDFs or broadening your keywords.
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {recommendations.map((rec) => (
                    <article
                      key={`rec-${rec.id}`}
                      className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-violet-300"
                    >
                      <div>
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <h3 className="text-sm font-bold text-[#0B1528]">{rec.title}</h3>
                          <StatusBadge
                            tone={rec.evidence_type === 'full_text_semantic' ? 'emerald' : 'slate'}
                          >
                            {Math.round((rec.relevance_score || 0) * 100)}% match
                          </StatusBadge>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          {rec.authors || 'Unspecified Author'}
                          {rec.publication_year ? ` · ${rec.publication_year}` : ''}
                        </p>

                        <div className="mt-2.5 flex flex-wrap gap-1.5">
                          <StatusBadge
                            tone={rec.evidence_type === 'full_text_semantic' ? 'violet' : 'amber'}
                          >
                            {rec.evidence_type === 'full_text_semantic'
                              ? 'Full-Text Evidence'
                              : 'Metadata Match'}
                          </StatusBadge>
                          {Array.isArray(rec.matched_pages) && rec.matched_pages.length > 0 ? (
                            <StatusBadge tone="slate">
                              Pages {rec.matched_pages.join(', ')}
                            </StatusBadge>
                          ) : null}
                        </div>

                        {rec.best_snippet ? (
                          <p className="mt-3 line-clamp-3 rounded-xl bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
                            “{rec.best_snippet}”
                          </p>
                        ) : null}
                      </div>

                      <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-3">
                        <button
                          type="button"
                          onClick={() => navigate(`/library?selected=${rec.id}`)}
                          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          Open Paper
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            navigate(
                              `/assistant?paperId=${rec.id}&prompt=${encodeURIComponent(
                                `Explain how "${rec.title}" addresses: ${query.trim()}`
                              )}`
                            )
                          }
                          className="inline-flex items-center gap-1 rounded-lg bg-violet-50 px-3 py-1.5 text-xs font-semibold text-violet-700 hover:bg-violet-100"
                        >
                          <Sparkles className="h-3.5 w-3.5" />
                          Ask Assistant
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              )}

              {relatedTopics.length > 0 ? (
                <div className="rounded-2xl border border-violet-200 bg-violet-50/40 p-5">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-violet-600" />
                      <h3 className="text-sm font-bold text-[#0B1528]">
                        Related Research Directions
                      </h3>
                    </div>
                    <StatusBadge tone="violet">AI-Suggested Exploration</StatusBadge>
                  </div>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    {relatedTopics.map((item, idx) => (
                      <button
                        key={`${item.topic}-${idx}`}
                        type="button"
                        onClick={() => handleRecommend(item.topic)}
                        className="rounded-xl border border-violet-200/80 bg-white p-3 text-left transition hover:border-violet-400 hover:shadow-xs"
                      >
                        <p className="text-xs font-bold text-violet-900">{item.topic}</p>
                        {item.rationale ? (
                          <p className="mt-1 text-xs leading-relaxed text-slate-600">
                            {item.rationale}
                          </p>
                        ) : null}
                      </button>
                    ))}
                  </div>
                </div>
              ) : null}
            </section>
          ) : null}

          {/* Semantic Passage Results */}
          {hasSearched && scope === 'all' && query.trim() ? (
            <section>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-bold text-[#0B1528]">
                  Relevant Passages in Uploaded Papers ({remoteResults.length})
                </h2>
              </div>

              {loading ? (
                <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white py-10 text-sm text-slate-500">
                  <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
                  Searching uploaded papers...
                </div>
              ) : remoteResults.length === 0 ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 p-6 text-center">
                  <p className="text-sm font-medium text-slate-700">
                    {indexedPapersCount === 0
                      ? 'No indexed PDF papers available for passage search yet'
                      : 'No relevant passages found for this query'}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {indexedPapersCount === 0
                      ? 'Upload a text-based PDF research paper to enable semantic passage discovery.'
                      : 'Try broader academic keywords or check matching paper titles below.'}
                  </p>
                </div>
              ) : (
                <div className="space-y-3">
                  {remoteResults.map((item) => (
                    <article
                      key={item.chunk_id}
                      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-violet-300"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#0B1528] text-violet-300">
                            <FileText className="h-4 w-4" />
                          </div>
                          <div>
                            <h3 className="text-sm font-bold text-[#0B1528]">{item.title}</h3>
                            <p className="text-xs text-slate-500">
                              {item.authors || 'Unspecified Author'}
                              {item.publication_year ? ` · ${item.publication_year}` : ''}
                            </p>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          {item.page_number ? (
                            <StatusBadge tone="violet">Page {item.page_number}</StatusBadge>
                          ) : null}
                          {typeof item.similarity_score === 'number' ? (
                            <StatusBadge tone="emerald">
                              {Math.round(item.similarity_score * 100)}% relevance
                            </StatusBadge>
                          ) : null}
                        </div>
                      </div>

                      <p className="mt-3 rounded-xl bg-slate-50 p-3.5 text-sm leading-relaxed text-slate-700">
                        “{item.snippet}”
                      </p>

                      {item.paper_id ? (
                        <div className="mt-3 flex flex-wrap gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              navigate(
                                `/assistant?paperId=${item.paper_id}&prompt=${encodeURIComponent(
                                  `Based on "${item.title}", explain: ${query.trim()}`
                                )}`
                              )
                            }
                            className="inline-flex items-center gap-1.5 rounded-lg bg-violet-50 px-3 py-1.5 text-xs font-semibold text-violet-700 hover:bg-violet-100"
                          >
                            <Sparkles className="h-3.5 w-3.5" />
                            Ask AI About This Paper
                          </button>
                          <button
                            type="button"
                            onClick={() => navigate(`/library?selected=${item.paper_id}`)}
                            className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            View in Library
                          </button>
                        </div>
                      ) : null}
                    </article>
                  ))}
                </div>
              )}
            </section>
          ) : null}

          {/* Library Metadata Matches */}
          <section>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-bold text-[#0B1528]">
                Matching Papers in Your Library ({localMatches.length})
              </h2>
              <button
                type="button"
                onClick={() => navigate('/upload')}
                className="text-xs font-semibold text-violet-700 hover:text-violet-800"
              >
                + Upload More Papers
              </button>
            </div>

            {localMatches.length === 0 ? (
              <EmptyState
                icon={BookOpen}
                title={hasSearched ? 'No matching papers in your library' : 'Start exploring research'}
                description={
                  papers.length === 0
                    ? 'Your library is currently empty. Upload a research paper to start searching your collection.'
                    : 'Try adjusting your search keywords, status, or publication year filter.'
                }
                action={
                  papers.length === 0 ? (
                    <button
                      type="button"
                      onClick={() => navigate('/upload')}
                      className="rounded-xl bg-[#0B1528] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#13213c]"
                    >
                      Upload Research Paper
                    </button>
                  ) : null
                }
              />
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {localMatches.map((paper) => (
                  <PaperCard
                    key={paper.id}
                    paper={paper}
                    onToggleStar={toggleStarPaper}
                    onSelect={(p) => {
                      touchPaperAccess(p.id);
                      navigate(`/library?selected=${p.id}`);
                    }}
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      ) : null}

      {/* TAB 2: CONCEPTS & RESEARCH GAPS */}
      {activeTab === 'insights' ? (
        <div className="space-y-6">
          <form
            onSubmit={handleExtractInsights}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div>
              <h2 className="text-sm font-bold text-[#0B1528]">
                Identify Key Concepts, Research Gaps & Exploration Angles
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Combines direct passages from your uploaded papers with AI-assisted synthesis, keeping verified evidence distinct from suggested gaps.
              </p>
            </div>

            <div className="flex flex-col gap-3 md:flex-row">
              <input
                type="text"
                value={insightQuery}
                onChange={(e) => setInsightQuery(e.target.value)}
                placeholder="Enter a research topic, question, or methodology focus (optional if papers selected)..."
                className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
              <button
                type="submit"
                disabled={insightLoading}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-60"
              >
                {insightLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Lightbulb className="h-4 w-4" />
                )}
                {insightLoading ? 'Analyzing...' : 'Identify Concepts & Gaps'}
              </button>
            </div>

            <PromptStrategySelector
              technique={insightTechnique}
              onTechniqueChange={setInsightTechnique}
              role={insightRole}
              onRoleChange={setInsightRole}
              compact
            />

            {papers.length > 0 ? (
              <div>
                <p className="mb-2 text-xs font-semibold text-slate-600">
                  Optional: Scope to specific library papers (up to 4)
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {papers.map((paper) => {
                    const checked = insightPaperIds.includes(Number(paper.id));
                    return (
                      <button
                        key={`insight-pick-${paper.id}`}
                        type="button"
                        onClick={() =>
                          toggleSelection(paper.id, insightPaperIds, setInsightPaperIds, 4)
                        }
                        className={`flex items-start gap-2.5 rounded-xl border p-3 text-left transition ${
                          checked
                            ? 'border-violet-400 bg-violet-50/60'
                            : 'border-slate-200 bg-slate-50/50 hover:border-slate-300'
                        }`}
                      >
                        {checked ? (
                          <CheckSquare className="mt-0.5 h-4 w-4 shrink-0 text-violet-600" />
                        ) : (
                          <Square className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
                        )}
                        <div className="min-w-0">
                          <p className="truncate text-xs font-semibold text-[#0B1528]">
                            {paper.title}
                          </p>
                          <p className="text-[11px] text-slate-500">
                            {paper.year || 'n.d.'} ·{' '}
                            {paper.processingStatus === 'indexed'
                              ? 'Full text ready'
                              : 'Metadata/Abstract'}
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}
          </form>

          {insightError ? (
            <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <p className="text-xs leading-relaxed text-amber-900">{insightError}</p>
            </div>
          ) : null}

          {insightResult ? (
            <div className="space-y-5">
              {/* Grounded Evidence Banner & Passages */}
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Layers className="h-4 w-4 text-emerald-700" />
                    <h3 className="text-sm font-bold text-[#0B1528]">
                      Verified Evidence from Uploaded Papers (
                      {insightResult.grounded_evidence?.length || 0})
                    </h3>
                  </div>
                  <StatusBadge
                    tone={insightResult.evidence_status === 'grounded' ? 'emerald' : 'amber'}
                  >
                    {insightResult.evidence_status === 'grounded'
                      ? 'Grounded in Full-Text Passages'
                      : insightResult.evidence_status === 'metadata_only'
                      ? 'Based on Paper Abstracts Only'
                      : 'General Exploration (No Indexed Match)'}
                  </StatusBadge>
                </div>

                {Array.isArray(insightResult.grounded_evidence) &&
                insightResult.grounded_evidence.length > 0 ? (
                  <div className="space-y-2.5">
                    {insightResult.grounded_evidence.map((ev) => (
                      <div
                        key={ev.chunk_id}
                        className="rounded-xl border border-emerald-200/80 bg-white p-3.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-bold text-[#0B1528]">{ev.title}</span>
                          <div className="flex items-center gap-1.5">
                            {ev.page_number ? (
                              <StatusBadge tone="violet">Page {ev.page_number}</StatusBadge>
                            ) : null}
                            <StatusBadge tone="emerald">
                              {Math.round((ev.similarity_score || 0) * 100)}% relevance
                            </StatusBadge>
                          </div>
                        </div>
                        <p className="mt-2 text-xs leading-relaxed text-slate-700">
                          “{ev.snippet}”
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-600">
                    No direct PDF passages exceeded the similarity threshold for this focus; the concepts and gaps below rely on available abstracts or general academic reasoning.
                  </p>
                )}
              </div>

              {/* AI-Synthesized Concepts & Gaps */}
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                  <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-sm font-bold text-[#0B1528]">Key Research Concepts</h3>
                    <StatusBadge tone="violet">Extracted & Synthesized</StatusBadge>
                  </div>
                  {insightResult.key_concepts?.length ? (
                    <div className="space-y-3">
                      {insightResult.key_concepts.map((c, idx) => (
                        <div
                          key={`${c.name}-${idx}`}
                          className="rounded-xl border border-slate-100 bg-slate-50/70 p-3"
                        >
                          <p className="text-xs font-bold text-[#0B1528]">{c.name}</p>
                          <p className="mt-1 text-xs leading-relaxed text-slate-600">
                            {c.explanation}
                          </p>
                          {c.citation ? (
                            <p className="mt-1.5 text-[11px] font-semibold text-violet-700">
                              Source: {c.citation}
                            </p>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-500">See structured synthesis below.</p>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                  <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-sm font-bold text-[#0B1528]">
                      Identified Research Gaps
                    </h3>
                    <StatusBadge tone="amber">AI Synthesis</StatusBadge>
                  </div>
                  {insightResult.research_gaps?.length ? (
                    <div className="space-y-3">
                      {insightResult.research_gaps.map((g, idx) => (
                        <div
                          key={`${g.gap}-${idx}`}
                          className="rounded-xl border border-amber-100 bg-amber-50/40 p-3"
                        >
                          <p className="text-xs font-bold text-[#0B1528]">{g.gap}</p>
                          <p className="mt-1 text-xs leading-relaxed text-slate-600">
                            {g.rationale}
                          </p>
                          {g.grounded_in ? (
                            <p className="mt-1.5 text-[11px] font-medium text-amber-800">
                              Context: {g.grounded_in}
                            </p>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-500">See structured synthesis below.</p>
                  )}
                </div>
              </div>

              {insightResult.synthesis_markdown ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                    <h3 className="text-sm font-bold text-[#0B1528]">
                      Detailed Evidence & Gap Report
                    </h3>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          downloadExportFile(settings.apiBaseUrl, {
                            item_type: 'insight',
                            format: 'pdf',
                            title: `Research Insights: ${insightResult.query || 'Library Synthesis'}`,
                            content: insightResult.synthesis_markdown,
                            source_info: `Evidence status: ${insightResult.evidence_status}`,
                          })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Download className="h-3.5 w-3.5" />
                        PDF
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          downloadExportFile(settings.apiBaseUrl, {
                            item_type: 'insight',
                            format: 'txt',
                            title: `Research Insights: ${insightResult.query || 'Library Synthesis'}`,
                            content: insightResult.synthesis_markdown,
                            source_info: `Evidence status: ${insightResult.evidence_status}`,
                          })
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Download className="h-3.5 w-3.5" />
                        TXT
                      </button>
                      <StatusBadge tone="violet">Structured Report</StatusBadge>
                    </div>
                  </div>
                  <MarkdownRenderer content={insightResult.synthesis_markdown} />
                </div>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}

      {/* TAB 3: COMPARE METHODOLOGIES */}
      {activeTab === 'compare' ? (
        <div className="space-y-6">
          <form
            onSubmit={handleCompareMethodologies}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-[#0B1528]">
                  Cross-Paper Methodology Comparison
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Select 2 to 4 papers from your library to compare research objectives, methods, evaluation metrics, and limitations side-by-side.
                </p>
              </div>
              <StatusBadge tone="violet">
                {comparePaperIds.length} / 4 Selected
              </StatusBadge>
            </div>

            {papers.length < 2 ? (
              <EmptyState
                icon={GitCompare}
                title="Upload at least two papers to compare"
                description="Methodology comparison requires 2 to 4 papers in your research library."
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
                    const checked = comparePaperIds.includes(Number(paper.id));
                    return (
                      <button
                        key={`cmp-${paper.id}`}
                        type="button"
                        onClick={() =>
                          toggleSelection(paper.id, comparePaperIds, setComparePaperIds, 4)
                        }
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
                            {paper.authors || 'Unspecified Author'}
                            {paper.year ? ` · ${paper.year}` : ''}
                          </p>
                          <div className="mt-1.5">
                            <StatusBadge
                              tone={paper.processingStatus === 'indexed' ? 'emerald' : 'slate'}
                            >
                              {paper.processingStatus === 'indexed'
                                ? `Full PDF Text (${paper.pageCount || 1} pages)`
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
                    value={compareFocus}
                    onChange={(e) => setCompareFocus(e.target.value)}
                    placeholder="Optional comparison focus (e.g., accuracy vs latency, privacy guarantees, dataset scale)..."
                    className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={compareLoading || comparePaperIds.length < 2}
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-50"
                  >
                    {compareLoading ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <GitCompare className="h-4 w-4" />
                    )}
                    {compareLoading ? 'Comparing Papers...' : 'Compare Methodologies'}
                  </button>
                </div>
              </>
            )}
          </form>

          {compareError ? (
            <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <p className="text-xs leading-relaxed text-amber-900">{compareError}</p>
            </div>
          ) : null}

          {compareResult ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
                <div>
                  <h3 className="text-base font-bold text-[#0B1528]">
                    Comparative Methodology Matrix
                  </h3>
                  <p className="text-xs text-slate-500">Focus: {compareResult.focus}</p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(compareResult.papers || []).map((p) => (
                    <StatusBadge
                      key={`basis-${p.id}`}
                      tone={p.evidence_basis === 'full_text' ? 'emerald' : 'amber'}
                    >
                      {p.title.slice(0, 28)}
                      {p.title.length > 28 ? '…' : ''}:{' '}
                      {p.evidence_basis === 'full_text' ? 'Full Text' : 'Abstract Only'}
                    </StatusBadge>
                  ))}
                </div>
              </div>

              <MarkdownRenderer content={compareResult.comparison} />
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
