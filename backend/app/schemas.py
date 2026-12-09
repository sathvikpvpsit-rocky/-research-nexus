from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Common & Health Schemas
# ---------------------------------------------------------------------------


class ErrorResponse(BaseModel):
    error: str
    detail: Any = None


class AiHealthInfo(BaseModel):
    provider: str
    configured: bool
    default_model: str | None = None
    allowed_models: list[str] = Field(default_factory=list)


class RagHealthInfo(BaseModel):
    embedding_provider: str | None = None
    embedding_model: str
    embedding_dimension: int | None = None
    collection: str
    total_chunks: int
    stored_dimension: int | None = None


class HealthResponse(BaseModel):
    status: str
    database: str
    service: str
    ai: AiHealthInfo
    rag: RagHealthInfo


class DeleteMessageResponse(BaseModel):
    message: str
    id: int


class MessageOnlyResponse(BaseModel):
    message: str


# ---------------------------------------------------------------------------
# Paper Schemas
# ---------------------------------------------------------------------------


class PaperOut(BaseModel):
    id: int
    title: str
    authors: str
    publication_year: int | None = None
    abstract: str = ''
    journal: str = ''
    doi: str = ''
    file_path: str = ''
    file_size: int = 0
    upload_date: str
    page_count: int = 0
    chunk_count: int = 0
    processing_status: str = 'pending'
    processing_message: str = ''
    has_extracted_text: bool = False
    extracted_text_length: int = 0


class PaperCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, description='Title of the academic paper.')
    authors: str = ''
    publication_year: int | str | None = None
    abstract: str = ''
    journal: str = ''
    doi: str = ''

    @field_validator('title')
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError('Paper title is required.')
        return cleaned


class PaperSingleResponse(BaseModel):
    paper: PaperOut


class PaperListResponse(BaseModel):
    papers: list[PaperOut]
    count: int


# ---------------------------------------------------------------------------
# Dashboard Schemas
# ---------------------------------------------------------------------------


class DashboardStats(BaseModel):
    total_papers: int
    indexed_papers: int
    total_citations: int
    history_count: int
    activities_count: int
    total_storage_kb: int


class ActivityItem(BaseModel):
    id: int
    activity_type: str
    description: str
    created_at: str


class DashboardStatsResponse(BaseModel):
    stats: DashboardStats
    recent_papers: list[PaperOut]
    recent_activities: list[ActivityItem]


# ---------------------------------------------------------------------------
# Citation Schemas
# ---------------------------------------------------------------------------


class CitationCreateRequest(BaseModel):
    paper_id: int | str | None = None
    citation_style: Literal['APA', 'IEEE', 'MLA', 'BibTeX']
    citation_text: str = Field(..., min_length=1)

    @field_validator('citation_text')
    @classmethod
    def citation_text_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError('citation_text is required.')
        return cleaned


class CitationOut(BaseModel):
    id: int
    paper_id: int | None = None
    citation_style: str
    citation_text: str
    created_at: str
    paper_title: str | None = None


class CitationSingleResponse(BaseModel):
    citation: CitationOut


class CitationListResponse(BaseModel):
    citations: list[CitationOut]
    count: int


# ---------------------------------------------------------------------------
# History Schemas
# ---------------------------------------------------------------------------


class HistoryCreateRequest(BaseModel):
    action: str = Field(..., min_length=1)
    description: str = ''

    @field_validator('action')
    @classmethod
    def action_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError('action is required.')
        return cleaned


class HistoryItem(BaseModel):
    id: int
    action: str
    description: str
    created_at: str


class HistoryListResponse(BaseModel):
    history: list[HistoryItem]
    count: int


class HistoryCreateResponse(BaseModel):
    entry: HistoryItem


# ---------------------------------------------------------------------------
# Discovery, Semantic Search & RAG Schemas
# ---------------------------------------------------------------------------


class SemanticChunkMatch(BaseModel):
    chunk_id: str
    paper_id: int | None = None
    title: str
    authors: str = ''
    publication_year: int | None = None
    journal: str = ''
    page_number: int | None = None
    snippet: str
    similarity_score: float


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=50)
    paper_id: int | str | None = None
    year: str = 'all'

    @field_validator('query')
    @classmethod
    def query_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError('query is required.')
        return cleaned


class SemanticSearchResponse(BaseModel):
    results: list[SemanticChunkMatch]
    count: int
    indexed_papers_count: int


class DiscoverResponse(BaseModel):
    query: str
    results: list[SemanticChunkMatch]
    library_matches: list[PaperOut]
    count: int
    indexed_papers_count: int
    semantic_warning: str | None = None


class RecommendRequest(BaseModel):
    query: str = Field(..., min_length=1)
    year: str = 'all'
    sort: str = 'relevance'
    status: str = 'all'
    top_k: int = Field(default=8, ge=1, le=50)
    model: str | None = None

    @field_validator('query')
    @classmethod
    def query_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError('A research topic or question is required for recommendations.')
        return cleaned


class RelatedTopicItem(BaseModel):
    topic: str
    rationale: str = ''


class RecommendedPaperOut(PaperOut):
    relevance_score: float
    matched_passages: int
    matched_pages: list[int] = Field(default_factory=list)
    best_snippet: str = ''
    evidence_type: str


class RecommendResponse(BaseModel):
    query: str
    recommendations: list[RecommendedPaperOut]
    count: int
    related_topics: list[RelatedTopicItem] = Field(default_factory=list)
    indexed_papers_count: int
    semantic_warning: str | None = None
    ai_note: str | None = None


class CompareRequest(BaseModel):
    paper_ids: list[int] = Field(..., min_length=2, max_length=4)
    focus: str = ''
    model: str | None = None


class ComparedPaperSummary(BaseModel):
    id: int
    title: str
    authors: str
    publication_year: int | None = None
    page_count: int = 0
    evidence_basis: str


class ComparisonDimensionRow(BaseModel):
    key: str
    label: str
    values: dict[str, str] = Field(default_factory=dict)


class CompareResponse(BaseModel):
    id: int | None = None
    papers: list[ComparedPaperSummary]
    focus: str
    dimensions: list[ComparisonDimensionRow] = Field(default_factory=list)
    overall_summary: str = ''
    sources: list[SemanticChunkMatch] = Field(default_factory=list)
    comparison: str


class SavedComparisonItem(BaseModel):
    id: int
    paper_ids: list[int] = Field(default_factory=list)
    paper_titles: list[str] = Field(default_factory=list)
    focus: str
    dimensions: list[ComparisonDimensionRow] = Field(default_factory=list)
    overall_summary: str = ''
    comparison: str
    sources: list[SemanticChunkMatch] = Field(default_factory=list)
    created_at: str


class SavedComparisonListResponse(BaseModel):
    comparisons: list[SavedComparisonItem]
    count: int


# ---------------------------------------------------------------------------
# Prompt Engineering Schemas
# ---------------------------------------------------------------------------


class PromptTechniqueInfo(BaseModel):
    id: str
    name: str
    short_label: str
    purpose: str
    when_to_use: str
    example_template: str
    recommended_tasks: list[str] = Field(default_factory=list)


class PromptRoleInfo(BaseModel):
    id: str
    label: str
    description: str
    instruction: str


class PromptCatalogResponse(BaseModel):
    techniques: list[PromptTechniqueInfo]
    roles: list[PromptRoleInfo]
    task_defaults: dict[str, str]


class PromptMetadata(BaseModel):
    technique: str
    technique_label: str
    role: str
    role_label: str


class InsightsRequest(BaseModel):
    query: str = ''
    paper_ids: list[int] | None = None
    year: str = 'all'
    model: str | None = None
    prompt_technique: str | None = None
    prompt_role: str | None = None


class InsightsResponse(BaseModel):
    query: str
    evidence_status: str
    grounded_evidence: list[SemanticChunkMatch] = Field(default_factory=list)
    key_concepts: list[dict[str, Any]] = Field(default_factory=list)
    research_gaps: list[dict[str, Any]] = Field(default_factory=list)
    related_topics: list[dict[str, Any]] = Field(default_factory=list)
    synthesis_markdown: str = ''
    indexed_papers_count: int = 0
    prompt_metadata: PromptMetadata | None = None


# ---------------------------------------------------------------------------
# Generative AI Schemas
# ---------------------------------------------------------------------------


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class AiStatusResponse(BaseModel):
    model: str | None = None
    configured: bool
    available: bool
    allowed_models: list[str] = Field(default_factory=list)


class AiChatRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    message: str | None = None
    prompt: str | None = None
    history: list[dict[str, Any]] | None = None
    model: str | None = None
    paper_id: int | str | None = None
    paperId: int | str | None = None
    use_rag: bool = True
    prompt_technique: str | None = None
    prompt_role: str | None = None

    @model_validator(mode='before')
    @classmethod
    def coerce_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if payload.get('message') is None and payload.get('prompt') is not None:
            payload['message'] = payload.get('prompt')
        if payload.get('paper_id') is None and payload.get('paperId') is not None:
            payload['paper_id'] = payload.get('paperId')
        return payload


class AiChatPaperContext(BaseModel):
    id: int
    title: str
    has_abstract: bool
    processing_status: str
    page_count: int = 0


class AiChatResponse(BaseModel):
    answer: str
    model: str
    usage: TokenUsage | None = None
    paper_context: AiChatPaperContext | None = None
    sources: list[SemanticChunkMatch] = Field(default_factory=list)
    grounded: bool
    evidence_status: str
    prompt_metadata: PromptMetadata | None = None


class AiSummarizeRequest(BaseModel):
    text: str | None = None
    paper_id: int | str | None = None
    paperId: int | str | None = None
    mode: str | None = 'structured'
    model: str | None = None
    prompt_technique: str | None = None
    prompt_role: str | None = None

    @model_validator(mode='before')
    @classmethod
    def coerce_paper_id_alias(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if payload.get('paper_id') is None and payload.get('paperId') is not None:
            payload['paper_id'] = payload.get('paperId')
        return payload


class AiSummarizeResponse(BaseModel):
    sections: dict[str, str]
    summary: str
    text_source: str
    paper_title: str | None = None
    model: str
    usage: TokenUsage | None = None
    prompt_metadata: PromptMetadata | None = None


class AiExploreTopicRequest(BaseModel):
    topic: str | None = None
    focus: str | None = None
    model: str | None = None
    prompt_technique: str | None = None
    prompt_role: str | None = None


class AiExploreTopicResponse(BaseModel):
    topic: str
    topic_overview: str
    key_concepts: list[str]
    research_directions: list[str]
    potential_research_questions: list[str]
    related_keywords: list[str]
    possible_challenges: list[str]
    model: str
    usage: TokenUsage | None = None
    prompt_metadata: PromptMetadata | None = None


class AiGenerateQuestionsRequest(BaseModel):
    topic: str | None = None
    topic_or_text: str | None = None
    text: str | None = None
    level: str | None = 'undergraduate/graduate'
    count: int = 5
    model: str | None = None
    prompt_technique: str | None = None
    prompt_role: str | None = None

    @model_validator(mode='before')
    @classmethod
    def coerce_topic_alias(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if payload.get('topic') is None:
            payload['topic'] = payload.get('topic_or_text') or payload.get('text')
        return payload


class AiGenerateQuestionsResponse(BaseModel):
    topic: str
    questions: list[dict[str, Any]]
    model: str
    usage: TokenUsage | None = None
    prompt_metadata: PromptMetadata | None = None


class AiLiteratureRequest(BaseModel):
    query: str | None = None
    prompt: str | None = None
    task_type: str | None = 'synthesis'
    context_text: str | None = None
    model: str | None = None

    @model_validator(mode='before')
    @classmethod
    def coerce_query_alias(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        payload = dict(data)
        if payload.get('query') is None and payload.get('prompt') is not None:
            payload['query'] = payload.get('prompt')
        return payload


class AiLiteratureResponse(BaseModel):
    response: str
    task_type: str
    model: str
    usage: TokenUsage | None = None


# ---------------------------------------------------------------------------
# AI & RAG Evaluation Schemas
# ---------------------------------------------------------------------------


class EvaluationMetricInfo(BaseModel):
    key: str
    label: str
    description: str


class EvaluationScores(BaseModel):
    answer_relevance: float
    answer_correctness: float
    context_relevance: float
    faithfulness: float
    retrieval_quality: float
    source_support: float
    overall_score: float


class EvaluationOut(BaseModel):
    id: int
    paper_id: int | None = None
    paper_title: str | None = None
    question: str
    answer: str
    reference_answer: str = ''
    contexts: list[dict[str, Any]] = Field(default_factory=list)
    prompt_technique: str = 'contextual'
    scores: EvaluationScores
    explanations: dict[str, str] = Field(default_factory=dict)
    evaluation_mode: str
    created_at: str


class EvaluationCreateRequest(BaseModel):
    question: str = Field(..., min_length=1)
    answer: str = Field(..., min_length=1)
    contexts: list[Any] | None = None
    reference_answer: str = ''
    paper_id: int | None = None
    prompt_technique: str = 'contextual'
    model: str | None = None
    auto_retrieve: bool = False


class EvaluationRunRagRequest(BaseModel):
    question: str = Field(..., min_length=1)
    reference_answer: str = ''
    paper_id: int | None = None
    prompt_technique: str = 'contextual'
    prompt_role: str = 'research_assistant'
    model: str | None = None


class EvaluationSingleResponse(BaseModel):
    evaluation: EvaluationOut


class EvaluationListResponse(BaseModel):
    evaluations: list[EvaluationOut]
    count: int
    metrics: list[EvaluationMetricInfo]


# ---------------------------------------------------------------------------
# Authentication & Session Schemas
# ---------------------------------------------------------------------------


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    institution: str = ''
    created_at: str


class AuthRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2)
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=8)
    institution: str = ''


class AuthLoginRequest(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    expires_at: str
    user: UserOut


class AuthMeResponse(BaseModel):
    user: UserOut


# ---------------------------------------------------------------------------
# Personal Research Workspace Schemas
# ---------------------------------------------------------------------------


class SavedSummaryCreateRequest(BaseModel):
    paper_id: int | None = None
    paper_title: str = 'Extracted Text Excerpt'
    summary_mode: str = 'structured'
    summary_markdown: str = Field(..., min_length=1)
    sections: dict[str, str] = Field(default_factory=dict)
    text_source: str = 'extracted_text'


class SavedSummaryOut(BaseModel):
    id: int
    user_id: int
    paper_id: int | None = None
    paper_title: str
    summary_mode: str
    summary_markdown: str
    sections: dict[str, str] = Field(default_factory=dict)
    text_source: str
    created_at: str


class SavedSummarySingleResponse(BaseModel):
    summary: SavedSummaryOut


class SavedSummaryListResponse(BaseModel):
    summaries: list[SavedSummaryOut]
    count: int


class ResearchFindingCreateRequest(BaseModel):
    paper_id: int | None = None
    title: str = Field(..., min_length=1)
    finding_text: str = Field(..., min_length=1)
    topic: str = ''
    source_reference: str = ''


class ResearchFindingOut(BaseModel):
    id: int
    user_id: int
    paper_id: int | None = None
    paper_title: str | None = None
    title: str
    finding_text: str
    topic: str = ''
    source_reference: str = ''
    created_at: str


class ResearchFindingSingleResponse(BaseModel):
    finding: ResearchFindingOut


class ResearchFindingListResponse(BaseModel):
    findings: list[ResearchFindingOut]
    count: int


class WorkspaceOverviewStats(BaseModel):
    papers: int
    indexed_papers: int
    summaries: int
    findings: int
    citations: int
    comparisons: int
    evaluations: int
    history: int


class WorkspaceOverviewResponse(BaseModel):
    user: UserOut
    counts: WorkspaceOverviewStats
    saved_summaries: list[SavedSummaryOut] = Field(default_factory=list)
    research_findings: list[ResearchFindingOut] = Field(default_factory=list)
    recent_papers: list[PaperOut] = Field(default_factory=list)
    recent_activities: list[ActivityItem] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Research Notes & Export Schemas
# ---------------------------------------------------------------------------


class NoteCreateRequest(BaseModel):
    paper_id: int | None = None
    title: str = Field(..., min_length=1)
    content: str = Field(..., min_length=1)
    topic: str = ''
    tags: str = ''


class NoteUpdateRequest(BaseModel):
    paper_id: int | None = None
    title: str | None = None
    content: str | None = None
    topic: str | None = None
    tags: str | None = None


class NoteOut(BaseModel):
    id: int
    user_id: int
    paper_id: int | None = None
    paper_title: str | None = None
    title: str
    content: str
    topic: str = ''
    tags: str = ''
    created_at: str
    updated_at: str


class NoteSingleResponse(BaseModel):
    note: NoteOut


class NoteListResponse(BaseModel):
    notes: list[NoteOut]
    count: int


class ExportRequest(BaseModel):
    item_type: Literal['summary', 'note', 'finding', 'comparison', 'insight']
    format: Literal['pdf', 'txt'] = 'pdf'
    item_id: int | None = None
    title: str = ''
    content: str = ''
    paper_title: str = ''
    source_info: str = ''


