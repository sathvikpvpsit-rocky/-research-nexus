from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import get_config
from app.routes.ai import CHAT_SYSTEM_PROMPT
from app.schemas import (
    DeleteMessageResponse,
    EvaluationCreateRequest,
    EvaluationListResponse,
    EvaluationMetricInfo,
    EvaluationRunRagRequest,
    EvaluationSingleResponse,
)
from app.services.auth_service import require_current_user
from app.services.embedding_service import EmbeddingServiceError
from app.services.evaluation_service import (
    METRIC_DEFINITIONS,
    EvaluationServiceError,
    delete_evaluation_by_id,
    evaluate_and_store_response,
    list_evaluations,
)
from app.services.groq_service import GroqServiceError, create_chat_completion
from app.services.paper_service import ValidationError, get_paper_by_id
from app.services.prompt_service import (
    get_few_shot_messages,
    get_technique_instruction,
    resolve_role,
    resolve_technique,
)
from app.services.rag_service import retrieve_rag_context
from app.services.vector_service import VectorStoreError

router = APIRouter(prefix='/api/evaluations', tags=['Evaluation'])


@router.get('/metrics', response_model=list[EvaluationMetricInfo], summary='Get RAG evaluation metric definitions')
def handle_list_metrics():
    return METRIC_DEFINITIONS


@router.get('', response_model=EvaluationListResponse, summary='List stored AI & RAG evaluations')
def handle_list_evaluations(
    limit: int = Query(default=50, ge=1, le=200),
    _user: dict = Depends(require_current_user),
):
    items = list_evaluations(limit=limit)
    return {'evaluations': items, 'count': len(items), 'metrics': METRIC_DEFINITIONS}


@router.post(
    '',
    response_model=EvaluationSingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Evaluate an AI response across 6 RAG metrics and store in SQLite3',
)
def handle_create_evaluation(
    payload: EvaluationCreateRequest,
    _user: dict = Depends(require_current_user),
):
    if payload.paper_id is not None:
        paper = get_paper_by_id(payload.paper_id, get_config()['UPLOAD_FOLDER'])
        if paper is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Paper with id {payload.paper_id} was not found.',
            )

    try:
        record = evaluate_and_store_response(
            question=payload.question,
            answer=payload.answer,
            contexts=payload.contexts,
            reference_answer=payload.reference_answer,
            paper_id=payload.paper_id,
            prompt_technique=payload.prompt_technique,
            model=payload.model,
            auto_retrieve_if_empty=payload.auto_retrieve,
        )
        return {'evaluation': record}
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EvaluationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    '/run-rag',
    response_model=EvaluationSingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Generate a live RAG answer and immediately evaluate all 6 quality metrics',
)
def handle_run_and_evaluate_rag(
    payload: EvaluationRunRagRequest,
    _user: dict = Depends(require_current_user),
):
    clean_q = payload.question.strip()
    if not clean_q:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='question is required.',
        )

    if payload.paper_id is not None:
        paper = get_paper_by_id(payload.paper_id, get_config()['UPLOAD_FOLDER'])
        if paper is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Paper with id {payload.paper_id} was not found.',
            )

    try:
        technique = resolve_technique(payload.prompt_technique, default='contextual')
        role = resolve_role(payload.prompt_role, default='research_assistant')
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    rag_result = {'grounded': False, 'evidence_status': 'no_indexed_papers', 'sources': [], 'context_block': ''}
    try:
        rag_result = retrieve_rag_context(clean_q, paper_id=payload.paper_id)
    except (EmbeddingServiceError, VectorStoreError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    strategy = get_technique_instruction(technique, role, 'assistant')
    system_msgs = [{'role': 'system', 'content': f'{CHAT_SYSTEM_PROMPT}\n\n{strategy}'}]
    if rag_result['grounded']:
        system_msgs.append(
            {
                'role': 'system',
                'content': (
                    f"{rag_result['context_block']}\n\n"
                    'Cite ONLY the exact retrieved paper titles and page numbers as [Title, p. X].'
                ),
            }
        )
    few_shot_msgs = get_few_shot_messages('assistant', technique)

    try:
        gen_result = create_chat_completion(
            messages=system_msgs + few_shot_msgs + [{'role': 'user', 'content': clean_q}],
            model=payload.model,
            temperature=0.25,
            max_tokens=1400,
        )
        record = evaluate_and_store_response(
            question=clean_q,
            answer=gen_result['content'],
            contexts=rag_result.get('sources', []),
            reference_answer=payload.reference_answer,
            paper_id=payload.paper_id,
            prompt_technique=technique,
            model=payload.model,
            auto_retrieve_if_empty=False,
        )
        return {'evaluation': record}
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EvaluationServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.delete(
    '/{evaluation_id}',
    response_model=DeleteMessageResponse,
    summary='Delete a stored evaluation record',
)
def handle_delete_evaluation(
    evaluation_id: int,
    _user: dict = Depends(require_current_user),
):
    deleted = delete_evaluation_by_id(evaluation_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Evaluation with id {evaluation_id} was not found.',
        )
    return {'message': 'Evaluation deleted successfully.', 'id': evaluation_id}
