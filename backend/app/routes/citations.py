from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.database.db import get_db
from app.schemas import (
    CitationCreateRequest,
    CitationListResponse,
    CitationSingleResponse,
    DeleteMessageResponse,
)
from app.services.auth_service import require_current_user
from app.services.paper_service import log_activity_and_history

router = APIRouter(
    prefix='/api/citations',
    tags=['Citations'],
    dependencies=[Depends(require_current_user)],
)

VALID_STYLES = {'APA', 'IEEE', 'MLA', 'BibTeX'}


@router.get('', response_model=CitationListResponse, summary='List saved academic citations')
def handle_list_citations(
    paper_id: str | None = Query(default=None),
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    parsed_paper_id = None
    if paper_id is not None and paper_id.strip() != '':
        try:
            parsed_paper_id = int(paper_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='paper_id must be a valid integer.',
            ) from exc

    if parsed_paper_id is not None:
        rows = db.execute(
            """
            SELECT c.id, c.paper_id, c.citation_style, c.citation_text, c.created_at,
                   p.title AS paper_title
            FROM citations c
            LEFT JOIN papers p ON c.paper_id = p.id
            WHERE c.user_id = ? AND c.paper_id = ?
            ORDER BY c.created_at DESC, c.id DESC
            """,
            (uid, parsed_paper_id),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT c.id, c.paper_id, c.citation_style, c.citation_text, c.created_at,
                   p.title AS paper_title
            FROM citations c
            LEFT JOIN papers p ON c.paper_id = p.id
            WHERE c.user_id = ?
            ORDER BY c.created_at DESC, c.id DESC
            """,
            (uid,),
        ).fetchall()

    citations = [dict(row) for row in rows]
    return {'citations': citations, 'count': len(citations)}


@router.post(
    '',
    response_model=CitationSingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Create and save a citation record',
)
def handle_create_citation(
    payload: CitationCreateRequest,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    style = payload.citation_style.strip()
    text = payload.citation_text.strip()
    raw_paper_id = payload.paper_id

    if style not in VALID_STYLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='citation_style must be one of APA, IEEE, MLA, or BibTeX.',
        )

    db = get_db()
    paper_id = None
    if raw_paper_id is not None and str(raw_paper_id).strip() != '':
        try:
            paper_id = int(raw_paper_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='paper_id must be a valid integer.',
            ) from exc

        paper = db.execute(
            'SELECT id FROM papers WHERE id = ? AND user_id = ?',
            (paper_id, uid),
        ).fetchone()
        if paper is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Referenced paper with id {paper_id} was not found.',
            )

    cursor = db.execute(
        """
        INSERT INTO citations (user_id, paper_id, citation_style, citation_text)
        VALUES (?, ?, ?, ?)
        """,
        (uid, paper_id, style, text),
    )
    citation_id = cursor.lastrowid
    log_activity_and_history(
        action='citation',
        description=f'Saved {style} citation',
        activity_type='citation',
        user_id=uid,
    )
    db.commit()

    created = db.execute(
        """
        SELECT c.id, c.paper_id, c.citation_style, c.citation_text, c.created_at,
               p.title AS paper_title
        FROM citations c
        LEFT JOIN papers p ON c.paper_id = p.id
        WHERE c.id = ? AND c.user_id = ?
        """,
        (citation_id, uid),
    ).fetchone()
    return {'citation': dict(created)}


@router.delete(
    '/{citation_id}',
    response_model=DeleteMessageResponse,
    summary='Delete a saved citation by ID',
)
def handle_delete_citation(
    citation_id: int,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    row = db.execute(
        'SELECT id, citation_style FROM citations WHERE id = ? AND user_id = ?',
        (citation_id, uid),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Citation with id {citation_id} was not found.',
        )

    db.execute('DELETE FROM citations WHERE id = ? AND user_id = ?', (citation_id, uid))
    log_activity_and_history(
        action='citation',
        description=f"Deleted {row['citation_style']} citation (id={citation_id})",
        activity_type='citation_delete',
        user_id=uid,
    )
    db.commit()
    return {'message': 'Citation deleted successfully.', 'id': citation_id}
