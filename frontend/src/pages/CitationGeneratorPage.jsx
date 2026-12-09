import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Quote,
  Copy,
  Check,
  Download,
  BookmarkPlus,
  Trash2,
  AlertCircle,
  Loader2,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import StatusBadge from '../components/common/StatusBadge';
import { useResearch } from '../context/ResearchContext';
import { formatCitations, validateCitationInput } from '../services/citationFormatter';

const EMPTY_FORM = {
  title: '',
  authors: '',
  year: new Date().getFullYear().toString(),
  venue: '',
  volume: '',
  pages: '',
  doi: '',
  url: '',
};

export default function CitationGeneratorPage() {
  const [searchParams] = useSearchParams();
  const {
    papers,
    savedCitations,
    settings,
    dataLoading,
    saveCitation,
    deleteCitation,
  } = useResearch();

  const [form, setForm] = useState(EMPTY_FORM);
  const [selectedPaperId, setSelectedPaperId] = useState(searchParams.get('paperId') || '');
  const [activeTab, setActiveTab] = useState(settings.defaultCitationStyle || 'APA');
  const [errors, setErrors] = useState({});
  const [saveError, setSaveError] = useState('');
  const [saveSuccess, setSaveSuccess] = useState('');
  const [saving, setSaving] = useState(false);
  const [generated, setGenerated] = useState(null);
  const [copiedKey, setCopiedKey] = useState('');

  useEffect(() => {
    const paramId = searchParams.get('paperId');
    if (paramId) {
      setSelectedPaperId(paramId);
      const found = papers.find((p) => String(p.id) === String(paramId));
      if (found) {
        setForm({
          title: found.title || '',
          authors: found.authors || '',
          year: found.year || new Date().getFullYear().toString(),
          venue: found.venue || '',
          volume: '',
          pages: '',
          doi: found.doi || '',
          url: '',
        });
      }
    }
  }, [searchParams, papers]);

  const handleLoadFromPaper = (paperId) => {
    setSelectedPaperId(paperId);
    setErrors({});
    setSaveError('');
    setSaveSuccess('');
    if (!paperId) return;
    const found = papers.find((p) => String(p.id) === String(paperId));
    if (found) {
      setForm({
        title: found.title || '',
        authors: found.authors || '',
        year: found.year || new Date().getFullYear().toString(),
        venue: found.venue || '',
        volume: '',
        pages: '',
        doi: found.doi || '',
        url: '',
      });
    }
  };

  const handleGenerate = (e) => {
    e.preventDefault();
    setSaveError('');
    setSaveSuccess('');
    const validationErrors = validateCitationInput(form);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) return;

    const outputs = formatCitations(form);
    setGenerated({
      metadata: { ...form },
      outputs,
    });
  };

  const handleCopy = async (key, text) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(''), 1800);
    } catch {
      // Ignore clipboard permission errors
    }
  };

  const handleDownloadBib = () => {
    if (!generated?.outputs?.bibtex) return;
    const blob = new Blob([generated.outputs.bibtex], { type: 'text/plain;charset=utf-8' });
    const href = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = href;
    link.download = 'citation.bib';
    link.click();
    URL.revokeObjectURL(href);
  };

  const formatMap = [
    { key: 'APA', field: 'apa', label: 'APA 7th Edition' },
    { key: 'IEEE', field: 'ieee', label: 'IEEE' },
    { key: 'MLA', field: 'mla', label: 'MLA 9th Edition' },
    { key: 'BibTeX', field: 'bibtex', label: 'BibTeX' },
  ];

  const activeFormat = formatMap.find((f) => f.key === activeTab) || formatMap[0];

  const handleSave = async () => {
    if (!generated || saving) return;
    setSaveError('');
    setSaveSuccess('');
    setSaving(true);
    const res = await saveCitation({
      paperId: selectedPaperId ? Number(selectedPaperId) : null,
      citationStyle: activeFormat.key,
      citationText: generated.outputs[activeFormat.field],
    });
    setSaving(false);

    if (!res.ok) {
      setSaveError(res.error || 'This feature is temporarily unavailable. Please try again.');
      return;
    }
    setSaveSuccess(`Saved ${activeFormat.key} citation to your workspace.`);
  };

  const handleDeleteSaved = async (citationId) => {
    setSaveError('');
    const res = await deleteCitation(citationId);
    if (!res.ok) {
      setSaveError(res.error || 'Unable to remove citation. Please try again.');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Citation Generator"
        description="Format APA, IEEE, MLA, and BibTeX citations and save them to your workspace."
        badge="APA · IEEE · MLA · BibTeX"
      />

      {saveError ? (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
          <span>{saveError}</span>
        </div>
      ) : null}

      {saveSuccess ? (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <Check className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>{saveSuccess}</span>
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Metadata Form */}
        <form
          onSubmit={handleGenerate}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
        >
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <h2 className="text-base font-bold text-[#0B1528]">Source Metadata</h2>
            <select
              value={selectedPaperId}
              onChange={(e) => handleLoadFromPaper(e.target.value)}
              aria-label="Prefill from library paper"
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-violet-500 focus:outline-none"
            >
              <option value="">Prefill from Library ({papers.length})</option>
              {papers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Paper Title *
              </label>
              <input
                type="text"
                value={form.title}
                onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
                placeholder="e.g., Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
              {errors.title ? (
                <p className="mt-1 flex items-center gap-1 text-xs text-rose-600">
                  <AlertCircle className="h-3 w-3" /> {errors.title}
                </p>
              ) : null}
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Authors * (comma-separated)
              </label>
              <input
                type="text"
                value={form.authors}
                onChange={(e) => setForm((f) => ({ ...f, authors: e.target.value }))}
                placeholder="e.g., Patrick Lewis, Ethan Perez"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
              {errors.authors ? (
                <p className="mt-1 flex items-center gap-1 text-xs text-rose-600">
                  <AlertCircle className="h-3 w-3" /> {errors.authors}
                </p>
              ) : null}
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Year *</label>
              <input
                type="text"
                value={form.year}
                onChange={(e) => setForm((f) => ({ ...f, year: e.target.value }))}
                placeholder="2020"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
              {errors.year ? (
                <p className="mt-1 flex items-center gap-1 text-xs text-rose-600">
                  <AlertCircle className="h-3 w-3" /> {errors.year}
                </p>
              ) : null}
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Journal / Conference Venue
              </label>
              <input
                type="text"
                value={form.venue}
                onChange={(e) => setForm((f) => ({ ...f, venue: e.target.value }))}
                placeholder="e.g., Advances in Neural Information Processing Systems"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Volume</label>
              <input
                type="text"
                value={form.volume}
                onChange={(e) => setForm((f) => ({ ...f, volume: e.target.value }))}
                placeholder="33"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Pages</label>
              <input
                type="text"
                value={form.pages}
                onChange={(e) => setForm((f) => ({ ...f, pages: e.target.value }))}
                placeholder="9459-9474"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">DOI</label>
              <input
                type="text"
                value={form.doi}
                onChange={(e) => setForm((f) => ({ ...f, doi: e.target.value }))}
                placeholder="10.5555/3495724.3496517"
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">URL</label>
              <input
                type="url"
                value={form.url}
                onChange={(e) => setForm((f) => ({ ...f, url: e.target.value }))}
                placeholder="https://arxiv.org/abs/..."
                className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm focus:border-violet-500 focus:outline-none"
              />
            </div>
          </div>

          <button
            type="submit"
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700"
          >
            <Quote className="h-4 w-4" />
            Generate Citations
          </button>
        </form>

        {/* Output Panel */}
        <div className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div>
            <h2 className="text-base font-bold text-[#0B1528]">Formatted Output</h2>
            <div className="mt-4 flex flex-wrap gap-2">
              {formatMap.map((fmt) => (
                <button
                  key={fmt.key}
                  type="button"
                  onClick={() => setActiveTab(fmt.key)}
                  className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
                    activeTab === fmt.key
                      ? 'bg-[#0B1528] text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {fmt.label}
                </button>
              ))}
            </div>

            {generated ? (
              <div className="mt-5">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <pre
                    className={`whitespace-pre-wrap text-sm leading-relaxed text-slate-800 ${
                      activeFormat.key === 'BibTeX' ? 'font-mono text-xs' : 'font-sans'
                    }`}
                  >
                    {generated.outputs[activeFormat.field]}
                  </pre>
                </div>

                <div className="mt-4 flex flex-wrap gap-2.5">
                  <button
                    type="button"
                    onClick={() =>
                      handleCopy(activeFormat.key, generated.outputs[activeFormat.field])
                    }
                    className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-violet-700"
                  >
                    {copiedKey === activeFormat.key ? (
                      <>
                        <Check className="h-3.5 w-3.5" /> Copied
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5" /> Copy {activeFormat.key}
                      </>
                    )}
                  </button>

                  <button
                    type="button"
                    onClick={handleDownloadBib}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Export .bib
                  </button>

                  <button
                    type="button"
                    onClick={handleSave}
                    disabled={saving}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-violet-200 bg-violet-50 px-4 py-2 text-xs font-semibold text-violet-700 transition hover:bg-violet-100 disabled:opacity-60"
                  >
                    {saving ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Saving...
                      </>
                    ) : (
                      <>
                        <BookmarkPlus className="h-3.5 w-3.5" />
                        Save Citation
                      </>
                    )}
                  </button>
                </div>
              </div>
            ) : (
              <div className="mt-6 rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center">
                <p className="text-sm font-medium text-slate-700">No citation generated yet</p>
                <p className="mt-1 text-xs text-slate-500">
                  Fill in the source metadata or select a paper from your library, then click
                  Generate Citations.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Saved Citations */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-base font-bold text-[#0B1528]">
            Saved Citations ({savedCitations.length})
          </h2>
        </div>

        {dataLoading ? (
          <div className="flex items-center py-6 text-sm text-slate-500">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
            Loading saved citations...
          </div>
        ) : savedCitations.length === 0 ? (
          <p className="text-sm text-slate-500">
            Citations you save will appear here for quick copying into your thesis or report.
          </p>
        ) : (
          <ul className="space-y-3">
            {savedCitations.map((item) => (
              <li
                key={item.id}
                className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 sm:flex-row sm:items-start"
              >
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge tone="violet">{item.citation_style}</StatusBadge>
                    {item.paper_title ? (
                      <span className="text-xs font-semibold text-[#0B1528]">
                        {item.paper_title}
                      </span>
                    ) : null}
                    <span className="text-xs text-slate-400">
                      {new Date(item.created_at).toLocaleString()}
                    </span>
                  </div>
                  <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-700">
                    {item.citation_text}
                  </pre>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleCopy(`saved-${item.id}`, item.citation_text)}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    {copiedKey === `saved-${item.id}` ? 'Copied!' : 'Copy'}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteSaved(item.id)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    title="Delete saved citation"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
