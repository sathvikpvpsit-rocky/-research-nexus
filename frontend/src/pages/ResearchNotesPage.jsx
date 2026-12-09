import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  NotebookPen,
  Search,
  Plus,
  Pencil,
  Trash2,
  Download,
  Loader2,
  AlertCircle,
  FileText,
  X,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import EmptyState from '../components/common/EmptyState';
import StatusBadge from '../components/common/StatusBadge';
import { useResearch } from '../context/ResearchContext';
import {
  createNoteRequest,
  deleteNoteRequest,
  downloadExportFile,
  fetchNotes,
  updateNoteRequest,
} from '../services/apiClient';

export default function ResearchNotesPage() {
  const { papers, settings, syncWorkspaceFromBackend } = useResearch();

  const [notes, setNotes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [exportMsg, setExportMsg] = useState('');

  const [search, setSearch] = useState('');
  const [topicFilter, setTopicFilter] = useState('all');
  const [paperFilter, setPaperFilter] = useState('');

  const [editingId, setEditingId] = useState(null);
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState('');
  const [tags, setTags] = useState('');
  const [paperId, setPaperId] = useState('');
  const [content, setContent] = useState('');
  const [saving, setSaving] = useState(false);

  const loadNotes = useCallback(
    async (queryOverride = search) => {
      setLoading(true);
      setError('');
      const res = await fetchNotes(settings.apiBaseUrl, {
        q: queryOverride.trim(),
        topic: topicFilter,
        paperId: paperFilter,
      });
      setLoading(false);
      if (!res.ok) {
        setError(res.error || 'Unable to load research notes.');
        return;
      }
      setNotes(Array.isArray(res.data?.notes) ? res.data.notes : []);
    },
    [settings.apiBaseUrl, topicFilter, paperFilter, search]
  );

  useEffect(() => {
    loadNotes(search);
  }, [settings.apiBaseUrl, topicFilter, paperFilter]); // eslint-disable-line react-hooks/exhaustive-deps

  const availableTopics = useMemo(() => {
    const set = new Set();
    notes.forEach((n) => {
      if (n.topic) set.add(n.topic);
    });
    return Array.from(set);
  }, [notes]);

  const resetForm = () => {
    setEditingId(null);
    setTitle('');
    setTopic('');
    setTags('');
    setPaperId('');
    setContent('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!title.trim() || !content.trim()) {
      setError('Enter both a note title and note content.');
      return;
    }

    const payload = {
      title: title.trim(),
      content: content.trim(),
      topic: topic.trim(),
      tags: tags.trim(),
      paper_id: paperId ? Number(paperId) : null,
    };

    setSaving(true);
    const res = editingId
      ? await updateNoteRequest(settings.apiBaseUrl, editingId, payload)
      : await createNoteRequest(settings.apiBaseUrl, payload);
    setSaving(false);

    if (!res.ok) {
      setError(res.error || 'Unable to save note.');
      return;
    }

    resetForm();
    await loadNotes();
    syncWorkspaceFromBackend();
  };

  const startEdit = (note) => {
    setEditingId(note.id);
    setTitle(note.title);
    setTopic(note.topic || '');
    setTags(note.tags || '');
    setPaperId(note.paper_id ? String(note.paper_id) : '');
    setContent(note.content);
  };

  const handleDelete = async (id) => {
    const res = await deleteNoteRequest(settings.apiBaseUrl, id);
    if (res.ok) {
      if (editingId === id) resetForm();
      await loadNotes();
      syncWorkspaceFromBackend();
    }
  };

  const handleExport = async (note, format) => {
    setExportMsg('');
    const res = await downloadExportFile(settings.apiBaseUrl, {
      item_type: 'note',
      item_id: note.id,
      format,
    });
    if (!res.ok) {
      setError(res.error || 'Export failed.');
    } else {
      setExportMsg(`Exported "${res.filename}"`);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Research Notes & Exports"
        description="Write structured research notes, link them to uploaded papers, organize by topic, and export clean PDF or TXT documents."
        badge={`${notes.length} ${notes.length === 1 ? 'Note' : 'Notes'}`}
      />

      {error ? (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <span>{error}</span>
        </div>
      ) : null}

      {exportMsg ? (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-900">
          {exportMsg}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Create / Edit Note Form */}
        <form
          onSubmit={handleSubmit}
          className="space-y-3.5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-5"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-[#0B1528]">
              {editingId ? 'Edit Research Note' : 'New Research Note'}
            </h2>
            {editingId ? (
              <button
                type="button"
                onClick={resetForm}
                className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-slate-800"
              >
                <X className="h-3.5 w-3.5" />
                Cancel
              </button>
            ) : null}
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">Note Title</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Chunking Ablation Observations"
              className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Topic</label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g., RAG Grounding"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-violet-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Tags (comma-separated)
              </label>
              <input
                type="text"
                value={tags}
                onChange={(e) => setTags(e.target.value)}
                placeholder="recall, latency"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-violet-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Attach to Library Paper (Optional)
            </label>
            <select
              value={paperId}
              onChange={(e) => setPaperId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800 focus:border-violet-500 focus:outline-none"
            >
              <option value="">General Research Note (Unattached)</option>
              {papers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Note Content
            </label>
            <textarea
              rows={7}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Write your literature observations, hypotheses, equations, or review notes..."
              className="w-full rounded-xl border border-slate-200 p-3 text-sm focus:border-violet-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-60"
          >
            {saving ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Plus className="h-4 w-4" />
            )}
            {editingId ? 'Save Changes' : 'Save Research Note'}
          </button>
        </form>

        {/* Search & Notes List */}
        <div className="space-y-4 lg:col-span-7">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadNotes();
            }}
            className="flex flex-wrap gap-2.5 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs"
          >
            <div className="relative flex-1 min-w-[200px]">
              <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search notes by title, content, topic, or tags..."
                className="w-full rounded-xl border border-slate-200 py-2 pr-3 pl-9 text-xs focus:border-violet-500 focus:outline-none"
              />
            </div>
            <select
              value={topicFilter}
              onChange={(e) => setTopicFilter(e.target.value)}
              aria-label="Filter notes by topic"
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700"
            >
              <option value="all">All Topics</option>
              {availableTopics.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
            <select
              value={paperFilter}
              onChange={(e) => setPaperFilter(e.target.value)}
              aria-label="Filter notes by paper"
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700"
            >
              <option value="">All Papers</option>
              {papers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="rounded-xl bg-[#0B1528] px-4 py-2 text-xs font-semibold text-white hover:bg-[#13213c]"
            >
              Filter
            </button>
          </form>

          {loading ? (
            <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white py-12 text-sm text-slate-500">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
              Loading notes...
            </div>
          ) : notes.length === 0 ? (
            <EmptyState
              icon={NotebookPen}
              title="No research notes found"
              description="Create your first note on the left or adjust your topic/paper search filter."
            />
          ) : (
            <div className="space-y-3">
              {notes.map((note) => (
                <article
                  key={note.id}
                  className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-bold text-[#0B1528]">{note.title}</h3>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {note.topic ? <StatusBadge tone="violet">{note.topic}</StatusBadge> : null}
                        {note.paper_title ? (
                          <StatusBadge tone="emerald">
                            <FileText className="mr-1 inline h-3 w-3" />
                            {note.paper_title}
                          </StatusBadge>
                        ) : null}
                        {note.tags ? <StatusBadge tone="slate">{note.tags}</StatusBadge> : null}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => handleExport(note, 'pdf')}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Download className="h-3 w-3" />
                        PDF
                      </button>
                      <button
                        type="button"
                        onClick={() => handleExport(note, 'txt')}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Download className="h-3 w-3" />
                        TXT
                      </button>
                      <button
                        type="button"
                        onClick={() => startEdit(note)}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-[#0B1528]"
                        aria-label="Edit note"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(note.id)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        aria-label="Delete note"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  <p className="mt-3 whitespace-pre-wrap text-xs leading-relaxed text-slate-700">
                    {note.content}
                  </p>
                </article>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
