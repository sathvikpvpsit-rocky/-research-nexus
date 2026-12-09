import sqlite3
from pathlib import Path

from app.config import get_config, get_request_context

SCHEMA_PATH = Path(__file__).resolve().parent / 'schema.sql'

PAPER_MIGRATION_COLUMNS = {
    'extracted_text': "TEXT NOT NULL DEFAULT ''",
    'page_count': 'INTEGER NOT NULL DEFAULT 0',
    'chunk_count': 'INTEGER NOT NULL DEFAULT 0',
    'processing_status': "TEXT NOT NULL DEFAULT 'pending'",
    'processing_message': "TEXT NOT NULL DEFAULT ''",
    'content_hash': "TEXT NOT NULL DEFAULT ''",
}


def get_db() -> sqlite3.Connection:
    """
    Return the per-request SQLite3 connection with foreign keys enabled.
    Stored on the shared mutable RequestContext so FastAPI middleware and worker
    threads reuse and cleanly close the same connection.
    """
    ctx = get_request_context()
    if ctx is not None and ctx.db is not None:
        return ctx.db

    db_path = get_config()['DATABASE_PATH']
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON;')
    if ctx is not None:
        ctx.db = conn
    return conn


def close_db() -> None:
    """Close and clear the per-request SQLite3 connection if open."""
    ctx = get_request_context()
    if ctx is not None and ctx.db is not None:
        conn = ctx.db
        ctx.db = None
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    existing_cols = {row[1] for row in conn.execute(f'PRAGMA table_info({table})').fetchall()}
    if column not in existing_cols:
        conn.execute(f'ALTER TABLE {table} ADD COLUMN {column} {col_def}')


def _apply_migrations(conn: sqlite3.Connection) -> None:
    """Apply non-destructive schema migrations for existing SQLite3 databases."""
    existing_tables = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    if 'papers' in existing_tables:
        for col_name, col_def in PAPER_MIGRATION_COLUMNS.items():
            _ensure_column(conn, 'papers', col_name, col_def)
        _ensure_column(conn, 'papers', 'user_id', 'INTEGER REFERENCES users(id) ON DELETE CASCADE')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_papers_status ON papers(processing_status)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_papers_content_hash ON papers(content_hash)')

    for table in ('citations', 'research_history', 'activities', 'evaluations', 'comparisons'):
        if table in existing_tables:
            _ensure_column(conn, table, 'user_id', 'INTEGER REFERENCES users(id) ON DELETE CASCADE')


def init_db(config: dict | None = None) -> None:
    """Initialize SQLite3 tables, indexes, and non-destructive migrations."""
    target_cfg = config if config is not None else get_config()
    db_path = target_cfg['DATABASE_PATH']
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    try:
        conn.execute('PRAGMA foreign_keys = ON;')
        existing_tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        if 'papers' in existing_tables:
            _apply_migrations(conn)
        schema_sql = SCHEMA_PATH.read_text(encoding='utf-8')
        conn.executescript(schema_sql)
        conn.commit()
    finally:
        conn.close()
