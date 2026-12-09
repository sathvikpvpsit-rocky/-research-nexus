import hashlib
import os
import re
import shutil
import uuid
from pathlib import Path

from app.config import get_config
from app.database.db import get_db
from app.services.auth_service import get_current_user_id
from app.services.embedding_service import EmbeddingServiceError, embed_texts
from app.services.pdf_service import (
    PdfExtractionError,
    chunk_document_pages,
    compute_file_sha256,
    extract_pdf_pages,
)
from app.services.vector_service import (
    VectorStoreError,
    delete_paper_vectors,
    paper_has_vectors,
    upsert_paper_chunks,
)

PDF_MAGIC_BYTES = b'%PDF-'


class ValidationError(ValueError):
    """Raised when incoming paper or upload input fails validation."""


class PayloadTooLargeError(ValueError):
    """Raised when uploaded file exceeds configured maximum byte size."""


def secure_filename(filename: str) -> str:
    """Sanitize a client-supplied filename without external Werkzeug dependency."""
    raw = str(filename or '').replace('\\', '/').rsplit('/', 1)[-1]
    cleaned = re.sub(r'[^A-Za-z0-9._-]+', '_', raw).strip('._')
    return cleaned


def log_activity_and_history(
    action: str,
    description: str,
    activity_type: str | None = None,
    user_id: int | None = None,
) -> None:
    """Record an entry in both research_history and activities tables for the active user."""
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    db.execute(
        'INSERT INTO research_history (user_id, action, description) VALUES (?, ?, ?)',
        (uid, action, description),
    )
    db.execute(
        'INSERT INTO activities (user_id, activity_type, description) VALUES (?, ?, ?)',
        (uid, activity_type or action, description),
    )


def parse_publication_year(raw_year) -> int | None:
    """Validate and parse publication_year as an integer between 1900 and 2100."""
    if raw_year is None or str(raw_year).strip() == '':
        return None
    try:
        year = int(str(raw_year).strip())
    except (TypeError, ValueError) as exc:
        raise ValidationError('publication_year must be a valid 4-digit integer.') from exc
    if year < 1900 or year > 2100:
        raise ValidationError('publication_year must be between 1900 and 2100.')
    return year


def serialize_paper(row, upload_folder: str) -> dict:
    """Convert a SQLite paper row to a JSON-serializable dictionary."""
    file_path = row['file_path'] or ''
    file_size = 0
    if file_path:
        candidate = Path(upload_folder) / Path(file_path).name
        if candidate.is_file():
            file_size = candidate.stat().st_size

    extracted = row['extracted_text'] if 'extracted_text' in row.keys() else ''
    return {
        'id': row['id'],
        'title': row['title'],
        'authors': row['authors'],
        'publication_year': row['publication_year'],
        'abstract': row['abstract'],
        'journal': row['journal'],
        'doi': row['doi'],
        'file_path': file_path,
        'file_size': file_size,
        'upload_date': row['upload_date'],
        'page_count': row['page_count'] if 'page_count' in row.keys() else 0,
        'chunk_count': row['chunk_count'] if 'chunk_count' in row.keys() else 0,
        'processing_status': (
            row['processing_status'] if 'processing_status' in row.keys() else 'pending'
        ),
        'processing_message': (
            row['processing_message'] if 'processing_message' in row.keys() else ''
        ),
        'has_extracted_text': bool((extracted or '').strip()),
        'extracted_text_length': len((extracted or '').strip()),
    }


def list_papers(
    upload_folder: str,
    query: str = '',
    year: str = '',
    user_id: int | None = None,
) -> list[dict]:
    """Retrieve papers ordered by upload_date descending, scoped to the active user."""
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    sql = 'SELECT * FROM papers WHERE 1=1'
    params: list = []

    if uid is not None:
        sql += ' AND user_id = ?'
        params.append(uid)

    if query.strip():
        like = f'%{query.strip()}%'
        sql += ' AND (title LIKE ? OR authors LIKE ? OR journal LIKE ? OR abstract LIKE ?)'
        params.extend([like, like, like, like])

    if year.strip() and year.strip().lower() != 'all':
        parsed_year = parse_publication_year(year)
        sql += ' AND publication_year = ?'
        params.append(parsed_year)

    sql += ' ORDER BY upload_date DESC, id DESC'
    rows = db.execute(sql, params).fetchall()
    return [serialize_paper(row, upload_folder) for row in rows]


def get_paper_by_id(
    paper_id: int,
    upload_folder: str,
    user_id: int | None = None,
) -> dict | None:
    """Retrieve a single paper by primary key, scoped to the active user when set."""
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        row = db.execute(
            'SELECT * FROM papers WHERE id = ? AND user_id = ?',
            (paper_id, uid),
        ).fetchone()
    else:
        row = db.execute('SELECT * FROM papers WHERE id = ?', (paper_id,)).fetchone()
    if row is None:
        return None
    return serialize_paper(row, upload_folder)


def get_paper_extracted_text(paper_id: int, user_id: int | None = None) -> str:
    """Retrieve the full extracted PDF text stored for a paper owned by active user."""
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        row = db.execute(
            'SELECT extracted_text FROM papers WHERE id = ? AND user_id = ?',
            (paper_id, uid),
        ).fetchone()
    else:
        row = db.execute('SELECT extracted_text FROM papers WHERE id = ?', (paper_id,)).fetchone()
    if row is None:
        return ''
    return (row['extracted_text'] or '').strip()


def create_paper_record(
    data: dict,
    upload_folder: str,
    file_path: str = '',
    user_id: int | None = None,
) -> dict:
    """Validate metadata and insert a new user-scoped paper row into SQLite3."""
    uid = user_id if user_id is not None else get_current_user_id()
    title = (data.get('title') or '').strip()
    if not title:
        raise ValidationError('Paper title is required.')

    authors = (data.get('authors') or '').strip() or 'Unspecified Author'
    publication_year = parse_publication_year(data.get('publication_year'))
    abstract = (data.get('abstract') or '').strip()
    journal = (data.get('journal') or '').strip()
    doi = (data.get('doi') or '').strip()
    initial_status = 'pending' if file_path else 'metadata_only'

    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO papers (
            user_id, title, authors, publication_year, abstract, journal, doi, file_path, processing_status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (uid, title, authors, publication_year, abstract, journal, doi, file_path, initial_status),
    )
    paper_id = cursor.lastrowid
    action = 'upload' if file_path else 'paper_create'
    log_activity_and_history(
        action=action,
        description=f'Added paper: {title}',
        activity_type=action,
        user_id=uid,
    )
    db.commit()
    return get_paper_by_id(paper_id, upload_folder, user_id=uid)


def validate_and_save_pdf(upload_file, upload_folder: str, max_bytes: int | None = None) -> str:
    """Validate that the uploaded file is a genuine non-empty PDF and save it safely."""
    if upload_file is None or not getattr(upload_file, 'filename', None):
        raise ValidationError('A PDF file is required.')

    cleaned_name = secure_filename(upload_file.filename)
    if not cleaned_name or not cleaned_name.lower().endswith('.pdf'):
        raise ValidationError('Invalid file type. Only PDF (.pdf) files are accepted.')

    stream = getattr(upload_file, 'file', None) or getattr(upload_file, 'stream', None)
    if stream is None:
        raise ValidationError('Invalid file stream.')

    stream.seek(0)
    header = stream.read(len(PDF_MAGIC_BYTES))
    stream.seek(0, os.SEEK_END)
    byte_length = stream.tell()
    stream.seek(0)

    if byte_length == 0:
        raise ValidationError('Uploaded PDF file is empty.')

    limit = max_bytes if max_bytes is not None else get_config().get('MAX_CONTENT_LENGTH')
    if limit is not None and byte_length > int(limit):
        max_mb = get_config().get('MAX_UPLOAD_MB', 16)
        raise PayloadTooLargeError(f'Uploaded file exceeds the {max_mb} MB limit.')

    if header != PDF_MAGIC_BYTES:
        raise ValidationError('File content is not a valid PDF document.')

    target_dir = Path(upload_folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f'{uuid.uuid4().hex}_{cleaned_name}'
    destination = target_dir / stored_name
    with open(destination, 'wb') as out_fh:
        shutil.copyfileobj(stream, out_fh)
    return stored_name


def remove_stored_file(file_path: str, upload_folder: str) -> None:
    """Safely remove a stored PDF file inside upload_folder."""
    if not file_path:
        return
    base_dir = Path(upload_folder).resolve()
    target = (base_dir / Path(file_path).name).resolve()
    if base_dir in target.parents and target.is_file():
        target.unlink(missing_ok=True)


def _pages_from_stored_text(extracted_text: str) -> list[dict]:
    """Reconstruct page-indexed sections from stored SQLite extracted_text when PDF file is absent."""
    cleaned_full = (extracted_text or '').strip()
    if not cleaned_full:
        return []
    matches = list(re.finditer(r'(?:^|\n)\[Page\s+(\d+)\]\n', cleaned_full))
    if not matches:
        return [{'page_number': 1, 'text': cleaned_full}]
    pages: list[dict] = []
    for idx, match in enumerate(matches):
        page_num = int(match.group(1))
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned_full)
        segment = cleaned_full[start:end].strip()
        if segment:
            pages.append({'page_number': page_num, 'text': segment})
    return pages or [{'page_number': 1, 'text': cleaned_full}]


def process_and_index_paper(
    paper_id: int,
    upload_folder: str,
    force: bool = False,
    max_retries: int = 2,
    reject_corrupted: bool = False,
    user_id: int | None = None,
) -> dict | None:
    """
    Extract text from a paper's PDF, chunk it, generate embeddings,
    and persist vectors in ChromaDB while synchronizing status in SQLite3.
    """
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        row = db.execute(
            'SELECT * FROM papers WHERE id = ? AND user_id = ?',
            (paper_id, uid),
        ).fetchone()
    else:
        row = db.execute('SELECT * FROM papers WHERE id = ?', (paper_id,)).fetchone()
    if row is None:
        return None

    file_path = row['file_path'] or ''
    stored_extracted = (row['extracted_text'] or '').strip() if 'extracted_text' in row.keys() else ''
    base_dir = Path(upload_folder).resolve()
    pdf_path = (base_dir / Path(file_path).name).resolve() if file_path else None
    has_pdf_file = bool(pdf_path and base_dir in pdf_path.parents and pdf_path.is_file())

    if has_pdf_file and pdf_path is not None:
        sha256 = compute_file_sha256(pdf_path)

        # Avoid duplicate re-indexing when the same file is already indexed in ChromaDB
        if (
            not force
            and row['processing_status'] == 'indexed'
            and row['content_hash'] == sha256
            and paper_has_vectors(paper_id)
        ):
            return get_paper_by_id(paper_id, upload_folder)

        max_bytes = get_config().get('MAX_CONTENT_LENGTH')
        try:
            extraction = extract_pdf_pages(pdf_path, max_bytes=max_bytes)
        except PdfExtractionError as exc:
            if reject_corrupted:
                raise ValidationError(str(exc)) from exc
            db.execute(
                """
                UPDATE papers
                SET processing_status = 'failed', processing_message = ?, content_hash = ?
                WHERE id = ?
                """,
                (str(exc), sha256, paper_id),
            )
            db.commit()
            return get_paper_by_id(paper_id, upload_folder)
    elif stored_extracted:
        sha256 = row['content_hash'] or hashlib.sha256(stored_extracted.encode('utf-8')).hexdigest()
        reconstructed_pages = _pages_from_stored_text(stored_extracted)
        extraction = {
            'page_count': max(int(row['page_count'] or 0), len(reconstructed_pages)),
            'pages': reconstructed_pages,
            'full_text': stored_extracted,
            'is_scanned': False,
        }
    elif not file_path:
        raise ValidationError('This paper does not have an attached PDF file to index.')
    else:
        raise ValidationError('Stored PDF file could not be found on the server.')

    if extraction['is_scanned']:
        db.execute(
            """
            UPDATE papers
            SET extracted_text = '',
                page_count = ?,
                chunk_count = 0,
                processing_status = 'scanned_no_text',
                processing_message = ?,
                content_hash = ?
            WHERE id = ?
            """,
            (extraction['page_count'], extraction['message'], sha256, paper_id),
        )
        db.commit()
        return get_paper_by_id(paper_id, upload_folder)

    cfg = get_config()
    chunk_size = int(cfg.get('CHUNK_SIZE', 900))
    chunk_overlap = int(cfg.get('CHUNK_OVERLAP', 150))
    chunks = chunk_document_pages(
        pages=extraction['pages'],
        paper_id=paper_id,
        title=row['title'],
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        content_hash=sha256,
    )
    owner_uid = row['user_id'] if 'user_id' in row.keys() and row['user_id'] is not None else uid
    if owner_uid is not None:
        for chunk in chunks:
            chunk['metadata']['user_id'] = int(owner_uid)

    last_err = None
    stored_chunks = 0
    for _attempt in range(max_retries + 1):
        try:
            embeddings = embed_texts([c['text'] for c in chunks])
            stored_chunks = upsert_paper_chunks(paper_id, chunks, embeddings)
            last_err = None
            break
        except (EmbeddingServiceError, VectorStoreError) as exc:
            last_err = exc.message

    if last_err is not None:
        db.execute(
            """
            UPDATE papers
            SET extracted_text = ?,
                page_count = ?,
                chunk_count = 0,
                processing_status = 'failed',
                processing_message = ?,
                content_hash = ?
            WHERE id = ?
            """,
            (
                extraction['full_text'],
                extraction['page_count'],
                f'Text extracted ({extraction["page_count"]} pages), but indexing failed: {last_err}',
                sha256,
                paper_id,
            ),
        )
        db.commit()
        return get_paper_by_id(paper_id, upload_folder)

    success_msg = (
        f'Processed {extraction["page_count"]} pages into {stored_chunks} searchable passages.'
    )
    db.execute(
        """
        UPDATE papers
        SET extracted_text = ?,
            page_count = ?,
            chunk_count = ?,
            processing_status = 'indexed',
            processing_message = ?,
            content_hash = ?
        WHERE id = ?
        """,
        (
            extraction['full_text'],
            extraction['page_count'],
            stored_chunks,
            success_msg,
            sha256,
            paper_id,
        ),
    )
    db.commit()
    return get_paper_by_id(paper_id, upload_folder)


def delete_paper_by_id(
    paper_id: int,
    upload_folder: str,
    user_id: int | None = None,
) -> bool:
    """Delete a user-owned paper record, its stored PDF file, and its ChromaDB vectors."""
    uid = user_id if user_id is not None else get_current_user_id()
    db = get_db()
    if uid is not None:
        row = db.execute(
            'SELECT id, title, file_path FROM papers WHERE id = ? AND user_id = ?',
            (paper_id, uid),
        ).fetchone()
    else:
        row = db.execute(
            'SELECT id, title, file_path FROM papers WHERE id = ?',
            (paper_id,),
        ).fetchone()
    if row is None:
        return False

    try:
        delete_paper_vectors(paper_id)
    except VectorStoreError:
        pass

    remove_stored_file(row['file_path'], upload_folder)

    db.execute('DELETE FROM papers WHERE id = ?', (paper_id,))
    log_activity_and_history(
        action='library',
        description=f"Deleted paper: {row['title']}",
        activity_type='paper_delete',
        user_id=uid,
    )
    db.commit()
    return True
