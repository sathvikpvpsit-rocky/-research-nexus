import hashlib
import re
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

PDF_MAGIC_BYTES = b'%PDF-'
MIN_EXTRACTED_TEXT_CHARS = 40
MAX_STORED_TEXT_CHARS = 500000


class PdfExtractionError(Exception):
    """Raised when a PDF cannot be safely read or parsed."""


def compute_file_sha256(file_path: Path) -> str:
    """Compute SHA-256 digest of a file on disk."""
    hasher = hashlib.sha256()
    with open(file_path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(65536), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def clean_extracted_text(raw_text: str) -> str:
    """Normalize PDF extracted text while preserving clean spacing."""
    if not raw_text:
        return ''
    text = raw_text.replace('\x00', ' ')
    # Join hyphenated line breaks common in two-column academic papers
    text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', text)
    text = re.sub(r'[ \t\r\f\v]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' ?\n ?', '\n', text)
    return text.strip()


def extract_pdf_pages(pdf_path: Path, max_bytes: int | None = None) -> dict:
    """
    Extract cleaned text per page from an academic PDF file.

    Returns:
        {
            "page_count": int,
            "pages": [{"page_number": int, "text": str}],
            "full_text": str,
            "is_scanned": bool,
            "status": "extracted" | "scanned_no_text",
            "message": str,
        }
    """
    if not pdf_path.is_file():
        raise PdfExtractionError('Stored PDF file could not be located.')

    size = pdf_path.stat().st_size
    if size == 0:
        raise PdfExtractionError('Uploaded PDF file is empty.')
    if max_bytes is not None and size > max_bytes:
        raise PdfExtractionError('PDF file exceeds the configured maximum size limit.')

    with open(pdf_path, 'rb') as fh:
        header = fh.read(len(PDF_MAGIC_BYTES))
    if header != PDF_MAGIC_BYTES:
        raise PdfExtractionError('File is not a valid PDF document.')

    try:
        reader = PdfReader(str(pdf_path), strict=False)
        if getattr(reader, 'is_encrypted', False):
            try:
                decrypt_result = reader.decrypt('')
                if decrypt_result == 0:
                    raise PdfExtractionError(
                        'This PDF is password-protected and cannot be processed.'
                    )
            except PdfExtractionError:
                raise
            except Exception as exc:
                raise PdfExtractionError(
                    'This PDF is encrypted and could not be unlocked.'
                ) from exc

        total_pages = len(reader.pages)
        if total_pages == 0:
            raise PdfExtractionError('This PDF contains zero pages.')

        pages: list[dict] = []
        all_text_parts: list[str] = []
        total_non_ws_chars = 0

        for idx, page in enumerate(reader.pages, start=1):
            try:
                raw = page.extract_text() or ''
            except Exception:
                raw = ''
            cleaned = clean_extracted_text(raw)
            if cleaned:
                total_non_ws_chars += len(re.sub(r'\s+', '', cleaned))
                pages.append({'page_number': idx, 'text': cleaned})
                all_text_parts.append(f'[Page {idx}]\n{cleaned}')

        if total_non_ws_chars < MIN_EXTRACTED_TEXT_CHARS:
            return {
                'page_count': total_pages,
                'pages': [],
                'full_text': '',
                'is_scanned': True,
                'status': 'scanned_no_text',
                'message': (
                    'No selectable text was found in this PDF. It appears to be a scanned or '
                    'image-only document.'
                ),
            }

        full_text = '\n\n'.join(all_text_parts)[:MAX_STORED_TEXT_CHARS]
        return {
            'page_count': total_pages,
            'pages': pages,
            'full_text': full_text,
            'is_scanned': False,
            'status': 'extracted',
            'message': f'Extracted text from {len(pages)} of {total_pages} pages.',
        }
    except PdfExtractionError:
        raise
    except PdfReadError as exc:
        raise PdfExtractionError(
            'The PDF file appears to be corrupted or uses an unsupported structure.'
        ) from exc
    except Exception as exc:
        raise PdfExtractionError(
            'Unable to extract text from this PDF file.'
        ) from exc


def chunk_document_pages(
    pages: list[dict],
    paper_id: int,
    title: str,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
    content_hash: str = '',
) -> list[dict]:
    """
    Split extracted page texts into overlapping chunks with page and paper metadata.
    """
    if chunk_size <= 0:
        raise ValueError('chunk_size must be positive.')
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError('chunk_overlap must be >= 0 and smaller than chunk_size.')

    chunks: list[dict] = []
    global_idx = 0

    for page in pages:
        page_num = int(page['page_number'])
        text = re.sub(r'\s+', ' ', page.get('text') or '').strip()
        if not text:
            continue

        start = 0
        text_len = len(text)
        while start < text_len:
            end = min(text_len, start + chunk_size)
            if end < text_len:
                # Snap to nearest word boundary inside the trailing 20% window
                boundary = text.rfind(' ', start + int(chunk_size * 0.7), end)
                if boundary > start:
                    end = boundary

            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append(
                    {
                        'chunk_id': f'paper_{paper_id}_p{page_num}_c{global_idx}',
                        'text': chunk_text,
                        'metadata': {
                            'paper_id': int(paper_id),
                            'title': str(title),
                            'page_number': page_num,
                            'chunk_index': global_idx,
                            'content_hash': str(content_hash),
                        },
                    }
                )
                global_idx += 1

            if end >= text_len:
                break
            next_start = max(start + 1, end - chunk_overlap)
            # Align next_start to start of a word if possible
            if next_start > 0 and next_start < text_len and text[next_start - 1] != ' ':
                space_pos = text.find(' ', next_start)
                if 0 < space_pos < end:
                    next_start = space_pos + 1
            start = next_start

    return chunks
