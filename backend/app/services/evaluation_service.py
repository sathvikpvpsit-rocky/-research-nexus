"""
AI Response & RAG Evaluation Service.

Computes genuine, non-fabricated scores across six academic RAG evaluation dimensions
by combining Hugging Face dense cosine similarity (all-MiniLM-L6-v2), citation/lexical
grounding checks, and Groq Cloud structured rubric assessment:
1. Answer Relevance
2. Answer Correctness
3. Context Relevance
4. Faithfulness
5. Retrieval Quality
6. Source Support
"""

import json
import math
import re
from typing import Any

from app.database.db import get_db
from app.services.auth_service import get_current_user_id
from app.services.embedding_service import EmbeddingServiceError, embed_texts
from app.services.groq_service import (
    GroqServiceError,
    create_chat_completion,
    parse_json_object,
)
from app.services.paper_service import ValidationError, log_activity_and_history
from app.services.rag_service import retrieve_rag_context

METRIC_DEFINITIONS: list[dict[str, str]] = [
    {
        'key': 'answer_relevance',
        'label': 'Answer Relevance',
        'description': (
            'Measures how directly and completely the generated answer addresses the user research question '
            '(computed from embedding cosine alignment and rubric relevance judgment).'
        ),
    },
    {
        'key': 'answer_correctness',
        'label': 'Answer Correctness',
        'description': (
            'Measures factual and conceptual accuracy against the reference answer (when provided) or '
            'the supplied source evidence and academic consistency rubric.'
        ),
    },
    {
        'key': 'context_relevance',
        'label': 'Context Relevance',
        'description': (
            'Measures the semantic alignment between the research question and the retrieved document '
            'passages supplied to the generator.'
        ),
    },
    {
        'key': 'faithfulness',
        'label': 'Faithfulness',
        'description': (
            'Measures whether claims in the generated answer remain grounded in the retrieved passages '
            'without unsupported extrapolations or hallucinated facts.'
        ),
    },
    {
        'key': 'retrieval_quality',
        'label': 'Retrieval Quality',
        'description': (
            'Reflects real retriever vector scores, passage count coverage, and similarity strength '
            'across the retrieved document chunks.'
        ),
    },
    {
        'key': 'source_support',
        'label': 'Source Support',
        'description': (
            'Checks whether the answer explicitly attributes retrieved evidence (e.g., [Title, p. X]) '
            'and aligns semantically with the cited passages.'
        ),
    },
]

_JUDGE_SYSTEM_PROMPT = (
    'You are an objective Academic RAG Evaluation Auditor. Evaluate ONLY the supplied question, '
    'generated answer, retrieved contexts, and optional reference answer. Never inflate scores or '
    'credit fabricated citations.\n'
    'Return ONLY a raw JSON object (no markdown fences) with float scores in [0.0, 1.0] and concise '
    'single-sentence rationales:\n'
    '{\n'
    '  "answer_relevance_score": float,\n'
    '  "answer_relevance_reason": string,\n'
    '  "answer_correctness_score": float,\n'
    '  "answer_correctness_reason": string,\n'
    '  "faithfulness_score": float,\n'
    '  "faithfulness_reason": string,\n'
    '  "source_support_reason": string\n'
    '}'
)


class EvaluationServiceError(Exception):
    """Raised when evaluation computation cannot complete reliably."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def _clamp_score(value: Any, fallback: float = 0.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return round(max(0.0, min(1.0, fallback)), 4)
    if math.isnan(num) or math.isinf(num):
        return round(max(0.0, min(1.0, fallback)), 4)
    return round(max(0.0, min(1.0, num)), 4)


def _normalize_contexts(raw_contexts: list[Any] | None) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_contexts or [], start=1):
        if isinstance(item, str) and item.strip():
            normalized.append(
                {
                    'title': f'Context {idx}',
                    'page_number': None,
                    'snippet': item.strip(),
                    'similarity_score': None,
                }
            )
        elif isinstance(item, dict):
            text = str(item.get('snippet') or item.get('text') or '').strip()
            if not text:
                continue
            sim = item.get('similarity_score')
            normalized.append(
                {
                    'title': str(item.get('title') or f'Source {idx}').strip(),
                    'page_number': item.get('page_number'),
                    'snippet': text,
                    'similarity_score': float(sim) if sim is not None else None,
                }
            )
    return normalized


def _compute_source_attribution_score(answer: str, contexts: list[dict[str, Any]], max_ctx_sim: float) -> float:
    if not contexts:
        return 0.0
    bracket_citations = re.findall(r'\[[^\]]{3,160}\]', answer or '')
    title_hits = 0
    lower_answer = (answer or '').lower()
    for ctx in contexts:
        title = (ctx.get('title') or '').strip().lower()
        if title and len(title) >= 4 and title[:20] in lower_answer:
            title_hits += 1
    has_explicit_cite = 1.0 if (bracket_citations or title_hits > 0) else 0.35
    return round(max(0.0, min(1.0, 0.5 * max_ctx_sim + 0.5 * has_explicit_cite)), 4)


def evaluate_and_store_response(
    question: str,
    answer: str,
    contexts: list[Any] | None = None,
    reference_answer: str = '',
    paper_id: int | None = None,
    prompt_technique: str = 'contextual',
    model: str | None = None,
    auto_retrieve_if_empty: bool = False,
) -> dict[str, Any]:
    """
    Evaluate an AI response across 6 RAG metrics using real SentenceTransformer
    similarities and Groq rubric judging, then persist the evaluation in SQLite3.
    """
    clean_q = (question or '').strip()
    clean_a = (answer or '').strip()
    clean_ref = (reference_answer or '').strip()
    if not clean_q:
        raise ValidationError('question is required for evaluation.')
    if not clean_a:
        raise ValidationError('answer is required for evaluation.')

    norm_contexts = _normalize_contexts(contexts)
    if not norm_contexts and auto_retrieve_if_empty:
        try:
            rag = retrieve_rag_context(clean_q, paper_id=paper_id)
            norm_contexts = _normalize_contexts(rag.get('sources', []))
        except Exception:
            norm_contexts = []

    # 1. Real embedding similarity computations
    texts_to_embed = [clean_q, clean_a]
    ref_index = None
    if clean_ref:
        ref_index = len(texts_to_embed)
        texts_to_embed.append(clean_ref)
    ctx_start_index = len(texts_to_embed)
    for ctx in norm_contexts:
        texts_to_embed.append(ctx['snippet'])

    try:
        vectors = embed_texts(texts_to_embed)
    except EmbeddingServiceError as exc:
        raise EvaluationServiceError(
            f'Embedding-based evaluation unavailable: {exc.message}',
            status_code=exc.status_code,
        ) from exc

    q_vec = vectors[0]
    a_vec = vectors[1]
    q_a_sim = _cosine_similarity(q_vec, a_vec)
    a_ref_sim = _cosine_similarity(a_vec, vectors[ref_index]) if ref_index is not None else None

    ctx_q_sims: list[float] = []
    ctx_a_sims: list[float] = []
    retriever_scores: list[float] = []
    for idx, ctx in enumerate(norm_contexts):
        c_vec = vectors[ctx_start_index + idx]
        q_sim = _cosine_similarity(q_vec, c_vec)
        ctx_q_sims.append(q_sim)
        ctx_a_sims.append(_cosine_similarity(a_vec, c_vec))
        retriever_scores.append(
            float(ctx['similarity_score']) if ctx.get('similarity_score') is not None else q_sim
        )

    if norm_contexts:
        context_relevance = round(sum(ctx_q_sims) / len(ctx_q_sims), 4)
        top_ret = max(retriever_scores)
        mean_ret = sum(retriever_scores) / len(retriever_scores)
        coverage = min(1.0, len(norm_contexts) / 3.0)
        retrieval_quality = round(0.5 * top_ret + 0.3 * mean_ret + 0.2 * coverage, 4)
        max_ctx_a_sim = max(ctx_a_sims)
        source_support = _compute_source_attribution_score(clean_a, norm_contexts, max_ctx_a_sim)
    else:
        context_relevance = 0.0
        retrieval_quality = 0.0
        max_ctx_a_sim = 0.0
        source_support = 0.0

    # 2. Real Groq LLM-as-judge evaluation
    ctx_block = (
        '\n\n'.join(
            f"[Context {i + 1}] {c['title']}"
            + (f" (p. {c['page_number']})" if c.get('page_number') else '')
            + f": {c['snippet']}"
            for i, c in enumerate(norm_contexts[:6])
        )
        if norm_contexts
        else 'NO RETRIEVED CONTEXTS PROVIDED.'
    )

    try:
        judge_resp = create_chat_completion(
            model=model,
            temperature=0.1,
            max_tokens=700,
            messages=[
                {'role': 'system', 'content': _JUDGE_SYSTEM_PROMPT},
                {
                    'role': 'user',
                    'content': (
                        f"Question:\n{clean_q}\n\n"
                        f"Generated Answer:\n{clean_a}\n\n"
                        f"Reference Answer:\n{clean_ref or 'Not provided'}\n\n"
                        f"Retrieved Contexts:\n{ctx_block}"
                    ),
                },
            ],
        )
    except GroqServiceError as exc:
        raise EvaluationServiceError(
            f'AI judge evaluation failed: {exc.message}',
            status_code=exc.status_code,
        ) from exc

    parsed = parse_json_object(judge_resp['content'])
    if not parsed:
        raise EvaluationServiceError(
            'Evaluator returned an unparseable response; no scores were fabricated.',
            status_code=502,
        )

    judge_rel = _clamp_score(parsed.get('answer_relevance_score'), fallback=q_a_sim)
    answer_relevance = round(0.4 * q_a_sim + 0.6 * judge_rel, 4)

    judge_corr = _clamp_score(parsed.get('answer_correctness_score'), fallback=q_a_sim)
    if a_ref_sim is not None:
        answer_correctness = round(0.45 * a_ref_sim + 0.55 * judge_corr, 4)
    else:
        answer_correctness = judge_corr

    if norm_contexts:
        judge_faith = _clamp_score(parsed.get('faithfulness_score'), fallback=max_ctx_a_sim)
        faithfulness = round(0.3 * max_ctx_a_sim + 0.7 * judge_faith, 4)
    else:
        faithfulness = 0.0

    overall_score = round(
        (
            answer_relevance
            + answer_correctness
            + context_relevance
            + faithfulness
            + retrieval_quality
            + source_support
        )
        / 6.0,
        4,
    )

    explanations = {
        'answer_relevance': str(
            parsed.get('answer_relevance_reason')
            or f'Semantic similarity between question and answer is {round(q_a_sim * 100)}%.'
        ).strip(),
        'answer_correctness': str(
            parsed.get('answer_correctness_reason')
            or (
                f'Similarity against reference answer is {round(a_ref_sim * 100)}%.'
                if a_ref_sim is not None
                else 'Evaluated against supplied contexts and scholarly consistency.'
            )
        ).strip(),
        'context_relevance': (
            f'Mean question-to-passage embedding cosine similarity across {len(norm_contexts)} '
            f'passage(s) is {round(context_relevance * 100)}%.'
            if norm_contexts
            else 'No context passages were provided to evaluate retrieval alignment.'
        ),
        'faithfulness': (
            str(parsed.get('faithfulness_reason') or 'Checked claim support against retrieved contexts.').strip()
            if norm_contexts
            else 'Faithfulness is 0.0 because no retrieved document passages were available.'
        ),
        'retrieval_quality': (
            f'Based on {len(norm_contexts)} passage(s) with top similarity {round(max(retriever_scores) * 100)}%.'
            if norm_contexts
            else 'No passages retrieved from the document index.'
        ),
        'source_support': (
            str(parsed.get('source_support_reason') or 'Checked explicit citations and passage grounding.').strip()
            if norm_contexts
            else 'No document sources available to verify citation support.'
        ),
    }

    uid = get_current_user_id()
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO evaluations (
            user_id, paper_id, question, answer, reference_answer, contexts_json, prompt_technique,
            answer_relevance, answer_correctness, context_relevance, faithfulness,
            retrieval_quality, source_support, overall_score, explanation_json, evaluation_mode
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            paper_id,
            clean_q,
            clean_a,
            clean_ref,
            json.dumps(norm_contexts),
            (prompt_technique or 'contextual').strip(),
            answer_relevance,
            answer_correctness,
            context_relevance,
            faithfulness,
            retrieval_quality,
            source_support,
            overall_score,
            json.dumps(explanations),
            f"hybrid_embeddings+{judge_resp['model']}",
        ),
    )
    eval_id = cursor.lastrowid
    log_activity_and_history(
        action='evaluation',
        description=f'Evaluated RAG response (overall={round(overall_score * 100)}%): "{clean_q[:65]}"',
        activity_type='ai_evaluation',
    )
    db.commit()

    return get_evaluation_by_id(eval_id)


def _serialize_evaluation(row) -> dict[str, Any]:
    try:
        contexts = json.loads(row['contexts_json'] or '[]')
    except json.JSONDecodeError:
        contexts = []
    try:
        explanations = json.loads(row['explanation_json'] or '{}')
    except json.JSONDecodeError:
        explanations = {}

    return {
        'id': row['id'],
        'paper_id': row['paper_id'],
        'paper_title': row['paper_title'] if 'paper_title' in row.keys() else None,
        'question': row['question'],
        'answer': row['answer'],
        'reference_answer': row['reference_answer'],
        'contexts': contexts,
        'prompt_technique': row['prompt_technique'],
        'scores': {
            'answer_relevance': row['answer_relevance'],
            'answer_correctness': row['answer_correctness'],
            'context_relevance': row['context_relevance'],
            'faithfulness': row['faithfulness'],
            'retrieval_quality': row['retrieval_quality'],
            'source_support': row['source_support'],
            'overall_score': row['overall_score'],
        },
        'explanations': explanations,
        'evaluation_mode': row['evaluation_mode'],
        'created_at': row['created_at'],
    }


def get_evaluation_by_id(eval_id: int, user_id: int | None = None) -> dict[str, Any] | None:
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        row = db.execute(
            """
            SELECT e.*, p.title AS paper_title
            FROM evaluations e
            LEFT JOIN papers p ON e.paper_id = p.id
            WHERE e.id = ? AND e.user_id = ?
            """,
            (eval_id, uid),
        ).fetchone()
    else:
        row = db.execute(
            """
            SELECT e.*, p.title AS paper_title
            FROM evaluations e
            LEFT JOIN papers p ON e.paper_id = p.id
            WHERE e.id = ?
            """,
            (eval_id,),
        ).fetchone()
    return _serialize_evaluation(row) if row is not None else None


def list_evaluations(limit: int = 50, user_id: int | None = None) -> list[dict[str, Any]]:
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    bounded = max(1, min(int(limit), 200))
    if uid is not None:
        rows = db.execute(
            """
            SELECT e.*, p.title AS paper_title
            FROM evaluations e
            LEFT JOIN papers p ON e.paper_id = p.id
            WHERE e.user_id = ?
            ORDER BY e.created_at DESC, e.id DESC
            LIMIT ?
            """,
            (uid, bounded),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT e.*, p.title AS paper_title
            FROM evaluations e
            LEFT JOIN papers p ON e.paper_id = p.id
            ORDER BY e.created_at DESC, e.id DESC
            LIMIT ?
            """,
            (bounded,),
        ).fetchall()
    return [_serialize_evaluation(row) for row in rows]


def delete_evaluation_by_id(eval_id: int, user_id: int | None = None) -> bool:
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        row = db.execute(
            'SELECT id FROM evaluations WHERE id = ? AND user_id = ?',
            (eval_id, uid),
        ).fetchone()
    else:
        row = db.execute('SELECT id FROM evaluations WHERE id = ?', (eval_id,)).fetchone()
    if row is None:
        return False
    db.execute('DELETE FROM evaluations WHERE id = ?', (eval_id,))
    db.commit()
    return True
