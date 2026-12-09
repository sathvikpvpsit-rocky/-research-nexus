import json
import re

from app.config import get_config
from app.database.db import get_db
from app.services.auth_service import get_current_user_id
from app.services.embedding_service import EmbeddingServiceError, embed_query
from app.services.groq_service import (
    GroqServiceError,
    create_chat_completion,
    is_groq_configured,
    parse_json_object,
)
from app.services.paper_service import (
    ValidationError,
    get_paper_by_id,
    get_paper_extracted_text,
    list_papers,
    parse_publication_year,
)
from app.services.prompt_service import (
    build_prompt_metadata,
    get_few_shot_messages,
    get_technique_instruction,
    resolve_role,
    resolve_technique,
)
from app.services.vector_service import VectorStoreError, query_similar_chunks


def _indexed_papers_count(user_id: int | None = None) -> int:
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        return db.execute(
            "SELECT COUNT(*) FROM papers WHERE processing_status = 'indexed' AND user_id = ?",
            (uid,),
        ).fetchone()[0]
    return db.execute(
        "SELECT COUNT(*) FROM papers WHERE processing_status = 'indexed'"
    ).fetchone()[0]


def _paper_metadata_map(paper_ids: list[int], user_id: int | None = None) -> dict[int, dict]:
    if not paper_ids:
        return {}
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    placeholders = ','.join('?' for _ in paper_ids)
    params: list = list(paper_ids)
    sql = f"""
        SELECT id, title, authors, publication_year, journal, doi, processing_status, page_count
        FROM papers
        WHERE id IN ({placeholders})
    """
    if uid is not None:
        sql += ' AND user_id = ?'
        params.append(uid)
    rows = db.execute(sql, params).fetchall()
    return {row['id']: dict(row) for row in rows}


def semantic_search(
    query: str,
    top_k: int | None = None,
    paper_id: int | None = None,
    year: str = '',
    min_similarity: float | None = None,
    user_id: int | None = None,
) -> dict:
    """
    Perform semantic vector search over indexed PDF chunks and enrich with SQLite3 metadata,
    strictly scoped to the active authenticated user.
    """
    uid = user_id if user_id is not None else get_current_user_id()
    clean_query = (query or '').strip()
    if not clean_query:
        return {
            'results': [],
            'count': 0,
            'indexed_papers_count': _indexed_papers_count(uid),
        }

    k = top_k or int(get_config().get('RAG_TOP_K', 5))
    query_vec = embed_query(clean_query)
    raw_matches = query_similar_chunks(
        query_embedding=query_vec,
        top_k=k,
        paper_id=paper_id,
        min_similarity=min_similarity,
        user_id=uid,
    )

    parsed_year = parse_publication_year(year) if year and year.lower() != 'all' else None
    unique_ids = list(
        {int(m['paper_id']) for m in raw_matches if m.get('paper_id') is not None}
    )
    meta_map = _paper_metadata_map(unique_ids, user_id=uid)

    enriched: list[dict] = []
    for match in raw_matches:
        pid = match.get('paper_id')
        paper_meta = meta_map.get(int(pid)) if pid is not None else None
        # Keep SQLite3 and ChromaDB synchronized: skip orphaned vectors if paper was deleted
        if pid is not None and paper_meta is None:
            continue
        if parsed_year is not None and paper_meta.get('publication_year') != parsed_year:
            continue

        enriched.append(
            {
                'chunk_id': match['chunk_id'],
                'paper_id': pid,
                'title': paper_meta['title'] if paper_meta else match['title'],
                'authors': paper_meta['authors'] if paper_meta else '',
                'publication_year': paper_meta['publication_year'] if paper_meta else None,
                'journal': paper_meta['journal'] if paper_meta else '',
                'page_number': match['page_number'],
                'snippet': match['text'],
                'similarity_score': match['similarity_score'],
            }
        )

    return {
        'results': enriched,
        'count': len(enriched),
        'indexed_papers_count': _indexed_papers_count(),
    }


def retrieve_rag_context(query: str, paper_id: int | None = None) -> dict:
    """
    Retrieve grounded academic passages for Retrieval-Augmented Generation (RAG)
    and determine evidence availability status.
    """
    indexed_count = _indexed_papers_count()
    if indexed_count == 0:
        return {
            'grounded': False,
            'evidence_status': 'no_indexed_papers',
            'sources': [],
            'context_block': '',
        }

    top_k = int(get_config().get('RAG_TOP_K', 5))
    min_sim = float(get_config().get('RAG_MIN_SIMILARITY', 0.25))

    search_result = semantic_search(
        query=query,
        top_k=top_k,
        paper_id=paper_id,
        min_similarity=min_sim,
    )
    sources = search_result['results']

    if not sources:
        return {
            'grounded': False,
            'evidence_status': 'no_relevant_evidence',
            'sources': [],
            'context_block': '',
        }

    lines = [
        'Retrieved passages from the user\'s uploaded academic library (use ONLY these for document-grounded claims and cite exact [Title, p. X] references):'
    ]
    for idx, src in enumerate(sources, start=1):
        lines.append(
            f"[Source {idx}] Title: \"{src['title']}\" | Page: {src['page_number']} | Relevance: {src['similarity_score']}\n"
            f"Passage: {src['snippet']}"
        )

    return {
        'grounded': True,
        'evidence_status': 'grounded',
        'sources': sources,
        'context_block': '\n\n'.join(lines),
    }


def _tokenize_keywords(text: str) -> list[str]:
    return [tok for tok in re.findall(r'[a-z0-9]{3,}', (text or '').lower())]


def _sort_recommendations(items: list[dict], sort_by: str) -> list[dict]:
    key = (sort_by or 'relevance').strip().lower()
    if key == 'year_desc':
        return sorted(
            items,
            key=lambda p: (int(p.get('publication_year') or 0), p.get('relevance_score') or 0.0),
            reverse=True,
        )
    if key == 'year_asc':
        return sorted(
            items,
            key=lambda p: (int(p.get('publication_year') or 9999), -(p.get('relevance_score') or 0.0)),
        )
    if key == 'title':
        return sorted(items, key=lambda p: (p.get('title') or '').lower())
    return sorted(
        items,
        key=lambda p: (p.get('relevance_score') or 0.0, int(p.get('publication_year') or 0)),
        reverse=True,
    )


def recommend_papers(
    query: str,
    year: str = 'all',
    sort: str = 'relevance',
    status_filter: str = 'all',
    top_k: int = 8,
    model: str | None = None,
) -> dict:
    """
    Recommend uploaded library papers relevant to a research question or topic,
    combining semantic chunk similarity with metadata matching and optional AI-suggested
    related exploration angles.
    """
    clean_query = (query or '').strip()
    if not clean_query:
        raise ValidationError('A research topic or question is required for recommendations.')

    allowed_sorts = {'relevance', 'year_desc', 'year_asc', 'title'}
    clean_sort = (sort or 'relevance').strip().lower()
    if clean_sort not in allowed_sorts:
        raise ValidationError('sort must be one of relevance, year_desc, year_asc, title.')

    upload_folder = get_config()['UPLOAD_FOLDER']
    all_papers = list_papers(upload_folder=upload_folder, query='', year=year)
    if status_filter == 'indexed':
        all_papers = [p for p in all_papers if p.get('processing_status') == 'indexed']
    elif status_filter == 'needs_attention':
        all_papers = [p for p in all_papers if p.get('processing_status') != 'indexed']

    paper_lookup = {int(p['id']): p for p in all_papers}
    semantic_by_paper: dict[int, dict] = {}
    semantic_warning = None

    try:
        search_res = semantic_search(
            query=clean_query,
            top_k=max(int(top_k or 8) * 3, 15),
            year=year,
            min_similarity=0.18,
        )
        for match in search_res.get('results', []):
            pid = match.get('paper_id')
            if pid is None or int(pid) not in paper_lookup:
                continue
            pid_int = int(pid)
            entry = semantic_by_paper.setdefault(
                pid_int,
                {
                    'max_similarity': 0.0,
                    'passage_count': 0,
                    'matched_pages': [],
                    'best_snippet': '',
                },
            )
            score = float(match.get('similarity_score') or 0.0)
            entry['passage_count'] += 1
            if score > entry['max_similarity']:
                entry['max_similarity'] = score
                entry['best_snippet'] = match.get('snippet') or ''
            page = match.get('page_number')
            if page is not None and page not in entry['matched_pages']:
                entry['matched_pages'].append(page)
    except (EmbeddingServiceError, VectorStoreError) as exc:
        semantic_warning = exc.message

    query_tokens = _tokenize_keywords(clean_query)
    recommendations: list[dict] = []

    for pid, paper in paper_lookup.items():
        sem = semantic_by_paper.get(pid)
        if sem:
            blended_score = min(
                0.99,
                sem['max_similarity'] * 0.85 + min(0.14, max(0, sem['passage_count'] - 1) * 0.045),
            )
            recommendations.append(
                {
                    **paper,
                    'relevance_score': round(blended_score, 4),
                    'matched_passages': sem['passage_count'],
                    'matched_pages': sorted(sem['matched_pages']),
                    'best_snippet': sem['best_snippet'],
                    'evidence_type': 'full_text_semantic',
                }
            )
            continue

        # Metadata keyword overlap fallback when no semantic chunk passes threshold
        haystack = ' '.join(
            [
                paper.get('title') or '',
                paper.get('authors') or '',
                paper.get('journal') or '',
                paper.get('abstract') or '',
            ]
        ).lower()
        if query_tokens:
            hits = sum(1 for tok in query_tokens if tok in haystack)
            if hits > 0:
                meta_score = round(min(0.62, 0.22 + (hits / len(query_tokens)) * 0.35), 4)
                recommendations.append(
                    {
                        **paper,
                        'relevance_score': meta_score,
                        'matched_passages': 0,
                        'matched_pages': [],
                        'best_snippet': (paper.get('abstract') or '')[:280],
                        'evidence_type': 'metadata_match',
                    }
                )

    recommendations = _sort_recommendations(recommendations, clean_sort)[: max(1, int(top_k or 8))]

    related_topics: list[dict] = []
    ai_note = None
    if is_groq_configured():
        paper_titles = ', '.join(f'"{r["title"]}"' for r in recommendations[:4]) or 'No matching papers in library yet'
        try:
            completion = create_chat_completion(
                model=model,
                temperature=0.35,
                max_tokens=700,
                messages=[
                    {
                        'role': 'system',
                        'content': (
                            'You suggest academic related research topics as JSON only. '
                            'Clearly distinguish suggested exploration directions from uploaded library facts. '
                            'Return raw JSON: {"related_topics": [{"topic": "...", "rationale": "..."}]}. Provide 4 concise items.'
                        ),
                    },
                    {
                        'role': 'user',
                        'content': (
                            f'Research query: {clean_query}\n'
                            f'Top matched library papers: {paper_titles}\n'
                            'Suggest 4 adjacent academic subtopics or search queries for literature discovery.'
                        ),
                    },
                ],
            )
            parsed = parse_json_object(completion['content'])
            if parsed and isinstance(parsed.get('related_topics'), list):
                for item in parsed['related_topics'][:5]:
                    if isinstance(item, dict) and item.get('topic'):
                        related_topics.append(
                            {
                                'topic': str(item['topic']).strip(),
                                'rationale': str(item.get('rationale') or '').strip(),
                            }
                        )
        except GroqServiceError as exc:
            ai_note = exc.message

    return {
        'query': clean_query,
        'recommendations': recommendations,
        'count': len(recommendations),
        'related_topics': related_topics,
        'indexed_papers_count': _indexed_papers_count(),
        'semantic_warning': semantic_warning,
        'ai_note': ai_note,
    }


def extract_research_insights(
    query: str = '',
    paper_ids: list[int] | None = None,
    year: str = 'all',
    model: str | None = None,
    prompt_technique: str | None = None,
    prompt_role: str | None = None,
) -> dict:
    """
    Identify grounded key concepts, research gaps, and related topics across uploaded
    papers, keeping direct library passages strictly separate from AI synthesis.
    """
    try:
        technique = resolve_technique(prompt_technique, default='contextual')
        role = resolve_role(prompt_role, default='academic_researcher')
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    clean_query = (query or '').strip()
    clean_ids: list[int] = []
    for raw_id in paper_ids or []:
        try:
            pid = int(raw_id)
            if pid not in clean_ids:
                clean_ids.append(pid)
        except (TypeError, ValueError) as exc:
            raise ValidationError('paper_ids must contain valid integer IDs.') from exc

    if not clean_query and not clean_ids:
        raise ValidationError('Provide a research topic/question or select at least one paper.')

    upload_folder = get_config()['UPLOAD_FOLDER']
    grounded_evidence: list[dict] = []
    evidence_status = 'no_indexed_papers'

    effective_query = clean_query or 'methodology evaluation findings limitations future work'
    indexed_count = _indexed_papers_count()

    if indexed_count > 0:
        min_sim = float(get_config().get('RAG_MIN_SIMILARITY', 0.25))
        if clean_ids:
            for pid in clean_ids[:4]:
                res = semantic_search(
                    query=effective_query,
                    top_k=3,
                    paper_id=pid,
                    year=year,
                    min_similarity=0.15,
                )
                grounded_evidence.extend(res.get('results', []))
        else:
            res = semantic_search(
                query=effective_query,
                top_k=6,
                year=year,
                min_similarity=min_sim,
            )
            grounded_evidence = res.get('results', [])

        if grounded_evidence:
            evidence_status = 'grounded'
        else:
            evidence_status = 'no_relevant_evidence'

    # Fall back to selected/matching paper abstracts when no vector passages matched
    fallback_papers: list[dict] = []
    if not grounded_evidence:
        if clean_ids:
            for pid in clean_ids[:4]:
                paper = get_paper_by_id(pid, upload_folder)
                if paper:
                    fallback_papers.append(paper)
        else:
            fallback_papers = list_papers(upload_folder=upload_folder, query=clean_query, year=year)[:4]
        if fallback_papers:
            evidence_status = 'metadata_only'

    context_lines = []
    for idx, src in enumerate(grounded_evidence[:8], start=1):
        context_lines.append(
            f"[Evidence {idx}] Title: \"{src['title']}\" | Page: {src['page_number']} | Relevance: {src['similarity_score']}\n"
            f"Excerpt: {src['snippet']}"
        )
    if not context_lines and fallback_papers:
        for idx, paper in enumerate(fallback_papers, start=1):
            context_lines.append(
                f"[Abstract {idx}] Title: \"{paper['title']}\" ({paper.get('publication_year') or 'n.d.'})\n"
                f"Abstract: {paper.get('abstract') or 'No abstract recorded.'}"
            )

    evidence_block = '\n\n'.join(context_lines) if context_lines else 'No matching library excerpts were found.'
    strategy_instruction = get_technique_instruction(technique, role, 'research_gaps')
    few_shot_msgs = get_few_shot_messages('research_gaps', technique)

    completion = create_chat_completion(
        model=model,
        temperature=0.3,
        max_tokens=1600,
        messages=[
            {
                'role': 'system',
                'content': (
                    f'{strategy_instruction}\n\n'
                    'You are an academic research synthesis assistant. You MUST strictly separate '
                    'direct evidence observed in the provided library passages/abstracts from AI-synthesized '
                    'research gaps and suggested directions. Never fabricate citations, paper titles, or numbers.\n'
                    'Return raw JSON with keys:\n'
                    '- "key_concepts": array of {"name": string, "explanation": string, "citation": string}\n'
                    '- "research_gaps": array of {"gap": string, "rationale": string, "grounded_in": string}\n'
                    '- "related_topics": array of {"topic": string, "why_relevant": string}\n'
                    '- "synthesis_markdown": string (concise Markdown with two explicit sections: '
                    '"## Verified Concepts from Library Evidence" and "## AI-Identified Research Gaps & Next Questions")'
                ),
            },
            *few_shot_msgs,
            {
                'role': 'user',
                'content': (
                    f"Research Focus: {clean_query or 'Selected Library Papers'}\n"
                    f"Evidence Availability Status: {evidence_status}\n\n"
                    f"Library Evidence:\n{evidence_block}\n\n"
                    'Identify 3-5 key concepts, 3-4 research gaps/open limitations, and 3-4 related exploration topics.'
                ),
            },
        ],
    )

    parsed = parse_json_object(completion['content'])
    if parsed:
        key_concepts = parsed.get('key_concepts') if isinstance(parsed.get('key_concepts'), list) else []
        research_gaps = parsed.get('research_gaps') if isinstance(parsed.get('research_gaps'), list) else []
        related_topics = parsed.get('related_topics') if isinstance(parsed.get('related_topics'), list) else []
        synthesis_markdown = (parsed.get('synthesis_markdown') or '').strip()
    else:
        key_concepts = []
        research_gaps = []
        related_topics = []
        synthesis_markdown = completion['content']

    return {
        'query': clean_query,
        'evidence_status': evidence_status,
        'grounded_evidence': grounded_evidence,
        'key_concepts': key_concepts,
        'research_gaps': research_gaps,
        'related_topics': related_topics,
        'synthesis_markdown': synthesis_markdown,
        'indexed_papers_count': indexed_count,
        'prompt_metadata': build_prompt_metadata(technique, role),
    }


COMPARISON_DIMENSIONS = [
    ('research_objectives', 'Research Objectives'),
    ('problem_statements', 'Problem Statements'),
    ('research_methodologies', 'Research Methodologies'),
    ('datasets_used', 'Datasets Used'),
    ('algorithms_and_models', 'Algorithms & Models'),
    ('experimental_results', 'Experimental Results'),
    ('strengths', 'Strengths'),
    ('limitations', 'Limitations'),
    ('research_contributions', 'Research Contributions'),
    ('future_research_directions', 'Future Research Directions'),
]


def _build_comparison_markdown(
    compared_papers: list[dict],
    dimensions: list[dict],
    overall_summary: str,
    sources: list[dict],
) -> str:
    headers = ['Dimension', *[p['title'] for p in compared_papers]]
    header_row = '| ' + ' | '.join(h.replace('|', '/') for h in headers) + ' |'
    sep_row = '| ' + ' | '.join('---' for _ in headers) + ' |'
    body_rows = []
    for dim in dimensions:
        vals = dim.get('values') or {}
        cells = [dim.get('label', '')] + [
            str(vals.get(str(p['id'])) or 'Not reported in available text').replace('\n', ' ').replace('|', '/')
            for p in compared_papers
        ]
        body_rows.append('| ' + ' | '.join(cells) + ' |')

    table_md = '\n'.join(['## Multi-Paper Research Comparison Table', '', header_row, sep_row, *body_rows])
    summary_md = f"## Overall Comparison Summary\n{overall_summary or 'See table above.'}"
    ref_lines = []
    for p in compared_papers:
        basis_label = 'Full Extracted PDF' if p['evidence_basis'] == 'full_text' else 'Abstract Only'
        ref_lines.append(f"- **{p['title']}** ({p.get('publication_year') or 'n.d.'}) — Source basis: {basis_label}")
    for src in sources[:8]:
        ref_lines.append(
            f"- [{src['title']}, p. {src.get('page_number') or 'n.d.'}] (Relevance: {round((src.get('similarity_score') or 0) * 100)}%)"
        )
    refs_md = '## Source References\n' + '\n'.join(ref_lines)
    return f'{table_md}\n\n{summary_md}\n\n{refs_md}'


def compare_paper_methodologies(
    paper_ids: list[int],
    focus: str = '',
    model: str | None = None,
    save: bool = True,
) -> dict:
    """
    Compare 2 to 4 library papers across 10 academic dimensions using extracted text,
    RAG retrieved passages, and Groq synthesis, and persist in SQLite3 comparisons.
    """
    clean_ids: list[int] = []
    for raw_id in paper_ids or []:
        try:
            pid = int(raw_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError('paper_ids must be valid integers.') from exc
        if pid not in clean_ids:
            clean_ids.append(pid)

    if len(clean_ids) < 2:
        raise ValidationError('Select at least 2 papers to compare.')
    if len(clean_ids) > 4:
        raise ValidationError('Select at most 4 papers for comparison.')

    upload_folder = get_config()['UPLOAD_FOLDER']
    compared_papers: list[dict] = []
    paper_blocks: list[str] = []
    rag_sources: list[dict] = []

    rag_query = (
        (focus or '').strip()
        or 'research objectives problem statement methodology datasets algorithms models results strengths limitations contributions future work'
    )

    for pid in clean_ids:
        paper = get_paper_by_id(pid, upload_folder)
        if not paper:
            raise ValidationError(f'Paper with id {pid} was not found.')

        full_text = get_paper_extracted_text(pid)
        if full_text:
            excerpt = full_text[:2400]
            evidence_basis = 'full_text'
        elif paper.get('abstract'):
            excerpt = paper['abstract'][:1600]
            evidence_basis = 'abstract_only'
        else:
            raise ValidationError(
                f'Paper "{paper["title"]}" does not have extracted text or an abstract to compare.'
            )

        # Pull targeted RAG passages for additional grounded evidence when indexed
        paper_passages: list[dict] = []
        if evidence_basis == 'full_text':
            try:
                sem = semantic_search(
                    query=rag_query,
                    top_k=2,
                    paper_id=pid,
                    min_similarity=0.1,
                )
                paper_passages = sem.get('results', [])
                rag_sources.extend(paper_passages)
            except (EmbeddingServiceError, VectorStoreError):
                paper_passages = []

        compared_papers.append(
            {
                'id': paper['id'],
                'title': paper['title'],
                'authors': paper['authors'],
                'publication_year': paper['publication_year'],
                'page_count': paper.get('page_count') or 0,
                'evidence_basis': evidence_basis,
            }
        )
        passage_note = '\n'.join(
            f"[Retrieved Passage p. {ps.get('page_number') or '?'}]: {ps['snippet']}"
            for ps in paper_passages
        )
        paper_blocks.append(
            f"### Paper ID {paper['id']}: \"{paper['title']}\" ({paper.get('publication_year') or 'n.d.'})\n"
            f"Authors: {paper.get('authors') or 'Unknown'} | Journal: {paper.get('journal') or 'N/A'} | Basis: {evidence_basis}\n"
            f"Abstract: {paper.get('abstract') or 'N/A'}\n"
            f"Content Excerpt:\n{excerpt}\n"
            + (f"RAG Evidence Passages:\n{passage_note}" if passage_note else '')
        )

    focus_line = (
        (focus or '').strip()
        or 'Objectives, problem statements, methodologies, datasets, models, results, strengths, limitations, contributions, and future directions'
    )

    dim_keys_text = ', '.join(f'{k} ({lbl})' for k, lbl in COMPARISON_DIMENSIONS)
    id_list_text = ', '.join(str(p['id']) for p in compared_papers)

    completion = create_chat_completion(
        model=model,
        temperature=0.2,
        max_tokens=4096,
        response_format={'type': 'json_object'},
        messages=[
            {
                'role': 'system',
                'content': (
                    'You are a scholarly comparative research analyst. Compare ONLY the supplied papers '
                    'using their provided text and retrieved passages. Never invent metrics, datasets, or '
                    'claims not found in the supplied text; write "Not reported in available text" when unstated.\n'
                    'Keep each cell value concise (1-2 crisp sentences).\n'
                    'Return ONLY a valid JSON object (no markdown fences) with:\n'
                    '- "dimensions": array of 10 objects in exact order for keys '
                    f'[{dim_keys_text}], each object shaped as '
                    f'{{"key": string, "label": string, "values": {{ "<paper_id>": string }} }} '
                    f'covering paper IDs [{id_list_text}]\n'
                    '- "overall_summary": string (3-5 concise sentences summarizing cross-paper trade-offs, synergies, and grounded citations [Title, p. X])\n'
                    '- "source_references": array of concise citation notes referencing the compared papers/pages.'
                ),
            },
            {
                'role': 'user',
                'content': f"Comparison Focus: {focus_line}\n\n" + '\n\n---\n\n'.join(paper_blocks),
            },
        ],
    )

    parsed = parse_json_object(completion['content'])
    if not parsed:
        # Recover individually complete dimension entries if a long response was truncated near the end
        recovered_dims: dict[str, dict] = {}
        raw_content = completion['content'] or ''
        for key, label in COMPARISON_DIMENSIONS:
            pattern = re.compile(
                rf'"key"\s*:\s*"{re.escape(key)}".*?"values"\s*:\s*\{{(.*?)\}}',
                re.DOTALL,
            )
            match = pattern.search(raw_content)
            if match:
                val_block = '{' + match.group(1) + '}'
                try:
                    recovered_vals = json.loads(val_block)
                    if isinstance(recovered_vals, dict):
                        recovered_dims[key] = {'key': key, 'label': label, 'values': recovered_vals}
                except json.JSONDecodeError:
                    pass
        if recovered_dims:
            parsed = {
                'dimensions': list(recovered_dims.values()),
                'overall_summary': 'Comparison matrix assembled from retrieved paper evidence and extracted text.',
            }

    dimensions: list[dict] = []
    overall_summary = ''

    if parsed and isinstance(parsed.get('dimensions'), list):
        raw_map: dict[str, dict] = {}
        for item in parsed['dimensions']:
            if not isinstance(item, dict):
                continue
            item_key = str(item.get('key') or '').strip()
            item_label = str(item.get('label') or '').strip().lower()
            if item_key:
                raw_map[item_key] = item
            if item_label:
                raw_map[item_label] = item
        for key, label in COMPARISON_DIMENSIONS:
            item = raw_map.get(key) or raw_map.get(label.lower()) or {}
            raw_vals = item.get('values') if isinstance(item.get('values'), dict) else {}
            normalized_vals = {
                str(p['id']): str(
                    raw_vals.get(str(p['id'])) or 'Not reported in available text'
                ).strip()
                for p in compared_papers
            }
            dimensions.append({'key': key, 'label': label, 'values': normalized_vals})
        overall_summary = str(parsed.get('overall_summary') or '').strip()
        comparison_markdown = _build_comparison_markdown(
            compared_papers, dimensions, overall_summary, rag_sources
        )
    else:
        for key, label in COMPARISON_DIMENSIONS:
            dimensions.append(
                {
                    'key': key,
                    'label': label,
                    'values': {
                        str(p['id']): 'See overall summary below.'
                        for p in compared_papers
                    },
                }
            )
        raw_fallback = re.sub(r'```(?:json)?|```', '', completion['content']).strip()
        overall_summary = (
            'Structured table parsing was unavailable for this model response; see the raw synthesis text or retry comparison.'
            if raw_fallback.startswith('{')
            else raw_fallback
        )
        comparison_markdown = _build_comparison_markdown(
            compared_papers, dimensions, overall_summary, rag_sources
        )

    comparison_id = None
    if save:
        uid = get_current_user_id()
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO comparisons (
                user_id, paper_ids_json, paper_titles_json, focus, comparison_table_json,
                overall_summary, comparison_markdown, sources_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uid,
                json.dumps([p['id'] for p in compared_papers]),
                json.dumps([p['title'] for p in compared_papers]),
                focus_line,
                json.dumps(dimensions),
                overall_summary,
                comparison_markdown,
                json.dumps(rag_sources),
            ),
        )
        comparison_id = cursor.lastrowid
        db.commit()

    return {
        'id': comparison_id,
        'papers': compared_papers,
        'focus': focus_line,
        'dimensions': dimensions,
        'overall_summary': overall_summary,
        'sources': rag_sources,
        'comparison': comparison_markdown,
    }


def list_saved_comparisons(limit: int = 30, user_id: int | None = None) -> list[dict]:
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    bounded = max(1, min(int(limit), 100))
    if uid is not None:
        rows = db.execute(
            'SELECT * FROM comparisons WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?',
            (uid, bounded),
        ).fetchall()
    else:
        rows = db.execute(
            'SELECT * FROM comparisons ORDER BY created_at DESC, id DESC LIMIT ?',
            (bounded,),
        ).fetchall()
    results = []
    for row in rows:
        results.append(
            {
                'id': row['id'],
                'paper_ids': json.loads(row['paper_ids_json'] or '[]'),
                'paper_titles': json.loads(row['paper_titles_json'] or '[]'),
                'focus': row['focus'],
                'dimensions': json.loads(row['comparison_table_json'] or '[]'),
                'overall_summary': row['overall_summary'],
                'comparison': row['comparison_markdown'],
                'sources': json.loads(row['sources_json'] or '[]'),
                'created_at': row['created_at'],
            }
        )
    return results


def delete_comparison_by_id(comparison_id: int, user_id: int | None = None) -> bool:
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        row = db.execute(
            'SELECT id FROM comparisons WHERE id = ? AND user_id = ?',
            (comparison_id, uid),
        ).fetchone()
    else:
        row = db.execute('SELECT id FROM comparisons WHERE id = ?', (comparison_id,)).fetchone()
    if row is None:
        return False
    db.execute('DELETE FROM comparisons WHERE id = ?', (comparison_id,))
    db.commit()
    return True
