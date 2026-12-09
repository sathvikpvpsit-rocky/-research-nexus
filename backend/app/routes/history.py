from fastapi import APIRouter, Depends, Query, status

from app.database.db import get_db
from app.schemas import (
    HistoryCreateRequest,
    HistoryCreateResponse,
    HistoryListResponse,
    MessageOnlyResponse,
)
from app.services.auth_service import require_current_user
from app.services.paper_service import log_activity_and_history

router = APIRouter(
    prefix='/api/history',
    tags=['History'],
    dependencies=[Depends(require_current_user)],
)


@router.get('', response_model=HistoryListResponse, summary='List research history log entries')
def handle_get_history(
    action: str = Query(default=''),
    limit: int = Query(default=100),
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    action_filter = action.strip()
    bounded_limit = max(1, min(limit, 500))

    db = get_db()
    if action_filter and action_filter.lower() != 'all':
        rows = db.execute(
            """
            SELECT id, action, description, created_at
            FROM research_history
            WHERE user_id = ? AND action = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (uid, action_filter, bounded_limit),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT id, action, description, created_at
            FROM research_history
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (uid, bounded_limit),
        ).fetchall()

    items = [dict(row) for row in rows]
    return {'history': items, 'count': len(items)}


@router.post(
    '',
    response_model=HistoryCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Record a research history event',
)
def handle_add_history(
    payload: HistoryCreateRequest,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    action = payload.action.strip()
    description = payload.description.strip()

    db = get_db()
    log_activity_and_history(
        action=action,
        description=description or action,
        activity_type=action,
        user_id=uid,
    )
    db.commit()

    created = db.execute(
        'SELECT id, action, description, created_at FROM research_history WHERE user_id = ? ORDER BY id DESC LIMIT 1',
        (uid,),
    ).fetchone()
    return {'entry': dict(created)}


@router.delete('', response_model=MessageOnlyResponse, summary='Clear all research history logs')
def handle_clear_history(current_user: dict = Depends(require_current_user)):
    uid = current_user['id']
    db = get_db()
    db.execute('DELETE FROM research_history WHERE user_id = ?', (uid,))
    db.execute('DELETE FROM activities WHERE user_id = ?', (uid,))
    db.commit()
    return {'message': 'History cleared successfully.'}
