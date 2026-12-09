from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import get_config
from app.database.db import get_db
from app.schemas import (
    CompareRequest,
    CompareResponse,
    DeleteMessageResponse,
    DiscoverResponse,
    InsightsRequest,
    InsightsResponse,
    RecommendRequest,
    RecommendResponse,
    SavedComparisonListResponse,
    SemanticSearchRequest,
    SemanticSearchResponse,
)
from app.services.auth_service import require_current_user
from app.services.embedding_service import EmbeddingServiceError
from app.services.groq_service import GroqServiceError
from app.services.paper_service import ValidationError, list_papers, log_activity_and_history
from app.services.rag_service import (
    compare_paper_methodologies,
    delete_comparison_by_id,
    extract_research_insights,
    list_saved_comparisons,
    recommend_papers,
    semantic_search,
)
from app.services.vector_service import VectorStoreError

router = APIRouter(
    prefix='/api',
    tags=['Discovery & RAG'],
    dependencies=[Depends(require_current_user)],
)


def _sort_library_papers(items: list[dict], sort_by: str) -> list[dict]:
    key = (sort_by or 'newest').strip().lower()
    if key == 'oldest':
        return sorted(items, key=lambda p: (int(p.get('publication_year') or 9999), p.get('id') or 0))
    if key == 'title':
        return sorted(items, key=lambda p: (p.get('title') or '').lower())
    if key == 'year_desc':
        return sorted(items, key=lambda p: (int(p.get('publication_year') or 0), p.get('id') or 0), reverse=True)
    return items


@router.get('/discover', response_model=DiscoverResponse, summary='Search semantic passages and library metadata')
def handle_discover(
    q: str = Query(default=''),
    year: str = Query(default='all'),
    scope: str = Query(default='all'),
    sort: str = Query(default='newest'),
    status_filter: str = Query(default='all', alias='status'),
    paper_id: str | None = Query(default=None),
    top_k: str | None = Query(default=None),
):
    query = q.strip()
    clean_year = year.strip() or 'all'
    clean_scope = scope.strip().lower() or 'all'
    sort_by = sort.strip().lower() or 'newest'
    clean_status = status_filter.strip().lower() or 'all'

    parsed_paper_id = None
    if paper_id is not None and paper_id.strip() != '':
        try:
            parsed_paper_id = int(paper_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='paper_id must be a valid integer.',
            ) from exc

    parsed_top_k = None
    if top_k is not None and top_k.strip() != '':
        try:
            parsed_top_k = int(top_k)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='top_k must be a valid integer.',
            ) from exc

    try:
        library_matches = list_papers(
            upload_folder=get_config()['UPLOAD_FOLDER'],
            query=query,
            year=clean_year,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if clean_status == 'indexed':
        library_matches = [p for p in library_matches if p.get('processing_status') == 'indexed']
    elif clean_status == 'needs_attention':
        library_matches = [p for p in library_matches if p.get('processing_status') != 'indexed']

    library_matches = _sort_library_papers(library_matches, sort_by)

    semantic_results = []
    indexed_papers_count = 0
    semantic_warning = None

    if query and clean_scope != 'local':
        try:
            search_data = semantic_search(
                query=query,
                top_k=parsed_top_k,
                paper_id=parsed_paper_id,
                year=clean_year,
            )
            semantic_results = search_data['results']
            indexed_papers_count = search_data['indexed_papers_count']
        except (EmbeddingServiceError, VectorStoreError) as exc:
            semantic_warning = exc.message
        except ValidationError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if query:
        db = get_db()
        log_activity_and_history(
            action='search',
            description=f'Searched research: "{query[:80]}"',
            activity_type='semantic_search' if clean_scope != 'local' else 'search',
        )
        db.commit()

    return {
        'query': query,
        'results': semantic_results,
        'library_matches': library_matches,
        'count': len(semantic_results),
        'indexed_papers_count': indexed_papers_count,
        'semantic_warning': semantic_warning,
    }


@router.post('/search/semantic', response_model=SemanticSearchResponse, summary='Run direct semantic chunk vector search')
def handle_semantic_search(payload: SemanticSearchRequest):
    query = payload.query.strip()
    year = (payload.year or 'all').strip()
    raw_paper_id = payload.paper_id

    paper_id = None
    if raw_paper_id is not None and str(raw_paper_id).strip() != '':
        try:
            paper_id = int(raw_paper_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='paper_id must be a valid integer.',
            ) from exc

    try:
        return semantic_search(
            query=query,
            top_k=int(payload.top_k) if payload.top_k is not None else None,
            paper_id=paper_id,
            year=year,
        )
    except (EmbeddingServiceError, VectorStoreError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post('/discover/recommend', response_model=RecommendResponse, summary='Recommend library papers and related research directions')
def handle_discover_recommend(payload: RecommendRequest):
    query = payload.query.strip()
    year = (payload.year or 'all').strip()
    sort_by = (payload.sort or 'relevance').strip().lower()
    status_filter = (payload.status or 'all').strip().lower()
    model = (payload.model or '').strip() or None

    try:
        data = recommend_papers(
            query=query,
            year=year,
            sort=sort_by,
            status_filter=status_filter,
            top_k=int(payload.top_k),
            model=model,
        )
        db = get_db()
        log_activity_and_history(
            action='recommend_papers',
            description=f'Recommended library papers for: "{query[:80]}"',
            activity_type='discovery',
        )
        db.commit()
        return data
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except (EmbeddingServiceError, VectorStoreError, GroqServiceError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post('/discover/insights', response_model=InsightsResponse, summary='Identify grounded concepts and AI-synthesized research gaps')
def handle_discover_insights(payload: InsightsRequest):
    query = (payload.query or '').strip()
    year = (payload.year or 'all').strip()
    model = (payload.model or '').strip() or None

    try:
        data = extract_research_insights(
            query=query,
            paper_ids=payload.paper_ids,
            year=year,
            model=model,
            prompt_technique=payload.prompt_technique,
            prompt_role=payload.prompt_role,
        )
        db = get_db()
        log_activity_and_history(
            action='research_insights',
            description=f'Extracted concepts & gaps for: "{(query or "selected papers")[:80]}"',
            activity_type='discovery',
        )
        db.commit()
        return data
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except (EmbeddingServiceError, VectorStoreError, GroqServiceError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post('/discover/compare', response_model=CompareResponse, summary='Compare methodologies across 2 to 4 library papers')
def handle_discover_compare(payload: CompareRequest):
    focus = (payload.focus or '').strip()
    model = (payload.model or '').strip() or None

    try:
        data = compare_paper_methodologies(
            paper_ids=payload.paper_ids,
            focus=focus,
            model=model,
        )
        db = get_db()
        titles = ', '.join(p['title'][:30] for p in data['papers'][:3])
        log_activity_and_history(
            action='compare_papers',
            description=f'Compared methodologies across {len(data["papers"])} papers: {titles}',
            activity_type='comparison',
        )
        db.commit()
        return data
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GroqServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get('/discover/comparisons', response_model=SavedComparisonListResponse, summary='List saved multi-paper comparisons')
def handle_list_comparisons(limit: int = Query(default=30, ge=1, le=100)):
    items = list_saved_comparisons(limit=limit)
    return {'comparisons': items, 'count': len(items)}


@router.delete('/discover/comparisons/{comparison_id}', response_model=DeleteMessageResponse, summary='Delete a saved comparison')
def handle_delete_comparison(comparison_id: int):
    deleted = delete_comparison_by_id(comparison_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Comparison with id {comparison_id} was not found.',
        )
    return {'message': 'Comparison deleted successfully.', 'id': comparison_id}
