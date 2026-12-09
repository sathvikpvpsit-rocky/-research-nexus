import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  FileSpreadsheet,
  Sparkles,
  AlertCircle,
  Loader2,
  Copy,
  Check,
  Info,
  BookmarkCheck,
  Download,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import BackendStatusBanner from '../components/common/BackendStatusBanner';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import PromptStrategySelector from '../components/common/PromptStrategySelector';
import { useResearch } from '../context/ResearchContext';
import { downloadExportFile, saveSummaryRequest, summarizePaperRequest } from '../services/apiClient';

const SUMMARY_MODES = [
  { id: 'structured', label: 'Structured 7-Section Academic Summary' },
  { id: 'executive', label: 'Concise Academic Breakdown' },
  { id: 'bullets', label: 'Key Contributions & Findings Focus' },
];

const SUMMARY_SECTION_LABELS = [
  { key: 'research_objective', label: '1. Research Objective' },
  { key: 'problem_statement', label: '2. Problem Statement' },
  { key: 'methodology', label: '3. Methodology' },
  { key: 'important_findings', label: '4. Important Findings' },
  { key: 'conclusion', label: '5. Conclusion' },
  { key: 'limitations', label: '6. Limitations' },
  { key: 'future_research_scope', label: '7. Future Research Scope' },
];

export default function SummarizerPage() {
  const [searchParams] = useSearchParams();
  const { papers, settings, syncWorkspaceFromBackend, touchPaperAccess } = useResearch();

  const [sourceMode, setSourceMode] = useState('custom');
  const [selectedPaperId, setSelectedPaperId] = useState(searchParams.get('paperId') || '');
  const [customText, setCustomText] = useState('');
  const [summaryMode, setSummaryMode] = useState('structured');
  const [promptTechnique, setPromptTechnique] = useState('structured');
  const [promptRole, setPromptRole] = useState('academic_researcher');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [summaryResult, setSummaryResult] = useState(null);
  const [copied, setCopied] = useState(false);
  const [savedWorkspace, setSavedWorkspace] = useState(false);

  useEffect(() => {
    const paramId = searchParams.get('paperId');
    if (paramId) {
      setSelectedPaperId(paramId);
      setSourceMode('library');
    }
  }, [searchParams]);

  const activePaper = useMemo(
    () => papers.find((p) => String(p.id) === String(selectedPaperId)) || null,
    [papers, selectedPaperId]
  );

  const effectiveText =
    sourceMode === 'custom' ? customText : activePaper?.abstract || '';

  const textStats = useMemo(() => {
    const trimmed = effectiveText.trim();
    if (!trimmed) return { words: 0, chars: 0 };
    return {
      words: trimmed.split(/\s+/).length,
      chars: trimmed.length,
    };
  }, [effectiveText]);

  const libraryPaperMissingText =
    sourceMode === 'library' &&
    activePaper &&
    !activePaper.hasExtractedText &&
    textStats.chars < 30;

  const handleSummarize = async (e) => {
    e.preventDefault();
    setError('');
    setSummaryResult(null);

    if (sourceMode === 'library' && !activePaper) {
      setError('Please select a paper from your library or paste paper text.');
      return;
    }
    if (sourceMode === 'custom' && !customText.trim()) {
      setError('Please paste paper text or an abstract to summarize.');
      return;
    }

    if (activePaper) {
      touchPaperAccess(activePaper.id);
    }

    setLoading(true);
    const res = await summarizePaperRequest(settings.apiBaseUrl, {
      paper_id: sourceMode === 'library' ? activePaper?.id : null,
      text: sourceMode === 'custom' ? customText : '',
      mode: summaryMode,
      prompt_technique: promptTechnique,
      prompt_role: promptRole,
    });
    setLoading(false);

    if (!res.ok) {
      setError(res.error || 'This feature is temporarily unavailable. Please try again.');
      return;
    }

    setSummaryResult(res.data);
    setSavedWorkspace(false);
    syncWorkspaceFromBackend();
  };

  const handleSaveToWorkspace = async () => {
    if (!summaryResult?.summary) return;
    const res = await saveSummaryRequest(settings.apiBaseUrl, {
      paper_id: sourceMode === 'library' && activePaper ? activePaper.id : null,
      paper_title: summaryResult.paper_title || activePaper?.title || 'Extracted Text Excerpt',
      summary_mode: summaryMode,
      summary_markdown: summaryResult.summary,
      sections: summaryResult.sections || {},
      text_source: summaryResult.text_source || 'extracted_text',
    });
    if (res.ok) {
      setSavedWorkspace(true);
      syncWorkspaceFromBackend();
    }
  };

  const handleExportSummary = async (format) => {
    if (!summaryResult?.summary) return;
    await downloadExportFile(settings.apiBaseUrl, {
      item_type: 'summary',
      format,
      title: `Summary: ${summaryResult.paper_title || activePaper?.title || 'Research Excerpt'}`,
      paper_title: summaryResult.paper_title || activePaper?.title || '',
      content: summaryResult.summary,
      source_info: `Mode: ${summaryMode} | Source: ${summaryResult.text_source || 'extracted_text'}`,
    });
  };

  const handleCopy = async () => {
    if (!summaryResult?.summary) return;
    try {
      await navigator.clipboard.writeText(summaryResult.summary);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard errors
    }
  };

  return (
    <div>
      <PageHeader
        title="Paper Summarizer"
        description="Generate structured 7-part academic summaries from paper text or saved abstracts."
        badge="Structured Summary"
      />

      <BackendStatusBanner requireAi />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Input Panel */}
        <form
          onSubmit={handleSummarize}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs"
        >
          <div className="flex gap-2 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setSourceMode('custom')}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                sourceMode === 'custom'
                  ? 'bg-white text-[#0B1528] shadow-xs'
                  : 'text-slate-600 hover:text-[#0B1528]'
              }`}
            >
              Paste Paper Text
            </button>
            <button
              type="button"
              onClick={() => setSourceMode('library')}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                sourceMode === 'library'
                  ? 'bg-white text-[#0B1528] shadow-xs'
                  : 'text-slate-600 hover:text-[#0B1528]'
              }`}
            >
              From My Library
            </button>
          </div>

          {sourceMode === 'library' ? (
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Select Library Paper
              </label>
              <select
                value={selectedPaperId}
                onChange={(e) => setSelectedPaperId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-800 focus:border-violet-500 focus:outline-none"
              >
                <option value="">-- Choose a paper ({papers.length} available) --</option>
                {papers.map((paper) => (
                  <option key={paper.id} value={paper.id}>
                    {paper.title} ({paper.fileType})
                  </option>
                ))}
              </select>

              {activePaper ? (
                <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
                  <p className="font-semibold text-[#0B1528]">{activePaper.title}</p>
                  <p className="mt-0.5">
                    {activePaper.authors}
                    {activePaper.year ? ` · ${activePaper.year}` : ''} · {activePaper.fileName}
                  </p>
                  <p className="mt-1.5 text-slate-500">
                    {activePaper.hasExtractedText
                      ? `Full extracted PDF text ready (${activePaper.pageCount} pages)`
                      : `Saved abstract: ${textStats.words} words (${textStats.chars} characters)`}
                  </p>
                </div>
              ) : null}

              {libraryPaperMissingText ? (
                <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                  <span>
                    This paper does not have a saved abstract or extracted text yet. Switch to{' '}
                    <strong>Paste Paper Text</strong> to summarize an excerpt.
                  </span>
                </div>
              ) : null}
            </div>
          ) : (
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Paper Text or Abstract
              </label>
              <textarea
                rows={9}
                value={customText}
                onChange={(e) => setCustomText(e.target.value)}
                placeholder="Paste the paper abstract, methodology, or findings you want to summarize..."
                className="w-full rounded-xl border border-slate-200 p-3 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
              />
              <p className="mt-1 text-xs text-slate-500">
                Input size: {textStats.words} words ({textStats.chars} characters)
              </p>
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Summary Structure
            </label>
            <select
              value={summaryMode}
              onChange={(e) => setSummaryMode(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-800 focus:border-violet-500 focus:outline-none"
            >
              {SUMMARY_MODES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          </div>

          <PromptStrategySelector
            technique={promptTechnique}
            onTechniqueChange={setPromptTechnique}
            role={promptRole}
            onRoleChange={setPromptRole}
            compact
          />

          <button
            type="submit"
            disabled={loading || libraryPaperMissingText}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-60"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Summarizing Paper...
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                Generate Summary
              </>
            )}
          </button>
        </form>

        {/* Output Panel */}
        <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FileSpreadsheet className="h-5 w-5 text-violet-600" />
              <h2 className="text-base font-bold text-[#0B1528]">Structured Summary</h2>
            </div>

            {summaryResult ? (
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() => handleExportSummary('pdf')}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" />
                  PDF
                </button>
                <button
                  type="button"
                  onClick={() => handleExportSummary('txt')}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Download className="h-3.5 w-3.5" />
                  TXT
                </button>
                <button
                  type="button"
                  onClick={handleSaveToWorkspace}
                  disabled={savedWorkspace}
                  className="inline-flex items-center gap-1 rounded-lg border border-violet-200 bg-violet-50 px-2.5 py-1 text-xs font-semibold text-violet-700 hover:bg-violet-100 disabled:opacity-60"
                >
                  <BookmarkCheck className="h-3.5 w-3.5" />
                  {savedWorkspace ? 'Saved to Workspace' : 'Save to Workspace'}
                </button>
                <button
                  type="button"
                  onClick={handleCopy}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? 'Copied' : 'Copy'}
                </button>
              </div>
            ) : null}
          </div>

          {error ? (
            <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <div>
                <p className="font-semibold">Unable to Summarize</p>
                <p className="mt-1 text-xs text-amber-900">{error}</p>
              </div>
            </div>
          ) : summaryResult?.sections ? (
            <div className="space-y-3 overflow-y-auto">
              {SUMMARY_SECTION_LABELS.map((item) => (
                <div
                  key={item.key}
                  className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5"
                >
                  <h3 className="text-xs font-bold tracking-wide text-[#0B1528] uppercase">
                    {item.label}
                  </h3>
                  <MarkdownRenderer
                    content={summaryResult.sections[item.key]}
                    compact
                    className="mt-1.5"
                  />
                </div>
              ))}
            </div>
          ) : (
            <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center">
              <p className="text-sm font-medium text-slate-700">No summary generated yet</p>
              <p className="mt-1 max-w-sm text-xs text-slate-500">
                Paste paper text or choose a paper with a saved abstract, then click Generate
                Summary to view the structured breakdown.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
