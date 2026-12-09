"""
Reusable Prompt Engineering Templates for Research Nexus.

Implements five explicit, selectable prompt engineering techniques:
1. Zero-Shot Prompting
2. Few-Shot Prompting
3. Role-Based Prompting
4. Contextual Prompting
5. Structured Prompting
"""

from typing import Any

TECHNIQUE_IDS = (
    'zero_shot',
    'few_shot',
    'role_based',
    'contextual',
    'structured',
)

ROLE_IDS = (
    'research_assistant',
    'academic_researcher',
    'scientific_reviewer',
    'methodology_expert',
)

PROMPT_ROLES: dict[str, dict[str, str]] = {
    'research_assistant': {
        'id': 'research_assistant',
        'label': 'Research Assistant',
        'description': 'Clear, supportive scholarly explanations bridging theory and practice.',
        'instruction': (
            'Adopt the role of an experienced Academic Research Assistant. Explain concepts '
            'clearly, organize points logically for university researchers, and highlight practical next steps.'
        ),
    },
    'academic_researcher': {
        'id': 'academic_researcher',
        'label': 'Academic Researcher',
        'description': 'Publication-grade analytical rigor emphasizing theoretical framing and synthesis.',
        'instruction': (
            'Adopt the role of a Senior Academic Researcher writing for peer-reviewed literature synthesis. '
            'Use precise scholarly terminology, examine assumptions critically, and synthesize cross-study evidence.'
        ),
    },
    'scientific_reviewer': {
        'id': 'scientific_reviewer',
        'label': 'Scientific Paper Reviewer',
        'description': 'Constructive peer-review lens evaluating validity, baselines, and limitations.',
        'instruction': (
            'Adopt the role of a Rigorous Scientific Paper Reviewer (IEEE/ACM program committee). '
            'Critically evaluate experimental validity, baseline fairness, confounding factors, and stated limitations.'
        ),
    },
    'methodology_expert': {
        'id': 'methodology_expert',
        'label': 'Research Methodology Expert',
        'description': 'Focuses on study design, datasets, evaluation metrics, ablations, and reproducibility.',
        'instruction': (
            'Adopt the role of a Research Methodology & Experimental Design Expert. Focus closely on '
            'architecture choices, dataset construction, evaluation metrics, statistical significance, and reproducibility.'
        ),
    },
}

PROMPT_TECHNIQUES: dict[str, dict[str, Any]] = {
    'zero_shot': {
        'id': 'zero_shot',
        'name': 'Zero-Shot Prompting',
        'short_label': 'Zero-Shot',
        'purpose': (
            'Instructs the model directly with task constraints and integrity rules without supplying '
            'worked examples, minimizing token overhead for straightforward scholarly queries.'
        ),
        'when_to_use': 'Direct conceptual questions, quick definitions, and concise synthesis.',
        'example_template': (
            'System: Answer the academic query directly and concisely without fabricating citations.\n'
            'User: {user_query}'
        ),
        'recommended_tasks': ['assistant', 'topic_explorer', 'questions'],
    },
    'few_shot': {
        'id': 'few_shot',
        'name': 'Few-Shot Prompting',
        'short_label': 'Few-Shot',
        'purpose': (
            'Supplies curated input-output academic exemplars prior to the user query so the model '
            'matches the desired analytical depth, citation discipline, and concise phrasing.'
        ),
        'when_to_use': 'Consistent question formulation, gap critique tone, and domain-aligned framing.',
        'example_template': (
            'Example Q: Compare dense vs sparse retrieval.\n'
            'Example A: Contrast objective, vector/lexical mechanism, latency, and recall trade-offs.\n'
            'Target Task: {user_query}'
        ),
        'recommended_tasks': ['assistant', 'topic_explorer', 'questions', 'research_gaps'],
    },
    'role_based': {
        'id': 'role_based',
        'name': 'Role-Based Prompting',
        'short_label': 'Role-Based',
        'purpose': (
            'Assigns an explicit scholarly persona (Research Assistant, Academic Researcher, '
            'Scientific Paper Reviewer, or Methodology Expert) to tailor depth and evaluation criteria.'
        ),
        'when_to_use': 'Peer-review critiques, methodological audits, or tailored mentor explanations.',
        'example_template': (
            'Persona: {selected_role_instruction}\n'
            'Task: Evaluate or explain {user_query} from this expert perspective.'
        ),
        'recommended_tasks': ['assistant', 'summarizer', 'research_gaps', 'questions'],
    },
    'contextual': {
        'id': 'contextual',
        'name': 'Contextual Prompting',
        'short_label': 'Contextual (RAG)',
        'purpose': (
            'Injects retrieved research-paper passages and metadata alongside explicit grounding rules '
            'so claims stay anchored to verifiable sources with [Title, p. X] citations.'
        ),
        'when_to_use': 'Document Q&A, literature evidence verification, and grounded gap identification.',
        'example_template': (
            'Retrieved Passages:\n[Source 1] Title: "..." | Page: X | Passage: ...\n'
            'Rule: Cite [Title, p. X] only from supplied passages.\n'
            'Query: {user_query}'
        ),
        'recommended_tasks': ['assistant', 'summarizer', 'research_gaps'],
    },
    'structured': {
        'id': 'structured',
        'name': 'Structured Prompting',
        'short_label': 'Structured Output',
        'purpose': (
            'Enforces deterministic section headers, rubric checklists, or strict JSON key schemas '
            'for machine-parseable summaries, topic maps, and comparative research tables.'
        ),
        'when_to_use': '7-section paper summaries, topic concept maps, research gap tables, and exports.',
        'example_template': (
            'Return output strictly following predefined sections/keys: '
            '{research_objective, problem_statement, methodology, important_findings, conclusion, limitations, future_research_scope}.'
        ),
        'recommended_tasks': ['summarizer', 'topic_explorer', 'questions', 'research_gaps', 'assistant'],
    },
}

_FEW_SHOT_EXEMPLARS: dict[str, list[dict[str, str]]] = {
    'assistant': [
        {
            'role': 'user',
            'content': 'How does cosine similarity threshold filtering improve RAG reliability?',
        },
        {
            'role': 'assistant',
            'content': (
                '### Analytical Summary\n'
                '- **Mechanism:** Filtering retrieved vector passages below a cosine threshold prevents weakly related chunks from entering the prompt.\n'
                '- **Integrity Benefit:** Reduces off-topic context noise and lowers hallucination risk.\n'
                '- **Trade-off:** Setting the threshold too high may lower recall for paraphrased queries.'
            ),
        },
    ],
    'topic_explorer': [
        {
            'role': 'user',
            'content': 'Research topic: Retrieval-Augmented Generation',
        },
        {
            'role': 'assistant',
            'content': (
                '{"topic_overview": "RAG pairs dense/lexical document retrieval with LLM generation to ground outputs in external knowledge.", '
                '"key_concepts": ["Dense Passage Retrieval", "Chunk Overlap", "Citation Grounding"], '
                '"research_directions": ["Cross-encoder reranking", "Hybrid BM25 + vector fusion"], '
                '"potential_research_questions": ["How does chunk overlap affect page-level citation recall?"], '
                '"related_keywords": ["Vector Search", "Grounded Generation"], '
                '"possible_challenges": ["Latency overhead", "Scanned PDF extraction errors"]}'
            ),
        },
    ],
    'questions': [
        {
            'role': 'user',
            'content': 'Generate 1 focused academic research question for level "undergraduate/graduate" based on: Edge AI quantization',
        },
        {
            'role': 'assistant',
            'content': (
                '{"questions": [{"question": "How does mixed-precision outlier retention affect latency and accuracy in INT4-quantized encoder transformers on ARM edge devices?", '
                '"rationale": "Low-bit quantization reduces memory bandwidth bottlenecks but can destabilize attention layers.", '
                '"approach": "Benchmark INT4 vs mixed-precision INT4/FP16 across edge SBCs measuring throughput and F1."}]}'
            ),
        },
    ],
    'research_gaps': [
        {
            'role': 'user',
            'content': 'Research Focus: Differential Privacy in Federated Clinical Prediction',
        },
        {
            'role': 'assistant',
            'content': (
                '{"key_concepts": [{"name": "Proximal Regularization (FedProx)", "explanation": "Stabilizes local client drift under non-IID hospital data.", "citation": "Supplied evidence"}], '
                '"research_gaps": [{"gap": "Fairness across rural sub-cohorts under strict privacy noise", "rationale": "Uniform noise multipliers can degrade recall on small minority sites.", "grounded_in": "Experimental limitations"}], '
                '"related_topics": [{"topic": "Fairness-Aware Adaptive Gradient Clipping", "why_relevant": "Balances differential privacy budgets across imbalanced clinics."}], '
                '"synthesis_markdown": "## Verified Concepts from Library Evidence\\n- Derived strictly from supplied excerpts.\\n\\n## AI-Identified Research Gaps & Next Questions\\n- Investigate fairness-aware privacy noise scaling."}'
            ),
        },
    ],
}

INTEGRITY_RULE = (
    'CRITICAL INTEGRITY RULE: Do NOT fabricate, invent, or guess academic citations, paper '
    'titles, author names, DOIs, or quantitative metrics. Ground paper-specific claims strictly '
    'in supplied context.'
)


def resolve_technique(raw_technique: str | None, default: str = 'contextual') -> str:
    cleaned = (raw_technique or default).strip().lower()
    if cleaned not in PROMPT_TECHNIQUES:
        raise ValueError(
            f"Unsupported prompt_technique '{cleaned}'. Choose one of: {', '.join(TECHNIQUE_IDS)}."
        )
    return cleaned


def resolve_role(raw_role: str | None, default: str = 'research_assistant') -> str:
    cleaned = (raw_role or default).strip().lower()
    if cleaned not in PROMPT_ROLES:
        raise ValueError(
            f"Unsupported prompt_role '{cleaned}'. Choose one of: {', '.join(ROLE_IDS)}."
        )
    return cleaned


def list_prompt_catalog() -> dict[str, Any]:
    """Return full prompt engineering metadata catalog for API consumers and UI."""
    return {
        'techniques': list(PROMPT_TECHNIQUES.values()),
        'roles': list(PROMPT_ROLES.values()),
        'task_defaults': {
            'assistant': 'contextual',
            'summarizer': 'structured',
            'topic_explorer': 'structured',
            'questions': 'structured',
            'research_gaps': 'contextual',
        },
    }


def get_technique_instruction(technique: str, role: str, task_type: str) -> str:
    """Build concise reusable technique-specific system guidance."""
    role_info = PROMPT_ROLES[role]

    if technique == 'zero_shot':
        return (
            f'PROMPT STRATEGY [Zero-Shot]: Answer directly and concisely for task "{task_type}" '
            f'without relying on few-shot demonstrations. {INTEGRITY_RULE}'
        )
    if technique == 'few_shot':
        return (
            f'PROMPT STRATEGY [Few-Shot]: Follow the academic depth, precision, and structure '
            f'demonstrated in the preceding examples while answering strictly for the target query. {INTEGRITY_RULE}'
        )
    if technique == 'role_based':
        return (
            f'PROMPT STRATEGY [Role-Based — {role_info["label"]}]: {role_info["instruction"]} '
            f'{INTEGRITY_RULE}'
        )
    if technique == 'contextual':
        return (
            f'PROMPT STRATEGY [Contextual / RAG Grounded]: Anchor your analysis in any supplied '
            f'library passages and paper metadata, citing [Title, p. X] for retrieved evidence and '
            f'explicitly noting when library evidence is absent. {INTEGRITY_RULE}'
        )
    return (
        f'PROMPT STRATEGY [Structured]: Organize outputs cleanly using explicit headings, bulleted '
        f'key points, comparison matrices, or requested JSON fields without filler. {INTEGRITY_RULE}'
    )


def get_few_shot_messages(task_type: str, technique: str) -> list[dict[str, str]]:
    """Return bounded task-appropriate exemplars only when Few-Shot Prompting is active."""
    if technique != 'few_shot':
        return []
    return list(_FEW_SHOT_EXEMPLARS.get(task_type, _FEW_SHOT_EXEMPLARS['assistant']))


def build_prompt_metadata(technique: str, role: str) -> dict[str, str]:
    """Return non-sensitive metadata describing the active prompt strategy."""
    tech_info = PROMPT_TECHNIQUES[technique]
    role_info = PROMPT_ROLES[role]
    return {
        'technique': tech_info['id'],
        'technique_label': tech_info['name'],
        'role': role_info['id'],
        'role_label': role_info['label'],
    }
