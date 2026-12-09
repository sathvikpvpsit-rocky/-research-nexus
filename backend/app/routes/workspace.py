import json

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import get_config
from app.database.db import get_db
from app.schemas import (
    DeleteMessageResponse,
    ResearchFindingCreateRequest,
    ResearchFindingListResponse,
    ResearchFindingSingleResponse,
    SavedSummaryCreateRequest,
    SavedSummaryListResponse,
    SavedSummarySingleResponse,
    WorkspaceOverviewResponse,
)
from app.services.auth_service import require_current_user
from app.services.paper_service import log_activity_and_history, serialize_paper

router = APIRouter(
    prefix='/api/workspace',
    tags=['Personal Workspace'],
    dependencies=[Depends(require_current_user)],
)


def _serialize_summary_row(row) -> dict:
    try:
        sections = json.loads(row['sections_json'] or '{}')
    except json.JSONDecodeError:
        sections = {}
    return {
        'id': row['id'],
        'user_id': row['user_id'],
        'paper_id': row['paper_id'],
        'paper_title': row['paper_title'],
        'summary_mode': row['summary_mode'],
        'summary_markdown': row['summary_markdown'],
        'sections': sections,
        'text_source': row['text_source'],
        'created_at': row['created_at'],
    }


def _serialize_finding_row(row) -> dict:
    return {
        'id': row['id'],
        'user_id': row['user_id'],
        'paper_id': row['paper_id'],
        'paper_title': row['paper_title'] if 'paper_title' in row.keys() else None,
        'title': row['title'],
        'finding_text': row['finding_text'],
        'topic': row['topic'] or '',
        'source_reference': row['source_reference'] or '',
        'created_at': row['created_at'],
    }


@router.get('/overview', response_model=WorkspaceOverviewResponse, summary='Get personal workspace overview')
def handle_workspace_overview(current_user: dict = Depends(require_current_user)):
    uid = current_user['id']
    db = get_db()
    upload_folder = get_config()['UPLOAD_FOLDER']

    counts = {
        'papers': db.execute('SELECT COUNT(*) FROM papers WHERE user_id = ?', (uid,)).fetchone()[0],
        'indexed_papers': db.execute(
            "SELECT COUNT(*) FROM papers WHERE user_id = ? AND processing_status = 'indexed'",
            (uid,),
        ).fetchone()[0],
        'summaries': db.execute(
            'SELECT COUNT(*) FROM saved_summaries WHERE user_id = ?', (uid,)
        ).fetchone()[0],
        'findings': db.execute(
            'SELECT COUNT(*) FROM research_findings WHERE user_id = ?', (uid,)
        ).fetchone()[0],
        'citations': db.execute(
            'SELECT COUNT(*) FROM citations WHERE user_id = ?', (uid,)
        ).fetchone()[0],
        'comparisons': db.execute(
            'SELECT COUNT(*) FROM comparisons WHERE user_id = ?', (uid,)
        ).fetchone()[0],
        'evaluations': db.execute(
            'SELECT COUNT(*) FROM evaluations WHERE user_id = ?', (uid,)
        ).fetchone()[0],
        'history': db.execute(
            'SELECT COUNT(*) FROM research_history WHERE user_id = ?', (uid,)
        ).fetchone()[0],
    }

    summary_rows = db.execute(
        'SELECT * FROM saved_summaries WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 10',
        (uid,),
    ).fetchall()
    finding_rows = db.execute(
        """
        SELECT f.*, p.title AS paper_title
        FROM research_findings f
        LEFT JOIN papers p ON f.paper_id = p.id
        WHERE f.user_id = ?
        ORDER BY f.created_at DESC, f.id DESC
        LIMIT 10
        """,
        (uid,),
    ).fetchall()
    recent_paper_rows = db.execute(
        'SELECT * FROM papers WHERE user_id = ? ORDER BY upload_date DESC, id DESC LIMIT 5',
        (uid,),
    ).fetchall()
    recent_activity_rows = db.execute(
        'SELECT id, activity_type, description, created_at FROM activities WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 8',
        (uid,),
    ).fetchall()

    return {
        'user': current_user,
        'counts': counts,
        'saved_summaries': [_serialize_summary_row(r) for r in summary_rows],
        'research_findings': [_serialize_finding_row(r) for r in finding_rows],
        'recent_papers': [serialize_paper(r, upload_folder) for r in recent_paper_rows],
        'recent_activities': [dict(r) for r in recent_activity_rows],
    }


@router.get('/summaries', response_model=SavedSummaryListResponse, summary='List personal saved summaries')
def handle_list_summaries(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    rows = db.execute(
        'SELECT * FROM saved_summaries WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?',
        (uid, limit),
    ).fetchall()
    items = [_serialize_summary_row(r) for r in rows]
    return {'summaries': items, 'count': len(items)}


@router.post(
    '/summaries',
    response_model=SavedSummarySingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Save a paper summary to personal workspace',
)
def handle_save_summary(
    payload: SavedSummaryCreateRequest,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    paper_id = payload.paper_id
    if paper_id is not None:
        owned = db.execute(
            'SELECT id FROM papers WHERE id = ? AND user_id = ?',
            (paper_id, uid),
        ).fetchone()
        if owned is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Paper with id {paper_id} was not found.',
            )

    clean_md = payload.summary_markdown.strip()
    if not clean_md:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='summary_markdown is required.',
        )

    cursor = db.execute(
        """
        INSERT INTO saved_summaries (
            user_id, paper_id, paper_title, summary_mode, summary_markdown, sections_json, text_source
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            paper_id,
            (payload.paper_title or 'Extracted Text Excerpt').strip(),
            (payload.summary_mode or 'structured').strip(),
            clean_md,
            json.dumps(payload.sections or {}),
            (payload.text_source or 'extracted_text').strip(),
        ),
    )
    summary_id = cursor.lastrowid
    log_activity_and_history(
        action='summary',
        description=f"Saved summary: {(payload.paper_title or 'Excerpt')[:60]}",
        activity_type='saved_summary',
        user_id=uid,
    )
    db.commit()
    row = db.execute('SELECT * FROM saved_summaries WHERE id = ?', (summary_id,)).fetchone()
    return {'summary': _serialize_summary_row(row)}


@router.delete('/summaries/{summary_id}', response_model=DeleteMessageResponse, summary='Delete a personal saved summary')
def handle_delete_summary(
    summary_id: int,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    row = db.execute(
        'SELECT id FROM saved_summaries WHERE id = ? AND user_id = ?',
        (summary_id, uid),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Summary with id {summary_id} was not found.',
        )
    db.execute('DELETE FROM saved_summaries WHERE id = ? AND user_id = ?', (summary_id, uid))
    db.commit()
    return {'message': 'Saved summary deleted successfully.', 'id': summary_id}


@router.get('/findings', response_model=ResearchFindingListResponse, summary='List personal saved research findings')
def handle_list_findings(
    q: str = Query(default=''),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    sql = """
        SELECT f.*, p.title AS paper_title
        FROM research_findings f
        LEFT JOIN papers p ON f.paper_id = p.id
        WHERE f.user_id = ?
    """
    params: list = [uid]
    if q.strip():
        like = f'%{q.strip()}%'
        sql += ' AND (f.title LIKE ? OR f.finding_text LIKE ? OR f.topic LIKE ?)'
        params.extend([like, like, like])
    sql += ' ORDER BY f.created_at DESC, f.id DESC LIMIT ?'
    params.append(limit)
    rows = db.execute(sql, params).fetchall()
    items = [_serialize_finding_row(r) for r in rows]
    return {'findings': items, 'count': len(items)}


@router.post(
    '/findings',
    response_model=ResearchFindingSingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Save a research finding to personal workspace',
)
def handle_create_finding(
    payload: ResearchFindingCreateRequest,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    paper_id = payload.paper_id
    if paper_id is not None:
        owned = db.execute(
            'SELECT id FROM papers WHERE id = ? AND user_id = ?',
            (paper_id, uid),
        ).fetchone()
        if owned is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f'Paper with id {paper_id} was not found.',
            )

    title = payload.title.strip()
    finding_text = payload.finding_text.strip()
    if not title or not finding_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='title and finding_text are required.',
        )

    cursor = db.execute(
        """
        INSERT INTO research_findings (user_id, paper_id, title, finding_text, topic, source_reference)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            uid,
            paper_id,
            title,
            finding_text,
            (payload.topic or '').strip(),
            (payload.source_reference or '').strip(),
        ),
    )
    finding_id = cursor.lastrowid
    log_activity_and_history(
        action='workspace',
        description=f'Saved finding: {title[:60]}',
        activity_type='research_finding',
        user_id=uid,
    )
    db.commit()

    row = db.execute(
        """
        SELECT f.*, p.title AS paper_title
        FROM research_findings f
        LEFT JOIN papers p ON f.paper_id = p.id
        WHERE f.id = ?
        """,
        (finding_id,),
    ).fetchone()
    return {'finding': _serialize_finding_row(row)}


@router.delete('/findings/{finding_id}', response_model=DeleteMessageResponse, summary='Delete a personal research finding')
def handle_delete_finding(
    finding_id: int,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    row = db.execute(
        'SELECT id FROM research_findings WHERE id = ? AND user_id = ?',
        (finding_id, uid),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Finding with id {finding_id} was not found.',
        )
    db.execute('DELETE FROM research_findings WHERE id = ? AND user_id = ?', (finding_id, uid))
    db.commit()
    return {'message': 'Research finding deleted successfully.', 'id': finding_id}
