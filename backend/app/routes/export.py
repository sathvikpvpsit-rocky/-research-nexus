import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.database.db import get_db
from app.schemas import ExportRequest
from app.services.auth_service import require_current_user
from app.services.export_service import (
    build_pdf_document,
    build_txt_document,
    safe_export_filename,
)

router = APIRouter(
    prefix='/api/export',
    tags=['Export'],
    dependencies=[Depends(require_current_user)],
)


def _resolve_saved_record(item_type: str, item_id: int, uid: int) -> dict:
    db = get_db()
    if item_type == 'note':
        row = db.execute(
            """
            SELECT n.*, p.title AS paper_title
            FROM research_notes n
            LEFT JOIN papers p ON n.paper_id = p.id
            WHERE n.id = ? AND n.user_id = ?
            """,
            (item_id, uid),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail='Research note not found.')
        return {
            'title': row['title'],
            'category': 'Research Note',
            'body': row['content'],
            'paper_title': row['paper_title'] or '',
            'source_info': f"Topic: {row['topic']}" if row['topic'] else '',
        }

    if item_type == 'summary':
        row = db.execute(
            'SELECT * FROM saved_summaries WHERE id = ? AND user_id = ?',
            (item_id, uid),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail='Saved summary not found.')
        return {
            'title': f"Summary: {row['paper_title']}",
            'category': 'Paper Summary',
            'body': row['summary_markdown'],
            'paper_title': row['paper_title'] or '',
            'source_info': f"Mode: {row['summary_mode']} | Source: {row['text_source']}",
        }

    if item_type == 'finding':
        row = db.execute(
            """
            SELECT f.*, p.title AS paper_title
            FROM research_findings f
            LEFT JOIN papers p ON f.paper_id = p.id
            WHERE f.id = ? AND f.user_id = ?
            """,
            (item_id, uid),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail='Research finding not found.')
        return {
            'title': row['title'],
            'category': 'Research Finding',
            'body': row['finding_text'],
            'paper_title': row['paper_title'] or '',
            'source_info': row['source_reference'] or row['topic'] or '',
        }

    if item_type == 'comparison':
        row = db.execute(
            'SELECT * FROM comparisons WHERE id = ? AND user_id = ?',
            (item_id, uid),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail='Saved comparison not found.')
        titles = json.loads(row['paper_titles_json'] or '[]')
        return {
            'title': ' vs. '.join(titles) if titles else 'Multi-Paper Comparison',
            'category': 'Paper Comparison',
            'body': row['comparison_markdown'],
            'paper_title': ', '.join(titles),
            'source_info': f"Focus: {row['focus']}",
        }

    raise HTTPException(status_code=400, detail=f'Unsupported saved export item_type: {item_type}.')


def _render_download(doc: dict, fmt: str, researcher_name: str) -> Response:
    if fmt == 'pdf':
        data = build_pdf_document(
            title=doc['title'],
            category=doc['category'],
            body=doc['body'],
            paper_title=doc.get('paper_title', ''),
            source_info=doc.get('source_info', ''),
            researcher_name=researcher_name,
        )
        media_type = 'application/pdf'
    else:
        data = build_txt_document(
            title=doc['title'],
            category=doc['category'],
            body=doc['body'],
            paper_title=doc.get('paper_title', ''),
            source_info=doc.get('source_info', ''),
            researcher_name=researcher_name,
        )
        media_type = 'text/plain; charset=utf-8'

    filename = safe_export_filename(doc['title'], fmt)
    return Response(
        content=data,
        media_type=media_type,
        headers={'Content-Disposition': f'attachment; filename="{filename}"'},
    )


@router.get('/{item_type}/{item_id}', summary='Download a saved workspace record as PDF or TXT')
def handle_export_saved_record(
    item_type: Literal['summary', 'note', 'finding', 'comparison'],
    item_id: int,
    format: Literal['pdf', 'txt'] = Query(default='pdf'),
    current_user: dict = Depends(require_current_user),
):
    doc = _resolve_saved_record(item_type, item_id, current_user['id'])
    return _render_download(doc, format, current_user.get('full_name') or 'Researcher')


@router.post('', summary='Export summary, note, finding, comparison, or insight as PDF or TXT')
def handle_export_document(
    payload: ExportRequest,
    current_user: dict = Depends(require_current_user),
):
    if payload.item_id is not None:
        doc = _resolve_saved_record(payload.item_type, payload.item_id, current_user['id'])
    else:
        if not payload.content.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail='content is required when exporting an unsaved item.',
            )
        labels = {
            'summary': 'Paper Summary',
            'note': 'Research Note',
            'finding': 'Research Finding',
            'comparison': 'Paper Comparison',
            'insight': 'Research Insights',
        }
        doc = {
            'title': (payload.title or labels.get(payload.item_type, 'Research Export')).strip(),
            'category': labels.get(payload.item_type, 'Research Export'),
            'body': payload.content.strip(),
            'paper_title': payload.paper_title.strip(),
            'source_info': payload.source_info.strip(),
        }

    return _render_download(doc, payload.format, current_user.get('full_name') or 'Researcher')
