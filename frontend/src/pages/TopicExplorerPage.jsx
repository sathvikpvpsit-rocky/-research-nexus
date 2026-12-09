import { useMemo, useState } from 'react';
import {
  Network,
  Search,
  AlertCircle,
  BookOpen,
  Loader2,
  Compass,
  HelpCircle,
  Tag,
  AlertTriangle,
  Layers,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import PageHeader from '../components/common/PageHeader';
import BackendStatusBanner from '../components/common/BackendStatusBanner';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import PromptStrategySelector from '../components/common/PromptStrategySelector';
import PaperCard from '../components/papers/PaperCard';
import EmptyState from '../components/common/EmptyState';
import { useResearch } from '../context/ResearchContext';
import { exploreTopicRequest } from '../services/apiClient';

const SUGGESTED_TOPICS = [
  'Retrieval-Augmented Generation',
  'Transformer Architectures',
  'Sentence Embeddings & Vector Search',
  'LLM Hallucination Mitigation',
  'Federated Learning',
];

export default function TopicExplorerPage() {
  const navigate = useNavigate();
  const { papers, settings, syncWorkspaceFromBackend, toggleStarPaper, touchPaperAccess } =
    useResearch();

  const [topic, setTopic] = useState('');
  const [activeTopic, setActiveTopic] = useState('');
  const [promptTechnique, setPromptTechnique] = useState('structured');
  const [promptRole, setPromptRole] = useState('academic_researcher');
  const [loading, setLoading] = useState(false);
  const [apiError, setApiError] = useState('');
  const [topicResult, setTopicResult] = useState(null);

  const matchingLibraryPapers = useMemo(() => {
    const q = (activeTopic || topic).trim().toLowerCase();
    if (!q) return [];
    return papers.filter((p) => {
      const hay = `${p.title} ${p.abstract} ${p.venue}`.toLowerCase();
      return hay.includes(q);
    });
  }, [papers, activeTopic, topic]);

  const runExplore = async (chosenTopic) => {
    const clean = chosenTopic.trim();
    if (!clean || loading) return;
    setTopic(clean);
    setActiveTopic(clean);
    setApiError('');
    setTopicResult(null);

    setLoading(true);
    const res = await exploreTopicRequest(settings.apiBaseUrl, {
      topic: clean,
      prompt_technique: promptTechnique,
      prompt_role: promptRole,
    });
    setLoading(false);

    if (!res.ok) {
      setApiError(res.error || 'This feature is temporarily unavailable. Please try again.');
      return;
    }

    setTopicResult(res.data);
    syncWorkspaceFromBackend();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Topic Explorer"
        description="Explore research domains to uncover key concepts, research directions, open questions, keywords, and challenges."
        badge="Topic Mapping"
      />

      <BackendStatusBanner requireAi />

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runExplore(topic);
          }}
          className="flex flex-col gap-3 sm:flex-row"
        >
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              placeholder="Enter a research topic (e.g., Retrieval-Augmented Generation)..."
              className="w-full rounded-xl border border-slate-200 py-2.5 pr-4 pl-10 text-sm focus:border-violet-500 focus:ring-2 focus:ring-violet-500/20 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={!topic.trim() || loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-violet-700 disabled:opacity-50"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Exploring...
              </>
            ) : (
              <>
                <Network className="h-4 w-4" />
                Explore Topic
              </>
            )}
          </button>
        </form>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-500">Quick topics:</span>
          {SUGGESTED_TOPICS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => runExplore(item)}
              className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 transition hover:border-violet-300 hover:bg-violet-50 hover:text-violet-700"
            >
              {item}
            </button>
          ))}
        </div>

        <div className="mt-4 border-t border-slate-100 pt-4">
          <PromptStrategySelector
            technique={promptTechnique}
            onTechniqueChange={setPromptTechnique}
            role={promptRole}
            onRoleChange={setPromptRole}
            compact
          />
        </div>
      </div>

      {apiError ? (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div>
            <p className="font-semibold">Unable to Explore Topic</p>
            <p className="mt-0.5 text-xs text-amber-900">{apiError}</p>
          </div>
        </div>
      ) : null}

      {topicResult ? (
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <h2 className="mb-3 text-lg font-bold text-[#0B1528]">
              Topic Overview: {topicResult.topic}
            </h2>
            <MarkdownRenderer content={topicResult.topic_overview} />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Layers className="h-4 w-4 text-violet-600" />
                <h3 className="text-sm font-bold text-[#0B1528]">Key Concepts</h3>
              </div>
              <ul className="list-disc space-y-1.5 pl-4 text-sm text-slate-700 marker:text-violet-600">
                {topicResult.key_concepts?.map((item, idx) => (
                  <li key={idx}>
                    <MarkdownRenderer content={item} compact />
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Compass className="h-4 w-4 text-violet-600" />
                <h3 className="text-sm font-bold text-[#0B1528]">Research Directions</h3>
              </div>
              <ul className="list-disc space-y-1.5 pl-4 text-sm text-slate-700 marker:text-violet-600">
                {topicResult.research_directions?.map((item, idx) => (
                  <li key={idx}>
                    <MarkdownRenderer content={item} compact />
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <HelpCircle className="h-4 w-4 text-violet-600" />
                <h3 className="text-sm font-bold text-[#0B1528]">Potential Research Questions</h3>
              </div>
              <ul className="list-disc space-y-1.5 pl-4 text-sm text-slate-700 marker:text-violet-600">
                {topicResult.potential_research_questions?.map((item, idx) => (
                  <li key={idx}>
                    <MarkdownRenderer content={item} compact />
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                <h3 className="text-sm font-bold text-[#0B1528]">Possible Challenges</h3>
              </div>
              <ul className="list-disc space-y-1.5 pl-4 text-sm text-slate-700 marker:text-amber-600">
                {topicResult.possible_challenges?.map((item, idx) => (
                  <li key={idx}>
                    <MarkdownRenderer content={item} compact />
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {topicResult.related_keywords?.length > 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Tag className="h-4 w-4 text-violet-600" />
                <h3 className="text-sm font-bold text-[#0B1528]">Related Keywords</h3>
              </div>
              <div className="flex flex-wrap gap-2">
                {topicResult.related_keywords.map((kw, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => runExplore(kw)}
                    className="rounded-full border border-violet-200 bg-violet-50 px-3 py-1 text-xs font-medium text-violet-700 transition hover:bg-violet-100"
                  >
                    {kw}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

      <section>
        <h2 className="mb-3 text-base font-bold text-[#0B1528]">
          Related Papers in Your Library ({matchingLibraryPapers.length})
        </h2>
        {matchingLibraryPapers.length === 0 ? (
          <EmptyState
            icon={BookOpen}
            title={
              activeTopic
                ? `No uploaded papers match "${activeTopic}"`
                : 'Select or enter a topic above'
            }
            description="Uploaded papers in your library with matching titles, abstracts, or journals appear here automatically."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {matchingLibraryPapers.map((paper) => (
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
  );
}
