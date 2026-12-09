from pathlib import Path

from fastapi import APIRouter, Depends

from app.config import get_config
from app.database.db import get_db
from app.schemas import DashboardStatsResponse
from app.services.auth_service import require_current_user
from app.services.paper_service import serialize_paper

router = APIRouter(
    prefix='/api/dashboard',
    tags=['Dashboard'],
    dependencies=[Depends(require_current_user)],
)


@router.get('/stats', response_model=DashboardStatsResponse, summary='Get workspace metrics and recent activity')
def handle_dashboard_stats(current_user: dict = Depends(require_current_user)):
    uid = current_user['id']
    db = get_db()
    upload_folder = get_config()['UPLOAD_FOLDER']

    total_papers = db.execute('SELECT COUNT(*) FROM papers WHERE user_id = ?', (uid,)).fetchone()[0]
    indexed_papers = db.execute(
        "SELECT COUNT(*) FROM papers WHERE processing_status = 'indexed' AND user_id = ?",
        (uid,),
    ).fetchone()[0]
    total_citations = db.execute('SELECT COUNT(*) FROM citations WHERE user_id = ?', (uid,)).fetchone()[0]
    history_count = db.execute('SELECT COUNT(*) FROM research_history WHERE user_id = ?', (uid,)).fetchone()[0]
    activities_count = db.execute('SELECT COUNT(*) FROM activities WHERE user_id = ?', (uid,)).fetchone()[0]

    recent_paper_rows = db.execute(
        'SELECT * FROM papers WHERE user_id = ? ORDER BY upload_date DESC, id DESC LIMIT 5',
        (uid,),
    ).fetchall()
    recent_papers = [serialize_paper(row, upload_folder) for row in recent_paper_rows]

    recent_activity_rows = db.execute(
        """
        SELECT id, activity_type, description, created_at
        FROM activities
        WHERE user_id = ?
        ORDER BY created_at DESC, id DESC
        LIMIT 8
        """,
        (uid,),
    ).fetchall()
    recent_activities = [dict(row) for row in recent_activity_rows]

    total_storage_bytes = 0
    for row in db.execute(
        'SELECT file_path FROM papers WHERE file_path != "" AND user_id = ?',
        (uid,),
    ).fetchall():
        candidate = Path(upload_folder) / Path(row['file_path']).name
        if candidate.is_file():
            total_storage_bytes += candidate.stat().st_size

    return {
        'stats': {
            'total_papers': total_papers,
            'indexed_papers': indexed_papers,
            'total_citations': total_citations,
            'history_count': history_count,
            'activities_count': activities_count,
            'total_storage_kb': (
                max(1, round(total_storage_bytes / 1024)) if total_storage_bytes > 0 else 0
            ),
        },
        'recent_papers': recent_papers,
        'recent_activities': recent_activities,
    }
