import { useCallback, useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import {
  BarChart3,
  Sparkles,
  AlertCircle,
  Loader2,
  Trash2,
  Info,
  Layers,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import StatusBadge from '../components/common/StatusBadge';
import EmptyState from '../components/common/EmptyState';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import PromptStrategySelector from '../components/common/PromptStrategySelector';
import { useResearch } from '../context/ResearchContext';
import {
  createEvaluationRequest,
  deleteEvaluationRequest,
  fetchEvaluations,
  runAndEvaluateRagRequest,
} from '../services/apiClient';

const METRIC_LABELS = [
  { key: 'answer_relevance', label: 'Answer Relevance' },
  { key: 'answer_correctness', label: 'Answer Correctness' },
  { key: 'context_relevance', label: 'Context Relevance' },
  { key: 'faithfulness', label: 'Faithfulness' },
  { key: 'retrieval_quality', label: 'Retrieval Quality' },
  { key: 'source_support', label: 'Source Support' },
];

function scoreTone(score) {
  if (score >= 0.75) return 'emerald';
  if (score >= 0.45) return 'violet';
  return 'amber';
}

function scoreBarColor(score) {
  if (score >= 0.75) return 'bg-emerald-500';
  if (score >= 0.45) return 'bg-violet-600';
  return 'bg-amber-500';
}

export default function EvaluationPage() {
  const location = useLocation();
  const { papers, settings, syncWorkspaceFromBackend } = useResearch();

  const incomingState = location.state || {};
  const [mode, setMode] = useState(incomingState.answer ? 'custom' : 'live_rag');
  const [question, setQuestion] = useState(incomingState.question || '');
  const [answer, setAnswer] = useState(incomingState.answer || '');
  const [referenceAnswer, setReferenceAnswer] = useState('');
  const [contextsText, setContextsText] = useState(
    Array.isArray(incomingState.contexts)
      ? incomingState.contexts
          .map((c) => `${c.title || 'Source'}${c.page_number ? ` (p. ${c.page_number})` : ''}: ${c.snippet || ''}`)
          .join('\n\n')
      : ''
  );
  const [paperId, setPaperId] = useState('');
  const [promptTechnique, setPromptTechnique] = useState(
    incomingState.promptTechnique || 'contextual'
  );
  const [promptRole, setPromptRole] = useState('research_assistant');
  const [autoRetrieve, setAutoRetrieve] = useState(true);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [activeEval, setActiveEval] = useState(null);

  const [history, setHistory] = useState([]);
  const [metricsInfo, setMetricsInfo] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(true);

  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    const res = await fetchEvaluations(settings.apiBaseUrl, 50);
    setLoadingHistory(false);
    if (res.ok && res.data) {
      const list = Array.isArray(res.data.evaluations) ? res.data.evaluations : [];
      setHistory(list);
      setMetricsInfo(Array.isArray(res.data.metrics) ? res.data.metrics : []);
      if (list.length > 0) {
        setActiveEval((prev) => prev || list[0]);
      }
    }
  }, [settings.apiBaseUrl]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const handleEvaluate = async (e) => {
    e.preventDefault();
    setError('');
    if (!question.trim()) {
      setError('Enter a research question to evaluate.');
      return;
    }

    setSubmitting(true);
    let res;
    if (mode === 'live_rag') {
      res = await runAndEvaluateRagRequest(settings.apiBaseUrl, {
        question: question.trim(),
        reference_answer: referenceAnswer.trim(),
        paper_id: paperId ? Number(paperId) : null,
        prompt_technique: promptTechnique,
        prompt_role: promptRole,
      });
    } else {
      if (!answer.trim()) {
        setSubmitting(false);
        setError('Provide the AI answer text to evaluate.');
        return;
      }
      const parsedContexts = contextsText
        .split(/\n{2,}/)
        .map((chunk) => chunk.trim())
        .filter(Boolean);
      res = await createEvaluationRequest(settings.apiBaseUrl, {
        question: question.trim(),
        answer: answer.trim(),
        contexts: parsedContexts,
        reference_answer: referenceAnswer.trim(),
        paper_id: paperId ? Number(paperId) : null,
        prompt_technique: promptTechnique,
        auto_retrieve: autoRetrieve && parsedContexts.length === 0,
      });
    }
    setSubmitting(false);

    if (!res.ok) {
      setError(res.error || 'Unable to evaluate response right now.');
      return;
    }

    const created = res.data?.evaluation;
    if (created) {
      setActiveEval(created);
      setHistory((prev) => [created, ...prev]);
    }
    syncWorkspaceFromBackend();
  };

  const handleDelete = async (id) => {
    const res = await deleteEvaluationRequest(settings.apiBaseUrl, id);
    if (res.ok) {
      setHistory((prev) => prev.filter((item) => item.id !== id));
      if (activeEval?.id === id) {
        setActiveEval(null);
      }
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI & RAG Quality Evaluation"
        description="Measure real answer relevance, correctness, context alignment, faithfulness, retrieval quality, and citation support."
        badge="6 RAG Metrics"
      />

      {/* Metric Explanations */}
      {metricsInfo.length > 0 ? (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-3 flex items-center gap-2">
            <Info className="h-4 w-4 text-violet-600" />
            <h2 className="text-sm font-bold text-[#0B1528]">
              Evaluation Metric Definitions
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {metricsInfo.map((m) => (
              <div
                key={m.key}
                className="rounded-xl border border-slate-100 bg-slate-50/70 p-3"
              >
                <p className="text-xs font-bold text-[#0B1528]">{m.label}</p>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-600">
                  {m.description}
                </p>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Input Form */}
        <form
          onSubmit={handleEvaluate}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-5"
        >
          <div className="flex gap-2 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setMode('live_rag')}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                mode === 'live_rag'
                  ? 'bg-white text-[#0B1528] shadow-xs'
                  : 'text-slate-600 hover:text-[#0B1528]'
              }`}
            >
              Ask & Evaluate Live RAG
            </button>
            <button
              type="button"
              onClick={() => setMode('custom')}
              className={`flex-1 rounded-lg py-2 text-xs font-semibold transition ${
                mode === 'custom'
                  ? 'bg-white text-[#0B1528] shadow-xs'
                  : 'text-slate-600 hover:text-[#0B1528]'
              }`}
            >
              Evaluate Existing Q&A
            </button>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Research Question
            </label>
            <textarea
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g., What recall improvement did overlapping 900-character chunks achieve?"
              className="w-full rounded-xl border border-slate-200 p-3 text-sm focus:border-violet-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Target Library Paper (Optional)
            </label>
            <select
              value={paperId}
              onChange={(e) => setPaperId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 focus:border-violet-500 focus:outline-none"
            >
              <option value="">All Indexed Library Papers</option>
              {papers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
          </div>

          {mode === 'custom' ? (
            <>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Generated Answer to Evaluate
                </label>
                <textarea
                  rows={4}
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  placeholder="Paste the AI-generated answer here..."
                  className="w-full rounded-xl border border-slate-200 p-3 text-sm focus:border-violet-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Retrieved Context Passages (Optional, separate with blank line)
                </label>
                <textarea
                  rows={3}
                  value={contextsText}
                  onChange={(e) => setContextsText(e.target.value)}
                  placeholder="Leave blank to auto-retrieve from library if checked below, or paste passages..."
                  className="w-full rounded-xl border border-slate-200 p-3 text-xs focus:border-violet-500 focus:outline-none"
                />
                <label className="mt-2 inline-flex items-center gap-2 text-xs text-slate-600">
                  <input
                    type="checkbox"
                    checked={autoRetrieve}
                    onChange={(e) => setAutoRetrieve(e.target.checked)}
                    className="rounded border-slate-300 text-violet-600"
                  />
                  Auto-retrieve matching library passages when blank
                </label>
              </div>
            </>
          ) : (
            <PromptStrategySelector
              technique={promptTechnique}
              onTechniqueChange={setPromptTechnique}
              role={promptRole}
              onRoleChange={setPromptRole}
              compact
            />
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Reference / Ground-Truth Answer (Optional)
            </label>
            <textarea
              rows={2}
              value={referenceAnswer}
              onChange={(e) => setReferenceAnswer(e.target.value)}
              placeholder="Optional expected answer for reference correctness scoring..."
              className="w-full rounded-xl border border-slate-200 p-3 text-xs focus:border-violet-500 focus:outline-none"
            />
          </div>

          {error ? (
            <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <span>{error}</span>
            </div>
          ) : null}

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-60"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Evaluating Metrics...
              </>
            ) : (
              <>
                <BarChart3 className="h-4 w-4" />
                {mode === 'live_rag' ? 'Run RAG & Evaluate' : 'Evaluate Answer'}
              </>
            )}
          </button>
        </form>

        {/* Active Scoreboard */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs lg:col-span-7">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-violet-600" />
              <h2 className="text-base font-bold text-[#0B1528]">Evaluation Scorecard</h2>
            </div>
            {activeEval ? (
              <StatusBadge tone={scoreTone(activeEval.scores.overall_score)}>
                Overall: {Math.round(activeEval.scores.overall_score * 100)}%
              </StatusBadge>
            ) : null}
          </div>

          {activeEval ? (
            <div className="space-y-5">
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase">Question</p>
                <p className="mt-1 text-sm font-bold text-[#0B1528]">{activeEval.question}</p>
              </div>

              {/* 6 Metric Bars */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {METRIC_LABELS.map((m) => {
                  const val = activeEval.scores[m.key] ?? 0;
                  const pct = Math.round(val * 100);
                  return (
                    <div
                      key={m.key}
                      className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-[#0B1528]">{m.label}</span>
                        <StatusBadge tone={scoreTone(val)}>{pct}%</StatusBadge>
                      </div>
                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
                        <div
                          className={`h-full rounded-full transition-all ${scoreBarColor(val)}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      {activeEval.explanations?.[m.key] ? (
                        <p className="mt-2 text-[11px] leading-relaxed text-slate-600">
                          {activeEval.explanations[m.key]}
                        </p>
                      ) : null}
                    </div>
                  );
                })}
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-bold text-[#0B1528]">Evaluated Answer</span>
                  <StatusBadge tone="slate">
                    Passages: {activeEval.contexts?.length || 0}
                  </StatusBadge>
                </div>
                <MarkdownRenderer content={activeEval.answer} compact />
              </div>
            </div>
          ) : (
            <EmptyState
              icon={BarChart3}
              title="No evaluation selected yet"
              description="Run a live RAG question or paste an existing question and answer on the left to compute real quality and grounding scores."
            />
          )}
        </div>
      </div>

      {/* Stored Evaluation History */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-violet-600" />
            <h2 className="text-base font-bold text-[#0B1528]">
              Saved Evaluation History ({history.length})
            </h2>
          </div>
        </div>

        {loadingHistory ? (
          <div className="flex items-center justify-center py-8 text-sm text-slate-500">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
            Loading evaluation records...
          </div>
        ) : history.length === 0 ? (
          <p className="text-xs text-slate-500">
            No saved evaluations yet. Evaluated answers are stored automatically for comparison.
          </p>
        ) : (
          <div className="space-y-2.5">
            {history.map((item) => (
              <div
                key={item.id}
                className={`flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3.5 transition ${
                  activeEval?.id === item.id
                    ? 'border-violet-400 bg-violet-50/40'
                    : 'border-slate-200 bg-slate-50/50 hover:border-slate-300'
                }`}
              >
                <button
                  type="button"
                  onClick={() => setActiveEval(item)}
                  className="min-w-0 flex-1 text-left"
                >
                  <p className="truncate text-xs font-bold text-[#0B1528]">{item.question}</p>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Relevance {Math.round(item.scores.answer_relevance * 100)}% · Faithfulness{' '}
                    {Math.round(item.scores.faithfulness * 100)}% · Retrieval{' '}
                    {Math.round(item.scores.retrieval_quality * 100)}% · Source{' '}
                    {Math.round(item.scores.source_support * 100)}%
                  </p>
                </button>
                <div className="flex items-center gap-2">
                  <StatusBadge tone={scoreTone(item.scores.overall_score)}>
                    {Math.round(item.scores.overall_score * 100)}%
                  </StatusBadge>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                    aria-label="Delete evaluation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
