import { useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Library,
  Search,
  UploadCloud,
  Star,
  FileText,
  AlertCircle,
  Loader2,
  RefreshCw,
  GitCompare,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import EmptyState from '../components/common/EmptyState';
import PaperCard from '../components/papers/PaperCard';
import StatusBadge from '../components/common/StatusBadge';
import { useResearch } from '../context/ResearchContext';

export default function LibraryPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const {
    papers,
    dataLoading,
    apiError,
    toggleStarPaper,
    deletePaper,
    reindexPaper,
    touchPaperAccess,
  } = useResearch();

  const [search, setSearch] = useState('');
  const [filterMode, setFilterMode] = useState('all');
  const [sortBy, setSortBy] = useState('recent');
  const [actionError, setActionError] = useState('');
  const [reindexingId, setReindexingId] = useState(null);

  const selectedId = searchParams.get('selected');
  const selectedPaper = useMemo(
    () => papers.find((p) => String(p.id) === String(selectedId)) || null,
    [papers, selectedId]
  );

  const handleSelectPaper = (paper) => {
    touchPaperAccess(paper.id);
    setSearchParams({ selected: String(paper.id) });
  };

  const handleDeletePaper = async (paperId) => {
    setActionError('');
    const res = await deletePaper(paperId);
    if (!res.ok) {
      setActionError(res.error || 'Unable to remove paper. Please try again.');
      return;
    }
    if (String(selectedId) === String(paperId)) {
      setSearchParams({});
    }
  };

  const handleReindex = async (paperId) => {
    setActionError('');
    setReindexingId(paperId);
    const res = await reindexPaper(paperId);
    setReindexingId(null);
    if (!res.ok) {
      setActionError(res.error || 'Unable to process paper right now. Please try again.');
    }
  };

  const filteredPapers = useMemo(() => {
    const q = search.trim().toLowerCase();
    return [...papers]
      .filter((p) => {
        if (filterMode === 'starred' && !p.starred) return false;
        if (filterMode === 'indexed' && p.processingStatus !== 'indexed') return false;
        if (filterMode === 'attention' && p.processingStatus === 'indexed') return false;
        if (!q) return true;
        const hay = `${p.title} ${p.authors} ${p.venue} ${p.abstract}`.toLowerCase();
        return hay.includes(q);
      })
      .sort((a, b) => {
        if (sortBy === 'title') return a.title.localeCompare(b.title);
        if (sortBy === 'year') return Number(b.year || 0) - Number(a.year || 0);
        if (sortBy === 'uploaded') return new Date(b.uploadedAt) - new Date(a.uploadedAt);
        return new Date(b.lastAccessedAt) - new Date(a.lastAccessedAt);
      });
  }, [papers, search, filterMode, sortBy]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="My Research Library"
        description="Browse, filter, and organize your uploaded research papers."
        badge={`${papers.length} ${papers.length === 1 ? 'Paper' : 'Papers'}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {papers.length >= 2 ? (
              <button
                type="button"
                onClick={() => navigate('/discover?tab=compare')}
                className="inline-flex items-center gap-2 rounded-xl border border-violet-200 bg-violet-50 px-3.5 py-2 text-xs font-semibold text-violet-700 transition hover:bg-violet-100"
              >
                <GitCompare className="h-4 w-4" />
                Compare Methodologies
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => navigate('/upload')}
              className="inline-flex items-center gap-2 rounded-xl bg-[#0B1528] px-4 py-2 text-xs font-semibold text-white transition hover:bg-[#13213c]"
            >
              <UploadCloud className="h-4 w-4 text-violet-300" />
              Upload PDF
            </button>
          </div>
        }
      />

      {apiError || actionError ? (
        <div className="flex items-center gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          <AlertCircle className="h-4 w-4 shrink-0 text-amber-700" />
          <span>{actionError || apiError}</span>
        </div>
      ) : null}

      {/* Filter & Search Toolbar */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter library by title, author, journal, or abstract..."
            className="w-full rounded-xl border border-slate-200 py-2 pr-4 pl-10 text-sm focus:border-violet-500 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setFilterMode('all')}
            className={`rounded-xl px-3 py-2 text-xs font-semibold transition ${
              filterMode === 'all'
                ? 'bg-[#0B1528] text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            All ({papers.length})
          </button>
          <button
            type="button"
            onClick={() => setFilterMode('starred')}
            className={`inline-flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-semibold transition ${
              filterMode === 'starred'
                ? 'bg-violet-600 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            <Star className="h-3.5 w-3.5" />
            Starred
          </button>
          <button
            type="button"
            onClick={() => setFilterMode('indexed')}
            className={`rounded-xl px-3 py-2 text-xs font-semibold transition ${
              filterMode === 'indexed'
                ? 'bg-emerald-600 text-white'
                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
            }`}
          >
            Search Ready
          </button>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            aria-label="Sort papers"
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 focus:outline-none"
          >
            <option value="recent">Recently Accessed</option>
            <option value="uploaded">Newest Uploaded</option>
            <option value="year">Publication Year</option>
            <option value="title">Title (A–Z)</option>
          </select>
        </div>
      </div>

      {/* Library Grid + Optional Inspector */}
      {dataLoading ? (
        <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white py-16 text-sm text-slate-500">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-violet-600" />
          Loading your research library...
        </div>
      ) : filteredPapers.length === 0 ? (
        <EmptyState
          icon={Library}
          title={papers.length === 0 ? 'Your research library is empty' : 'No matching papers'}
          description={
            papers.length === 0
              ? 'Upload PDF papers to organize your literature and generate academic citations.'
              : 'Clear your search filter or switch back to All papers.'
          }
          action={
            papers.length === 0 ? (
              <button
                type="button"
                onClick={() => navigate('/upload')}
                className="inline-flex items-center gap-2 rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-violet-700"
              >
                <UploadCloud className="h-4 w-4" />
                Upload Research Paper
              </button>
            ) : null
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div
            className={`grid grid-cols-1 gap-4 ${
              selectedPaper ? 'lg:col-span-2' : 'lg:col-span-3 md:grid-cols-2'
            }`}
          >
            {filteredPapers.map((paper) => (
              <PaperCard
                key={paper.id}
                paper={paper}
                onToggleStar={toggleStarPaper}
                onDelete={handleDeletePaper}
                onSelect={handleSelectPaper}
              />
            ))}
          </div>

          {selectedPaper ? (
            <aside className="h-fit rounded-2xl border border-violet-200 bg-white p-5 shadow-xs">
              <div className="flex items-start justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-violet-600" />
                  <h3 className="text-sm font-bold text-[#0B1528]">Paper Details</h3>
                </div>
                <button
                  type="button"
                  onClick={() => setSearchParams({})}
                  className="text-xs font-medium text-slate-400 hover:text-slate-700"
                >
                  Close
                </button>
              </div>

              <div className="mt-4 space-y-3 text-xs">
                <div>
                  <p className="font-semibold text-slate-500">Title</p>
                  <p className="mt-0.5 text-sm font-semibold text-[#0B1528]">
                    {selectedPaper.title}
                  </p>
                </div>
                <div>
                  <p className="font-semibold text-slate-500">Authors & Year</p>
                  <p className="mt-0.5 text-slate-700">
                    {selectedPaper.authors}
                    {selectedPaper.year ? ` (${selectedPaper.year})` : ''}
                  </p>
                </div>
                {selectedPaper.venue ? (
                  <div>
                    <p className="font-semibold text-slate-500">Journal / Conference</p>
                    <p className="mt-0.5 text-slate-700">{selectedPaper.venue}</p>
                  </div>
                ) : null}
                {selectedPaper.doi ? (
                  <div>
                    <p className="font-semibold text-slate-500">DOI</p>
                    <p className="mt-0.5 font-mono text-slate-700">{selectedPaper.doi}</p>
                  </div>
                ) : null}
                <div>
                  <p className="font-semibold text-slate-500">Search & Processing Status</p>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <StatusBadge
                      tone={
                        selectedPaper.processingStatus === 'indexed'
                          ? 'emerald'
                          : selectedPaper.processingStatus === 'scanned_no_text'
                            ? 'amber'
                            : selectedPaper.processingStatus === 'failed'
                              ? 'rose'
                              : 'neutral'
                      }
                    >
                      {selectedPaper.processingStatus === 'indexed'
                        ? 'Search Ready'
                        : selectedPaper.processingStatus === 'scanned_no_text'
                          ? 'Scanned PDF'
                          : selectedPaper.processingStatus === 'failed'
                            ? 'Indexing Issue'
                            : 'Pending'}
                    </StatusBadge>
                    {selectedPaper.pageCount > 0 ? (
                      <span className="text-slate-600">{selectedPaper.pageCount} pages</span>
                    ) : null}
                  </div>
                  {selectedPaper.processingMessage ? (
                    <p className="mt-1 text-slate-600">{selectedPaper.processingMessage}</p>
                  ) : null}
                  {selectedPaper.fileName &&
                  selectedPaper.fileName !== 'No PDF attached' &&
                  (selectedPaper.processingStatus === 'failed' ||
                    selectedPaper.processingStatus === 'pending') ? (
                    <button
                      type="button"
                      onClick={() => handleReindex(selectedPaper.id)}
                      disabled={reindexingId === selectedPaper.id}
                      className="mt-2 inline-flex items-center gap-1.5 rounded-lg border border-violet-200 bg-violet-50 px-3 py-1.5 text-xs font-semibold text-violet-700 hover:bg-violet-100 disabled:opacity-60"
                    >
                      <RefreshCw
                        className={`h-3.5 w-3.5 ${
                          reindexingId === selectedPaper.id ? 'animate-spin' : ''
                        }`}
                      />
                      {reindexingId === selectedPaper.id ? 'Processing...' : 'Retry Processing'}
                    </button>
                  ) : null}
                </div>
                {selectedPaper.abstract ? (
                  <div>
                    <p className="font-semibold text-slate-500">Abstract / Notes</p>
                    <p className="mt-1 leading-relaxed whitespace-pre-wrap text-slate-700">
                      {selectedPaper.abstract}
                    </p>
                  </div>
                ) : null}
                <div>
                  <p className="font-semibold text-slate-500">Added</p>
                  <p className="mt-0.5 text-slate-600">
                    {new Date(selectedPaper.uploadedAt).toLocaleString()}
                  </p>
                </div>
              </div>
            </aside>
          ) : null}
        </div>
      )}
    </div>
  );
}
