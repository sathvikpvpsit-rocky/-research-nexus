from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import get_config
from app.database.db import get_db
from app.schemas import (
    AiChatRequest,
    AiChatResponse,
    AiExploreTopicRequest,
    AiExploreTopicResponse,
    AiGenerateQuestionsRequest,
    AiGenerateQuestionsResponse,
    AiLiteratureRequest,
    AiLiteratureResponse,
    AiStatusResponse,
    AiSummarizeRequest,
    AiSummarizeResponse,
    PromptCatalogResponse,
)
from app.services.auth_service import require_current_user
from app.services.embedding_service import EmbeddingServiceError
from app.services.groq_service import (
    GroqServiceError,
    check_model_availability,
    create_chat_completion,
    is_groq_configured,
    list_live_chat_models,
    parse_json_object,
    sanitize_history,
    validate_text_input,
)
from app.services.paper_service import (
    get_paper_by_id,
    get_paper_extracted_text,
    log_activity_and_history,
)
from app.services.prompt_service import (
    build_prompt_metadata,
    get_few_shot_messages,
    get_technique_instruction,
    list_prompt_catalog,
    resolve_role,
    resolve_technique,
)
from app.services.rag_service import retrieve_rag_context
from app.services.vector_service import VectorStoreError

router = APIRouter(prefix='/api/ai', tags=['Generative AI'])

CHAT_SYSTEM_PROMPT = (
    'You are Research Nexus, an academic AI research assistant for university students and '
    'researchers. Provide rigorous, clear, well-structured explanations of research concepts, '
    'technical terminology, methodologies, and research directions. '
    'CRITICAL INTEGRITY RULE: Do NOT fabricate, invent, or guess academic citations, paper '
    'titles, author names, DOIs, or publication venues. If a claim requires literature '
    'verification, explicitly advise the user to verify against primary sources.'
)

SUMMARIZER_SYSTEM_PROMPT = (
    'You are an academic paper summarization engine. Summarize ONLY the text explicitly '
    'provided by the user. Never invent results, metrics, or citations not present in the text. '
    'If a requested section is not covered in the provided text, write '
    '"Not specified in the provided text." Return ONLY a valid raw JSON object (no markdown fences) '
    'with exactly these 7 string keys: research_objective, problem_statement, methodology, '
    'important_findings, conclusion, limitations, future_research_scope.'
)

TOPIC_EXPLORER_SYSTEM_PROMPT = (
    'You are an academic research topic mapping assistant. Analyze the requested research topic '
    'and return ONLY a valid raw JSON object (no markdown fences) with exactly these keys: '
    'topic_overview (string), '
    'key_concepts (array of concise strings), '
    'research_directions (array of concise strings), '
    'potential_research_questions (array of concise strings), '
    'related_keywords (array of concise strings), '
    'possible_challenges (array of concise strings). '
    'Do NOT fabricate fake paper citations or author references.'
)

QUESTIONS_SYSTEM_PROMPT = (
    'You are an academic research methodology advisor. Generate rigorous, original research '
    'questions suitable for B.Tech / graduate computer science research. Return ONLY a valid raw '
    'JSON object (no markdown fences) with key "questions", an array of objects each having '
    '"question", "rationale", and "approach". Do NOT fabricate references or citations.'
)

LITERATURE_SYSTEM_PROMPT = (
    'You are an academic literature synthesis assistant. Help the user structure literature '
    'reviews, compare methodological trade-offs, identify research gaps, and clarify technical '
    'terminology in clear academic prose. Do NOT fabricate academic citations, paper titles, '
    'authors, or DOIs.'
)


def _format_summary_markdown(sections: dict) -> str:
    labels = [
        ('research_objective', '1. Research Objective'),
        ('problem_statement', '2. Problem Statement'),
        ('methodology', '3. Methodology'),
        ('important_findings', '4. Important Findings'),
        ('conclusion', '5. Conclusion'),
        ('limitations', '6. Limitations'),
        ('future_research_scope', '7. Future Research Scope'),
    ]
    return '\n\n'.join(
        f"### {heading}\n{sections.get(key) or 'Not specified in the provided text.'}"
        for key, heading in labels
    )


def _as_string_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


@router.get('/prompts', response_model=PromptCatalogResponse, summary='List supported prompt engineering techniques and roles')
def handle_list_prompts():
    return list_prompt_catalog()


@router.get('/status', response_model=AiStatusResponse, summary='Check AI provider readiness and allowed models')
def handle_ai_status(model: str | None = Query(default=None)):
    try:
        if model:
            availability = check_model_availability(model)
        else:
            availability = {
                'model': get_config().get('GROQ_MODEL'),
                'configured': is_groq_configured(),
                'available': is_groq_configured(),
            }
        return {
            **availability,
            'allowed_models': list_live_chat_models(),
        }
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post('/chat', response_model=AiChatResponse, summary='Ask the RAG-grounded AI research assistant')
def handle_ai_chat(payload: AiChatRequest, _user: dict = Depends(require_current_user)):
    try:
        user_message = validate_text_input(payload.message, 'message')
        history = sanitize_history(payload.history)
        requested_model = payload.model
        raw_paper_id = payload.paper_id
        use_rag = bool(payload.use_rag)
        try:
            technique = resolve_technique(
                payload.prompt_technique,
                default='contextual' if use_rag else 'zero_shot',
            )
            role = resolve_role(payload.prompt_role, default='research_assistant')
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        strategy_guidance = get_technique_instruction(technique, role, 'assistant')
        few_shot_msgs = get_few_shot_messages('assistant', technique)

        paper_context = None
        paper_id = None
        system_messages = [
            {'role': 'system', 'content': f'{CHAT_SYSTEM_PROMPT}\n\n{strategy_guidance}'}
        ]

        if raw_paper_id is not None and str(raw_paper_id).strip() != '':
            try:
                paper_id = int(raw_paper_id)
            except (TypeError, ValueError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail='paper_id must be a valid integer.',
                ) from exc

            paper = get_paper_by_id(paper_id, get_config()['UPLOAD_FOLDER'])
            if paper is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f'Paper with id {paper_id} was not found.',
                )

            paper_context = {
                'id': paper['id'],
                'title': paper['title'],
                'has_abstract': bool(paper['abstract']),
                'processing_status': paper.get('processing_status', 'pending'),
                'page_count': paper.get('page_count', 0),
            }
            abstract_note = (
                f"Abstract/Notes:\n{paper['abstract']}"
                if paper['abstract']
                else 'No abstract was manually entered for this paper.'
            )
            system_messages.append(
                {
                    'role': 'system',
                    'content': (
                        f"Selected library paper metadata:\n"
                        f"Title: {paper['title']}\n"
                        f"Authors: {paper['authors']}\n"
                        f"Year: {paper.get('publication_year')}\n"
                        f"Journal: {paper.get('journal', '')}\n"
                        f"{abstract_note}"
                    ),
                }
            )

        rag_result = {
            'grounded': False,
            'evidence_status': 'disabled',
            'sources': [],
            'context_block': '',
        }
        if use_rag:
            try:
                rag_result = retrieve_rag_context(user_message, paper_id=paper_id)
            except (EmbeddingServiceError, VectorStoreError):
                rag_result['evidence_status'] = 'retrieval_unavailable'

        if rag_result['grounded']:
            system_messages.append(
                {
                    'role': 'system',
                    'content': (
                        f"{rag_result['context_block']}\n\n"
                        'GROUNDING INSTRUCTIONS:\n'
                        '1. Structure your answer clearly with two distinct sections when applicable: '
                        '"### Evidence from Your Uploaded Papers" and "### General Academic Context".\n'
                        '2. In the evidence section, cite ONLY the exact retrieved paper titles and page '
                        'numbers using [Title, p. X].\n'
                        '3. Never invent page numbers, quotes, or paper titles not present in the sources above.'
                    ),
                }
            )
        elif rag_result['evidence_status'] in ('no_relevant_evidence', 'no_indexed_papers'):
            note = (
                'No uploaded papers are currently indexed for passage retrieval.'
                if rag_result['evidence_status'] == 'no_indexed_papers'
                else 'No directly relevant passages were found in the uploaded library papers for this query.'
            )
            system_messages.append(
                {
                    'role': 'system',
                    'content': (
                        f'RETRIEVAL STATUS: {note} '
                        'State this honestly up front in one brief sentence, then provide a helpful '
                        'general academic explanation without fabricating any document citations or page numbers.'
                    ),
                }
            )

        messages = system_messages + few_shot_msgs + history + [{'role': 'user', 'content': user_message}]
        result = create_chat_completion(
            messages=messages,
            model=requested_model,
            temperature=0.35,
            max_tokens=1600,
        )

        db = get_db()
        preview = user_message[:80] + ('...' if len(user_message) > 80 else '')
        log_activity_and_history(
            action='assistant',
            description=f'AI Assistant [{technique}] ({result["model"]}): {preview}',
            activity_type='ai_chat',
        )
        db.commit()

        return {
            'answer': result['content'],
            'model': result['model'],
            'usage': result['usage'],
            'paper_context': paper_context,
            'sources': rag_result['sources'],
            'grounded': rag_result['grounded'],
            'evidence_status': rag_result['evidence_status'],
            'prompt_metadata': build_prompt_metadata(technique, role),
        }
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post('/summarize', response_model=AiSummarizeResponse, summary='Generate structured 7-section academic summary')
def handle_ai_summarize(payload: AiSummarizeRequest, _user: dict = Depends(require_current_user)):
    try:
        raw_text = payload.text
        raw_paper_id = payload.paper_id
        mode = validate_text_input(payload.mode or 'structured', 'mode', required=False, max_chars=64)
        requested_model = payload.model
        try:
            technique = resolve_technique(payload.prompt_technique, default='structured')
            role = resolve_role(payload.prompt_role, default='academic_researcher')
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        paper_title = None
        text_source = 'extracted_text'
        if isinstance(raw_text, str) and raw_text.strip():
            source_text = validate_text_input(raw_text, 'text')
        elif raw_paper_id is not None and str(raw_paper_id).strip() != '':
            try:
                paper_id = int(raw_paper_id)
            except (TypeError, ValueError) as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail='paper_id must be a valid integer.',
                ) from exc

            paper = get_paper_by_id(paper_id, get_config()['UPLOAD_FOLDER'])
            if paper is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f'Paper with id {paper_id} was not found.',
                )

            paper_title = paper['title']
            extracted = get_paper_extracted_text(paper_id)
            abstract = (paper.get('abstract') or '').strip()

            if len(extracted) >= 40:
                max_chars = int(get_config().get('AI_MAX_PROMPT_CHARS', 24000))
                source_text = extracted[:max_chars]
                text_source = 'extracted_pdf'
            elif len(abstract) >= 30:
                source_text = validate_text_input(abstract, 'abstract')
                text_source = 'paper_abstract'
            else:
                reason = (
                    'No selectable text could be extracted from this PDF (it may be scanned or image-only), '
                    'and no abstract is stored. Please paste extracted paper text to summarize.'
                    if paper.get('processing_status') == 'scanned_no_text'
                    else 'This paper does not have extracted text or a stored abstract yet. Please paste '
                    'extracted paper text to summarize.'
                )
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=reason)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    'Extracted paper text is required for summarization. Paste extracted '
                    'paper text or select a paper with a stored abstract.'
                ),
            )

        if len(source_text) < 40:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='Please provide at least 40 characters of extracted paper text to summarize.',
            )

        strategy_guidance = get_technique_instruction(technique, role, 'summarizer')
        few_shot_msgs = get_few_shot_messages('summarizer', technique)
        messages = [
            {'role': 'system', 'content': f'{SUMMARIZER_SYSTEM_PROMPT}\n\n{strategy_guidance}'},
            *few_shot_msgs,
            {
                'role': 'user',
                'content': (
                    f"Summary focus mode: {mode or 'structured'}\n"
                    + (f"Paper title: {paper_title}\n" if paper_title else '')
                    + f"\nExtracted paper text:\n{source_text}"
                ),
            },
        ]

        result = create_chat_completion(
            messages=messages,
            model=requested_model,
            temperature=0.2,
            max_tokens=2200,
        )

        parsed = parse_json_object(result['content'])
        required_keys = [
            'research_objective',
            'problem_statement',
            'methodology',
            'important_findings',
            'conclusion',
            'limitations',
            'future_research_scope',
        ]
        if parsed:
            sections = {
                key: str(parsed.get(key) or 'Not specified in the provided text.').strip()
                for key in required_keys
            }
            formatted = _format_summary_markdown(sections)
        else:
            sections = {key: 'See formatted summary.' for key in required_keys}
            formatted = result['content']

        db = get_db()
        log_activity_and_history(
            action='summary',
            description=f'AI Paper Summary ({result["model"]}): {paper_title or "Extracted text excerpt"}',
            activity_type='ai_summarize',
        )
        db.commit()

        return {
            'sections': sections,
            'summary': formatted,
            'text_source': text_source,
            'paper_title': paper_title,
            'model': result['model'],
            'usage': result['usage'],
            'prompt_metadata': build_prompt_metadata(technique, role),
        }
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post('/explore-topic', response_model=AiExploreTopicResponse, summary='Map concepts, directions, and research questions for a topic')
def handle_ai_explore_topic(payload: AiExploreTopicRequest, _user: dict = Depends(require_current_user)):
    try:
        topic = validate_text_input(payload.topic, 'topic', max_chars=500)
        focus = validate_text_input(payload.focus, 'focus', required=False, max_chars=1000)
        requested_model = payload.model
        try:
            technique = resolve_technique(payload.prompt_technique, default='structured')
            role = resolve_role(payload.prompt_role, default='academic_researcher')
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        user_prompt = f'Research topic: {topic}'
        if focus:
            user_prompt += f'\nSpecific focus: {focus}'

        strategy_guidance = get_technique_instruction(technique, role, 'topic_explorer')
        few_shot_msgs = get_few_shot_messages('topic_explorer', technique)

        result = create_chat_completion(
            messages=[
                {'role': 'system', 'content': f'{TOPIC_EXPLORER_SYSTEM_PROMPT}\n\n{strategy_guidance}'},
                *few_shot_msgs,
                {'role': 'user', 'content': user_prompt},
            ],
            model=requested_model,
            temperature=0.35,
            max_tokens=2200,
        )

        parsed = parse_json_object(result['content']) or {}
        overview = str(parsed.get('topic_overview') or result['content']).strip()
        response_data = {
            'topic': topic,
            'topic_overview': overview,
            'key_concepts': _as_string_list(parsed.get('key_concepts')),
            'research_directions': _as_string_list(parsed.get('research_directions')),
            'potential_research_questions': _as_string_list(
                parsed.get('potential_research_questions')
            ),
            'related_keywords': _as_string_list(parsed.get('related_keywords')),
            'possible_challenges': _as_string_list(parsed.get('possible_challenges')),
            'model': result['model'],
            'usage': result['usage'],
            'prompt_metadata': build_prompt_metadata(technique, role),
        }

        db = get_db()
        log_activity_and_history(
            action='topic',
            description=f'AI Topic Exploration ({result["model"]}): {topic}',
            activity_type='ai_topic',
        )
        db.commit()

        return response_data
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post('/generate-questions', response_model=AiGenerateQuestionsResponse, summary='Generate academic research questions')
def handle_ai_generate_questions(
    payload: AiGenerateQuestionsRequest,
    _user: dict = Depends(require_current_user),
):
    try:
        topic_or_text = validate_text_input(payload.topic, 'topic', max_chars=8000)
        level = validate_text_input(
            payload.level or 'undergraduate/graduate',
            'level',
            required=False,
            max_chars=100,
        )
        count = int(payload.count)
        if count < 1 or count > 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='count must be between 1 and 10.',
            )

        requested_model = payload.model
        try:
            technique = resolve_technique(payload.prompt_technique, default='structured')
            role = resolve_role(payload.prompt_role, default='methodology_expert')
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        strategy_guidance = get_technique_instruction(technique, role, 'questions')
        few_shot_msgs = get_few_shot_messages('questions', technique)

        result = create_chat_completion(
            messages=[
                {'role': 'system', 'content': f'{QUESTIONS_SYSTEM_PROMPT}\n\n{strategy_guidance}'},
                *few_shot_msgs,
                {
                    'role': 'user',
                    'content': (
                        f'Generate {count} focused academic research questions for level "{level}" '
                        f'based on:\n{topic_or_text}'
                    ),
                },
            ],
            model=requested_model,
            temperature=0.4,
            max_tokens=2000,
        )

        parsed = parse_json_object(result['content']) or {}
        questions = parsed.get('questions')
        if not isinstance(questions, list):
            questions = [{'question': result['content'], 'rationale': '', 'approach': ''}]

        db = get_db()
        log_activity_and_history(
            action='assistant',
            description=f'Generated {len(questions)} research questions [{technique}] ({result["model"]})',
            activity_type='ai_questions',
        )
        db.commit()

        return {
            'topic': topic_or_text[:120],
            'questions': questions,
            'model': result['model'],
            'usage': result['usage'],
            'prompt_metadata': build_prompt_metadata(technique, role),
        }
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post('/literature-assistant', response_model=AiLiteratureResponse, summary='Synthesize literature reviews and methodology comparisons')
def handle_ai_literature_assistant(
    payload: AiLiteratureRequest,
    _user: dict = Depends(require_current_user),
):
    try:
        query = validate_text_input(payload.query, 'query')
        task_type = validate_text_input(
            payload.task_type or 'synthesis',
            'task_type',
            required=False,
            max_chars=100,
        )
        context_text = validate_text_input(
            payload.context_text,
            'context_text',
            required=False,
        )
        requested_model = payload.model

        user_content = f'Task type: {task_type}\nRequest: {query}'
        if context_text:
            user_content += f'\n\nUser-provided excerpts:\n{context_text}'

        result = create_chat_completion(
            messages=[
                {'role': 'system', 'content': LITERATURE_SYSTEM_PROMPT},
                {'role': 'user', 'content': user_content},
            ],
            model=requested_model,
            temperature=0.3,
            max_tokens=1600,
        )

        db = get_db()
        log_activity_and_history(
            action='assistant',
            description=f'Literature Assistant ({task_type}, {result["model"]})',
            activity_type='ai_literature',
        )
        db.commit()

        return {
            'response': result['content'],
            'task_type': task_type,
            'model': result['model'],
            'usage': result['usage'],
        }
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
