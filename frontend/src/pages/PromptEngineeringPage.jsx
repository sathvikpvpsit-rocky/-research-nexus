import { useEffect, useState } from 'react';
import {
  Wand2,
  UserCheck,
  Sparkles,
  Loader2,
  AlertCircle,
  CheckCircle2,
  Code2,
} from 'lucide-react';
import PageHeader from '../components/common/PageHeader';
import StatusBadge from '../components/common/StatusBadge';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import { useResearch } from '../context/ResearchContext';
import { fetchPromptCatalog, queryResearchAssistant } from '../services/apiClient';

export default function PromptEngineeringPage() {
  const { papers, settings, syncWorkspaceFromBackend } = useResearch();

  const [catalog, setCatalog] = useState({ techniques: [], roles: [], task_defaults: {} });
  const [catalogLoading, setCatalogLoading] = useState(true);

  const [selectedTechnique, setSelectedTechnique] = useState('role_based');
  const [selectedRole, setSelectedRole] = useState('scientific_reviewer');
  const [selectedPaperId, setSelectedPaperId] = useState('');
  const [testPrompt, setTestPrompt] = useState(
    'What are the key methodological trade-offs between overlapping chunk retrieval and fixed-size chunking?'
  );
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState('');
  const [runResult, setRunResult] = useState(null);

  useEffect(() => {
    let active = true;
    const loadCatalog = async () => {
      setCatalogLoading(true);
      const res = await fetchPromptCatalog(settings.apiBaseUrl);
      if (active && res.ok && res.data) {
        setCatalog(res.data);
      }
      if (active) setCatalogLoading(false);
    };
    loadCatalog();
    return () => {
      active = false;
    };
  }, [settings.apiBaseUrl]);

  const handleRunDemo = async (e) => {
    e.preventDefault();
    const cleaned = testPrompt.trim();
    if (!cleaned || running) return;

    setRunError('');
    setRunning(true);
    const res = await queryResearchAssistant(settings.apiBaseUrl, {
      message: cleaned,
      paper_id: selectedPaperId ? Number(selectedPaperId) : null,
      use_rag: selectedTechnique === 'contextual' || Boolean(selectedPaperId),
      prompt_technique: selectedTechnique,
      prompt_role: selectedRole,
    });
    setRunning(false);

    if (!res.ok) {
      setRunError(res.error || 'Unable to execute prompt strategy demonstration right now.');
      return;
    }

    setRunResult(res.data);
    syncWorkspaceFromBackend();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Prompt Engineering Studio"
        description="Explore the five reusable prompting techniques powering Research Nexus and test how strategy selection shapes scholarly AI output."
        badge="5 Prompt Techniques"
      />

      {/* Five Prompt Techniques Cards */}
      {catalogLoading ? (
        <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white py-12 text-sm text-slate-500">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-600" />
          Loading prompt catalog...
        </div>
      ) : (
        <section className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {(catalog.techniques || []).map((tech, idx) => {
            const active = selectedTechnique === tech.id;
            return (
              <article
                key={tech.id}
                className={`flex flex-col justify-between rounded-2xl border p-5 shadow-xs transition ${
                  active
                    ? 'border-violet-400 bg-violet-50/40'
                    : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="inline-flex h-6 w-6 items-center justify-center rounded-lg bg-[#0B1528] text-xs font-bold text-violet-300">
                      {idx + 1}
                    </span>
                    <StatusBadge tone={active ? 'violet' : 'slate'}>
                      {tech.short_label}
                    </StatusBadge>
                  </div>
                  <h2 className="mt-3 text-sm font-bold text-[#0B1528]">{tech.name}</h2>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{tech.purpose}</p>
                  <p className="mt-2 text-[11px] font-medium text-slate-500">
                    <strong className="text-slate-700">Best for:</strong> {tech.when_to_use}
                  </p>
                </div>

                <div className="mt-4 space-y-2.5 border-t border-slate-100 pt-3">
                  <div className="rounded-xl bg-slate-900 p-2.5 text-[11px] leading-relaxed text-slate-200">
                    <div className="mb-1 flex items-center gap-1 text-[10px] font-semibold tracking-wide text-violet-300 uppercase">
                      <Code2 className="h-3 w-3" />
                      Template Pattern
                    </div>
                    <pre className="whitespace-pre-wrap font-mono">{tech.example_template}</pre>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedTechnique(tech.id)}
                    className={`w-full rounded-xl py-2 text-xs font-semibold transition ${
                      active
                        ? 'bg-violet-600 text-white'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    {active ? 'Selected in Live Tester' : `Select ${tech.short_label}`}
                  </button>
                </div>
              </article>
            );
          })}
        </section>
      )}

      {/* Academic Roles Reference */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-3 flex items-center gap-2">
          <UserCheck className="h-4 w-4 text-violet-600" />
          <h2 className="text-sm font-bold text-[#0B1528]">
            Configured Academic Role Personas (Role-Based Prompting)
          </h2>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {(catalog.roles || []).map((role) => (
            <button
              key={role.id}
              type="button"
              onClick={() => {
                setSelectedTechnique('role_based');
                setSelectedRole(role.id);
              }}
              className={`rounded-xl border p-3.5 text-left transition ${
                selectedRole === role.id && selectedTechnique === 'role_based'
                  ? 'border-violet-400 bg-violet-50/50'
                  : 'border-slate-200 bg-slate-50/50 hover:border-slate-300'
              }`}
            >
              <p className="text-xs font-bold text-[#0B1528]">{role.label}</p>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-600">
                {role.description}
              </p>
            </button>
          ))}
        </div>
      </section>

      {/* Interactive Live Prompt Tester */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Wand2 className="h-4 w-4 text-violet-600" />
            <h2 className="text-base font-bold text-[#0B1528]">
              Live Prompt Strategy Comparison Runner
            </h2>
          </div>
          <StatusBadge tone="violet">Live Academic AI Execution</StatusBadge>
        </div>

        <form onSubmit={handleRunDemo} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Active Technique
              </label>
              <select
                value={selectedTechnique}
                onChange={(e) => setSelectedTechnique(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 focus:border-violet-500 focus:outline-none"
              >
                {(catalog.techniques || []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Academic Role
              </label>
              <select
                value={selectedRole}
                onChange={(e) => setSelectedRole(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 focus:border-violet-500 focus:outline-none"
              >
                {(catalog.roles || []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Optional Library Paper Context
              </label>
              <select
                value={selectedPaperId}
                onChange={(e) => setSelectedPaperId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-800 focus:border-violet-500 focus:outline-none"
              >
                <option value="">Automatic / General Research Context</option>
                {papers.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row">
            <input
              type="text"
              value={testPrompt}
              onChange={(e) => setTestPrompt(e.target.value)}
              placeholder="Enter an academic research question to test the selected prompt technique..."
              className="flex-1 rounded-xl border border-slate-200 px-4 py-2.5 text-sm text-slate-900 focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
            />
            <button
              type="submit"
              disabled={!testPrompt.trim() || running}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-50"
            >
              {running ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              {running ? 'Running Prompt...' : 'Run Prompt Technique'}
            </button>
          </div>
        </form>

        {runError ? (
          <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <span>{runError}</span>
          </div>
        ) : null}

        {runResult ? (
          <div className="mt-5 rounded-2xl border border-slate-200 bg-slate-50/70 p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span className="text-xs font-bold text-[#0B1528]">
                  Generated Response Output
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {runResult.prompt_metadata ? (
                  <>
                    <StatusBadge tone="violet">
                      {runResult.prompt_metadata.technique_label}
                    </StatusBadge>
                    <StatusBadge tone="slate">
                      Role: {runResult.prompt_metadata.role_label}
                    </StatusBadge>
                  </>
                ) : null}
                {runResult.grounded ? (
                  <StatusBadge tone="emerald">Source Grounded</StatusBadge>
                ) : null}
              </div>
            </div>
            <MarkdownRenderer content={runResult.answer} />
          </div>
        ) : null}
      </section>
    </div>
  );
}
