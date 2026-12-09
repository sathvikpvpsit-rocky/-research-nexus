import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Bot,
  Send,
  User,
  AlertTriangle,
  Trash2,
  Loader2,
  Sparkles,
  BookOpen,
  HelpCircle,
  FileText,
  BarChart3,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import BackendStatusBanner from '../components/common/BackendStatusBanner';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import StatusBadge from '../components/common/StatusBadge';
import PromptStrategySelector from '../components/common/PromptStrategySelector';
import { useResearch } from '../context/ResearchContext';
import {
  generateQuestionsRequest,
  literatureAssistantRequest,
  queryResearchAssistant,
} from '../services/apiClient';

const ASSISTANT_MODES = [
  { id: 'chat', label: 'Academic Chat', icon: Bot },
  { id: 'literature', label: 'Literature Assistant', icon: BookOpen },
  { id: 'questions', label: 'Question Generator', icon: HelpCircle },
];

export default function AssistantPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { papers, settings, syncWorkspaceFromBackend } = useResearch();

  const [mode, setMode] = useState('chat');
  const [contextPaperId, setContextPaperId] = useState(searchParams.get('paperId') || '');
  const [literatureTask, setLiteratureTask] = useState('synthesis');
  const [promptTechnique, setPromptTechnique] = useState('contextual');
  const [promptRole, setPromptRole] = useState('research_assistant');
  const [prompt, setPrompt] = useState(searchParams.get('prompt') || '');
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    const incomingPrompt = searchParams.get('prompt');
    const incomingPaper = searchParams.get('paperId');
    if (incomingPrompt) setPrompt(incomingPrompt);
    if (incomingPaper) setContextPaperId(incomingPaper);
  }, [searchParams]);

  const handleSend = async (e) => {
    e.preventDefault();
    const text = prompt.trim();
    if (!text || sending) return;

    const selectedPaper = papers.find((p) => String(p.id) === String(contextPaperId));
    const userMessage = {
      id: `${Date.now()}-user`,
      role: 'user',
      content: text,
      paperTitle: mode === 'chat' ? selectedPaper?.title || null : null,
      timestamp: new Date().toISOString(),
    };

    const historySnapshot = messages
      .filter((m) => m.role === 'user' || m.role === 'assistant')
      .map((m) => ({ role: m.role, content: m.content }));

    setMessages((prev) => [...prev, userMessage]);
    setPrompt('');
    setSending(true);

    let res;
    if (mode === 'chat') {
      res = await queryResearchAssistant(settings.apiBaseUrl, {
        message: text,
        history: historySnapshot,
        paper_id: contextPaperId ? Number(contextPaperId) : null,
        use_rag: true,
        prompt_technique: promptTechnique,
        prompt_role: promptRole,
      });
    } else if (mode === 'literature') {
      res = await literatureAssistantRequest(settings.apiBaseUrl, {
        query: text,
        task_type: literatureTask,
        context_text: selectedPaper?.abstract || '',
      });
    } else {
      res = await generateQuestionsRequest(settings.apiBaseUrl, {
        topic: text,
        count: 5,
        prompt_technique: promptTechnique,
        prompt_role: promptRole,
      });
    }

    setSending(false);

    if (!res.ok) {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-error`,
          role: 'error',
          content: res.error || 'This feature is temporarily unavailable. Please try again.',
          timestamp: new Date().toISOString(),
        },
      ]);
      return;
    }

    let formattedAnswer = '';
    if (mode === 'chat') {
      formattedAnswer = res.data?.answer || '';
    } else if (mode === 'literature') {
      formattedAnswer = res.data?.response || '';
    } else {
      const qs = Array.isArray(res.data?.questions) ? res.data.questions : [];
      formattedAnswer = qs
        .map(
          (item, idx) =>
            `### ${idx + 1}. ${item.question || item}${
              item.rationale ? `\n- **Rationale:** ${item.rationale}` : ''
            }${item.approach ? `\n- **Suggested Approach:** ${item.approach}` : ''}`
        )
        .join('\n\n');
    }

    setMessages((prev) => [
      ...prev,
      {
        id: `${Date.now()}-assistant`,
        role: 'assistant',
        queryText: text,
        promptTechnique,
        content: formattedAnswer || 'No response could be generated. Please try rephrasing.',
        sources: Array.isArray(res.data?.sources) ? res.data.sources : [],
        grounded: Boolean(res.data?.grounded),
        evidenceStatus: res.data?.evidence_status || null,
        timestamp: new Date().toISOString(),
      },
    ]);

    syncWorkspaceFromBackend();
  };

  return (
    <div className="flex flex-col">
      <PageHeader
        title="AI Research Assistant"
        description="Ask academic questions grounded in your uploaded papers, structure literature reviews, and generate focused research questions."
        badge="Academic AI"
        actions={
          messages.length > 0 ? (
            <button
              type="button"
              onClick={() => setMessages([])}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear Conversation
            </button>
          ) : null
        }
      />

      <BackendStatusBanner requireAi />

      {/* Mode Switcher */}
      <div className="mb-4 flex flex-wrap gap-2">
        {ASSISTANT_MODES.map((item) => {
          const Icon = item.icon;
          const active = mode === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setMode(item.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                active
                  ? 'bg-[#0B1528] text-white shadow-xs'
                  : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
            </button>
          );
        })}
      </div>

      {/* Controls Bar */}
      <div className="mb-4 space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        {mode === 'literature' ? (
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Literature Task Focus
            </label>
            <select
              value={literatureTask}
              onChange={(e) => setLiteratureTask(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-violet-500 focus:outline-none"
            >
              <option value="synthesis">Literature Review Structure & Synthesis</option>
              <option value="comparison">Methodology Comparison & Trade-offs</option>
              <option value="gaps">Identify Research Gaps</option>
              <option value="terminology">Explain Technical Terminology</option>
            </select>
          </div>
        ) : (
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Document Context Scope
            </label>
            <select
              value={contextPaperId}
              onChange={(e) => setContextPaperId(e.target.value)}
              disabled={mode === 'questions'}
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800 focus:border-violet-500 focus:outline-none disabled:opacity-60"
            >
              <option value="">All Uploaded Library Papers (Automatic Passage Search)</option>
              {papers.map((paper) => (
                <option key={paper.id} value={paper.id}>
                  {paper.title}
                  {paper.year ? ` (${paper.year})` : ''}
                </option>
              ))}
            </select>
          </div>
        )}

        {mode !== 'literature' ? (
          <PromptStrategySelector
            technique={promptTechnique}
            onTechniqueChange={setPromptTechnique}
            role={promptRole}
            onRoleChange={setPromptRole}
            compact
          />
        ) : null}
      </div>

      {/* Chat Transcript */}
      <div className="flex min-h-[400px] flex-col justify-between rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 ? (
            <div className="flex h-full min-h-[260px] flex-col items-center justify-center text-center">
              <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-violet-50 text-violet-700">
                <Sparkles className="h-6 w-6" />
              </div>
              <h3 className="text-base font-semibold text-[#0B1528]">
                Ready for Source-Grounded Research Queries
              </h3>
              <p className="mt-1 max-w-md text-sm text-slate-500">
                Ask questions about your uploaded PDF papers or broader academic concepts. Matching
                passages and page references are cited automatically when available.
              </p>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                {msg.role !== 'user' ? (
                  <div
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${
                      msg.role === 'error'
                        ? 'bg-amber-100 text-amber-700'
                        : 'bg-[#0B1528] text-violet-300'
                    }`}
                  >
                    {msg.role === 'error' ? (
                      <AlertTriangle className="h-4 w-4" />
                    ) : (
                      <Bot className="h-4 w-4" />
                    )}
                  </div>
                ) : null}

                <div
                  className={`min-w-0 rounded-2xl px-4 py-3 text-sm ${
                    msg.role === 'user'
                      ? 'max-w-2xl bg-[#0B1528] text-white'
                      : msg.role === 'error'
                        ? 'max-w-2xl border border-amber-200 bg-amber-50 text-amber-950'
                        : 'w-full max-w-3xl border border-slate-200 bg-slate-50/90 text-slate-800 sm:px-5 sm:py-4'
                  }`}
                >
                  {msg.paperTitle ? (
                    <p className="mb-1 text-[11px] font-semibold text-violet-300">
                      Reference: {msg.paperTitle}
                    </p>
                  ) : null}
                  {msg.role === 'assistant' ? (
                    <>
                      {msg.evidenceStatus ? (
                        <div className="mb-3 flex flex-wrap items-center gap-2">
                          <StatusBadge tone={msg.grounded ? 'emerald' : 'neutral'}>
                            {msg.grounded
                              ? 'Grounded in your uploaded papers'
                              : msg.evidenceStatus === 'no_relevant_evidence'
                                ? 'General academic explanation (no matching library passages)'
                                : 'General academic explanation'}
                          </StatusBadge>
                        </div>
                      ) : null}

                      <MarkdownRenderer content={msg.content} />

                      {msg.sources?.length > 0 ? (
                        <div className="mt-4 border-t border-slate-200 pt-3">
                          <p className="mb-2 flex items-center gap-1.5 text-xs font-bold text-[#0B1528]">
                            <FileText className="h-3.5 w-3.5 text-violet-600" />
                            Referenced Library Passages ({msg.sources.length})
                          </p>
                          <div className="space-y-2">
                            {msg.sources.map((src, idx) => (
                              <div
                                key={src.chunk_id || idx}
                                className="rounded-xl border border-slate-200 bg-white p-3 text-xs"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-semibold text-[#0B1528]">
                                    {src.title}
                                  </span>
                                  {src.page_number ? (
                                    <StatusBadge tone="violet">
                                      Page {src.page_number}
                                    </StatusBadge>
                                  ) : null}
                                </div>
                                <p className="mt-1.5 line-clamp-3 leading-relaxed text-slate-600">
                                  “{src.snippet}”
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>
                      ) : null}

                      {msg.queryText ? (
                        <div className="mt-3 flex justify-end border-t border-slate-200/80 pt-2.5">
                          <button
                            type="button"
                            onClick={() =>
                              navigate('/evaluation', {
                                state: {
                                  question: msg.queryText,
                                  answer: msg.content,
                                  contexts: msg.sources || [],
                                  promptTechnique: msg.promptTechnique || 'contextual',
                                },
                              })
                            }
                            className="inline-flex items-center gap-1.5 rounded-lg border border-violet-200 bg-white px-3 py-1.5 text-xs font-semibold text-violet-700 hover:bg-violet-50"
                          >
                            <BarChart3 className="h-3.5 w-3.5" />
                            Evaluate Response
                          </button>
                        </div>
                      ) : null}
                    </>
                  ) : (
                    <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                  )}
                </div>

                {msg.role === 'user' ? (
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-700">
                    <User className="h-4 w-4" />
                  </div>
                ) : null}
              </div>
            ))
          )}

          {sending ? (
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#0B1528] text-violet-300">
                <Loader2 className="h-4 w-4 animate-spin" />
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-600">
                Searching papers and generating response...
              </div>
            </div>
          ) : null}
        </div>

        {/* Prompt Input */}
        <form
          onSubmit={handleSend}
          className="flex items-end gap-3 border-t border-slate-200 bg-slate-50/70 p-4"
        >
          <textarea
            rows={2}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={
              mode === 'questions'
                ? 'Enter a research topic to generate 5 structured research questions...'
                : mode === 'literature'
                  ? 'Ask for literature structure, methodology comparisons, or research gaps...'
                  : 'Ask a question about your uploaded papers or academic concepts...'
            }
            className="flex-1 resize-none rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
          />
          <button
            type="submit"
            disabled={!prompt.trim() || sending}
            className="inline-flex h-11 items-center gap-2 rounded-xl bg-violet-600 px-5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-50"
          >
            {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            {sending ? 'Sending...' : 'Send'}
          </button>
        </form>
      </div>
    </div>
  );
}
