from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.database.db import get_db
from app.schemas import (
    DeleteMessageResponse,
    NoteCreateRequest,
    NoteListResponse,
    NoteSingleResponse,
    NoteUpdateRequest,
)
from app.services.auth_service import require_current_user
from app.services.paper_service import log_activity_and_history

router = APIRouter(
    prefix='/api/notes',
    tags=['Research Notes'],
    dependencies=[Depends(require_current_user)],
)


def _serialize_note(row) -> dict:
    return {
        'id': row['id'],
        'user_id': row['user_id'],
        'paper_id': row['paper_id'],
        'paper_title': row['paper_title'] if 'paper_title' in row.keys() else None,
        'title': row['title'],
        'content': row['content'],
        'topic': row['topic'] or '',
        'tags': row['tags'] or '',
        'created_at': row['created_at'],
        'updated_at': row['updated_at'],
    }


def _verify_owned_paper(db, paper_id: int | None, uid: int) -> None:
    if paper_id is None:
        return
    row = db.execute(
        'SELECT id FROM papers WHERE id = ? AND user_id = ?',
        (paper_id, uid),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Paper with id {paper_id} was not found.',
        )


@router.get('', response_model=NoteListResponse, summary='List and search user research notes')
def handle_list_notes(
    q: str = Query(default=''),
    topic: str = Query(default=''),
    paper_id: str | None = Query(default=None),
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    sql = """
        SELECT n.*, p.title AS paper_title
        FROM research_notes n
        LEFT JOIN papers p ON n.paper_id = p.id
        WHERE n.user_id = ?
    """
    params: list = [uid]

    if q.strip():
        like = f'%{q.strip()}%'
        sql += ' AND (n.title LIKE ? OR n.content LIKE ? OR n.topic LIKE ? OR n.tags LIKE ?)'
        params.extend([like, like, like, like])
    if topic.strip() and topic.strip().lower() != 'all':
        sql += ' AND lower(n.topic) = lower(?)'
        params.append(topic.strip())
    if paper_id is not None and paper_id.strip() != '':
        try:
            pid = int(paper_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='paper_id must be a valid integer.',
            ) from exc
        sql += ' AND n.paper_id = ?'
        params.append(pid)

    sql += ' ORDER BY n.updated_at DESC, n.id DESC'
    rows = db.execute(sql, params).fetchall()
    items = [_serialize_note(r) for r in rows]
    return {'notes': items, 'count': len(items)}


@router.post(
    '',
    response_model=NoteSingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Create a personal research note',
)
def handle_create_note(
    payload: NoteCreateRequest,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    _verify_owned_paper(db, payload.paper_id, uid)

    title = payload.title.strip()
    content = payload.content.strip()
    if not title or not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Note title and content are required.',
        )

    cursor = db.execute(
        """
        INSERT INTO research_notes (user_id, paper_id, title, content, topic, tags)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (uid, payload.paper_id, title, content, payload.topic.strip(), payload.tags.strip()),
    )
    note_id = cursor.lastrowid
    log_activity_and_history(
        action='notes',
        description=f'Created research note: {title[:60]}',
        activity_type='note_create',
        user_id=uid,
    )
    db.commit()
    row = db.execute(
        """
        SELECT n.*, p.title AS paper_title
        FROM research_notes n
        LEFT JOIN papers p ON n.paper_id = p.id
        WHERE n.id = ?
        """,
        (note_id,),
    ).fetchone()
    return {'note': _serialize_note(row)}


@router.put('/{note_id}', response_model=NoteSingleResponse, summary='Update a research note')
@router.patch('/{note_id}', response_model=NoteSingleResponse, include_in_schema=False)
def handle_update_note(
    note_id: int,
    payload: NoteUpdateRequest,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    existing = db.execute(
        'SELECT * FROM research_notes WHERE id = ? AND user_id = ?',
        (note_id, uid),
    ).fetchone()
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Note with id {note_id} was not found.',
        )

    new_paper_id = existing['paper_id']
    if 'paper_id' in payload.model_fields_set:
        _verify_owned_paper(db, payload.paper_id, uid)
        new_paper_id = payload.paper_id

    new_title = (payload.title if payload.title is not None else existing['title']).strip()
    new_content = (payload.content if payload.content is not None else existing['content']).strip()
    new_topic = (payload.topic if payload.topic is not None else existing['topic']).strip()
    new_tags = (payload.tags if payload.tags is not None else existing['tags']).strip()

    if not new_title or not new_content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Note title and content cannot be empty.',
        )

    db.execute(
        """
        UPDATE research_notes
        SET paper_id = ?,
            title = ?,
            content = ?,
            topic = ?,
            tags = ?,
            updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
        WHERE id = ? AND user_id = ?
        """,
        (new_paper_id, new_title, new_content, new_topic, new_tags, note_id, uid),
    )
    log_activity_and_history(
        action='notes',
        description=f'Updated research note: {new_title[:60]}',
        activity_type='note_update',
        user_id=uid,
    )
    db.commit()

    row = db.execute(
        """
        SELECT n.*, p.title AS paper_title
        FROM research_notes n
        LEFT JOIN papers p ON n.paper_id = p.id
        WHERE n.id = ?
        """,
        (note_id,),
    ).fetchone()
    return {'note': _serialize_note(row)}


@router.delete('/{note_id}', response_model=DeleteMessageResponse, summary='Delete a research note')
def handle_delete_note(
    note_id: int,
    current_user: dict = Depends(require_current_user),
):
    uid = current_user['id']
    db = get_db()
    existing = db.execute(
        'SELECT id, title FROM research_notes WHERE id = ? AND user_id = ?',
        (note_id, uid),
    ).fetchone()
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Note with id {note_id} was not found.',
        )
    db.execute('DELETE FROM research_notes WHERE id = ? AND user_id = ?', (note_id, uid))
    log_activity_and_history(
        action='notes',
        description=f"Deleted research note: {existing['title'][:60]}",
        activity_type='note_delete',
        user_id=uid,
    )
    db.commit()
    return {'message': 'Note deleted successfully.', 'id': note_id}
