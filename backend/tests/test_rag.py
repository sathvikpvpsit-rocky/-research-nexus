import sqlite3
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app import create_app
from app.config import TestingConfig
from app.services.embedding_service import EmbeddingServiceError
from app.services.pdf_service import chunk_document_pages, extract_pdf_pages
from tests.conftest import make_authenticated_client


def _build_text_pdf_bytes(page_texts: list[str]) -> bytes:
    """Build a valid multi-page PDF 1.4 document with selectable Helvetica text."""
    objects: list[bytes] = []

    objects.append(b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n')
    objects.append(b'')
    objects.append(
        b'3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n'
    )

    page_ids: list[int] = []
    next_id = 4
    for text in page_texts:
        safe = text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
        stream_data = f'BT /F1 12 Tf 50 720 Td ({safe}) Tj ET'.encode('latin-1', errors='replace')
        content_id = next_id
        page_id = next_id + 1
        next_id += 2
        page_ids.append(page_id)

        objects.append(
            f'{content_id} 0 obj\n<< /Length {len(stream_data)} >>\nstream\n'.encode('ascii')
            + stream_data
            + b'\nendstream\nendobj\n'
        )
        objects.append(
            f'{page_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
            f'/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\nendobj\n'.encode(
                'ascii'
            )
        )

    kids = ' '.join(f'{pid} 0 R' for pid in page_ids)
    objects[1] = f'2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>\nendobj\n'.encode(
        'ascii'
    )

    buf = bytearray(b'%PDF-1.4\n')
    offsets = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode('ascii'))
    for off in offsets[1:]:
        buf.extend(f'{off:010d} 00000 n \n'.encode('ascii'))

    buf.extend(
        f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n'.encode(
            'ascii'
        )
    )
    return bytes(buf)


def _deterministic_embed(texts: list[str]) -> list[list[float]]:
    """Deterministic lightweight 8-dim normalized vectors for unit/integration tests."""
    vectors = []
    keywords = [
        'retrieval',
        'dense',
        'bm25',
        'rag',
        'federated',
        'privacy',
        'transformer',
        'attention',
    ]
    for text in texts:
        lower = text.lower()
        vec = [float(lower.count(kw) + 0.05) for kw in keywords]
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        vectors.append([v / norm for v in vec])
    return vectors


@pytest.fixture()
def app(tmp_path):
    class IsolatedRagConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'rag_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        CHROMA_COLLECTION_NAME = 'test_research_nexus_papers'
        CHUNK_SIZE = 120
        CHUNK_OVERLAP = 30
        RAG_TOP_K = 3
        RAG_MIN_SIMILARITY = 0.2

    return create_app(IsolatedRagConfig)


@pytest.fixture()
def client(app):
    return make_authenticated_client(app)


def test_pdf_extraction_and_overlapping_chunking(tmp_path):
    pdf_bytes = _build_text_pdf_bytes(
        [
            'Retrieval Augmented Generation combines dense passage retrieval with neural generation.',
            'BM25 uses sparse lexical term matching whereas dense retrieval uses vector embeddings.',
        ]
    )
    pdf_path = tmp_path / 'sample.pdf'
    pdf_path.write_bytes(pdf_bytes)

    extracted = extract_pdf_pages(pdf_path)
    assert extracted['is_scanned'] is False
    assert extracted['page_count'] == 2
    assert len(extracted['pages']) == 2
    assert 'Retrieval Augmented Generation' in extracted['full_text']

    chunks = chunk_document_pages(
        pages=extracted['pages'],
        paper_id=42,
        title='RAG Study',
        chunk_size=60,
        chunk_overlap=15,
        content_hash='abc123',
    )
    assert len(chunks) >= 2
    assert all(c['metadata']['paper_id'] == 42 for c in chunks)
    assert all(c['metadata']['title'] == 'RAG Study' for c in chunks)
    assert {c['metadata']['page_number'] for c in chunks} == {1, 2}


def test_scanned_and_corrupted_pdf_handling(client):
    scanned_bytes = _build_text_pdf_bytes([''])
    resp_scanned = client.post(
        '/api/papers/upload',
        files={'file': ('scanned_doc.pdf', scanned_bytes, 'application/pdf')},
        data={'title': 'Scanned Document', 'authors': 'Scan Author'},
    )
    assert resp_scanned.status_code == 201
    scanned_paper = resp_scanned.json()['paper']
    assert scanned_paper['processing_status'] == 'scanned_no_text'
    assert scanned_paper['chunk_count'] == 0

    sum_resp = client.post('/api/ai/summarize', json={'paper_id': scanned_paper['id']})
    assert sum_resp.status_code == 400
    assert 'scanned' in sum_resp.json()['error'].lower()

    corrupted_bytes = b'%PDF-1.4\n%%corrupted-garbage-without-xref-or-pages'
    resp_corrupt = client.post(
        '/api/papers/upload',
        files={'file': ('corrupt.pdf', corrupted_bytes, 'application/pdf')},
        data={'title': 'Corrupt PDF'},
    )
    assert resp_corrupt.status_code == 400
    papers_list = client.get('/api/papers').json()['papers']
    assert all(p['title'] != 'Corrupt PDF' for p in papers_list)


def test_upload_indexing_chromadb_persistence_semantic_search_rag_and_delete(
    monkeypatch, client
):
    monkeypatch.setattr('app.services.paper_service.embed_texts', _deterministic_embed)
    monkeypatch.setattr(
        'app.services.rag_service.embed_query',
        lambda q: _deterministic_embed([q])[0],
    )

    pdf_bytes = _build_text_pdf_bytes(
        [
            'Retrieval Augmented Generation grounds language models using dense passage retrieval.',
            'Dense retrieval encodes passages into embeddings while BM25 matches exact lexical terms.',
        ]
    )
    upload_resp = client.post(
        '/api/papers/upload',
        files={'file': ('rag_paper.pdf', pdf_bytes, 'application/pdf')},
        data={
            'title': 'RAG Architecture Paper',
            'authors': 'Patrick Lewis',
            'publication_year': '2024',
        },
    )
    assert upload_resp.status_code == 201
    paper = upload_resp.json()['paper']
    assert paper['processing_status'] == 'indexed'
    assert paper['page_count'] == 2
    assert paper['chunk_count'] >= 2
    assert paper['has_extracted_text'] is True

    initial_chunks = paper['chunk_count']
    reindex_resp = client.post(f"/api/papers/{paper['id']}/reindex")
    assert reindex_resp.status_code == 200
    assert reindex_resp.json()['paper']['chunk_count'] == initial_chunks

    discover_resp = client.get('/api/discover?q=dense+retrieval+embeddings&scope=all')
    assert discover_resp.status_code == 200
    discover_data = discover_resp.json()
    assert discover_data['count'] >= 1
    assert discover_data['results'][0]['title'] == 'RAG Architecture Paper'
    assert discover_data['results'][0]['page_number'] in (1, 2)

    mock_groq = MagicMock()
    mock_groq.chat.completions.create.return_value = SimpleNamespace(
        model='llama-3.3-70b-versatile',
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content='### Evidence from Your Uploaded Papers\nDense retrieval uses embeddings [RAG Architecture Paper, p. 2].'
                )
            )
        ],
        usage=SimpleNamespace(prompt_tokens=60, completion_tokens=30, total_tokens=90),
    )
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_groq)

    rag_resp = client.post(
        '/api/ai/chat',
        json={'message': 'How does dense retrieval work?', 'paper_id': paper['id']},
    )
    assert rag_resp.status_code == 200
    rag_body = rag_resp.json()
    assert rag_body['grounded'] is True
    assert rag_body['evidence_status'] == 'grounded'
    assert len(rag_body['sources']) >= 1
    assert rag_body['sources'][0]['title'] == 'RAG Architecture Paper'

    mock_groq.chat.completions.create.return_value = SimpleNamespace(
        model='llama-3.3-70b-versatile',
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content='{"research_objective":"Study RAG","problem_statement":"Hallucinations","methodology":"Dense retrieval","important_findings":"Improved grounding","conclusion":"Effective","limitations":"Not specified","future_research_scope":"Scaling"}'
                )
            )
        ],
        usage=SimpleNamespace(prompt_tokens=50, completion_tokens=40, total_tokens=90),
    )
    sum_resp = client.post('/api/ai/summarize', json={'paper_id': paper['id']})
    assert sum_resp.status_code == 200
    assert sum_resp.json()['text_source'] == 'extracted_pdf'

    del_resp = client.delete(f"/api/papers/{paper['id']}")
    assert del_resp.status_code == 200

    health_resp = client.get('/api/health').json()
    assert health_resp['rag']['total_chunks'] == 0


def test_embedding_failure_preserves_extracted_text_and_allows_retry(monkeypatch, client):
    def _fail_embed(_texts):
        raise EmbeddingServiceError('Model download unavailable')

    monkeypatch.setattr('app.services.paper_service.embed_texts', _fail_embed)

    pdf_bytes = _build_text_pdf_bytes(
        ['Federated learning enables decentralized model training across edge devices.']
    )
    resp = client.post(
        '/api/papers/upload',
        files={'file': ('fed.pdf', pdf_bytes, 'application/pdf')},
        data={'title': 'Federated Learning'},
    )
    assert resp.status_code == 201
    paper = resp.json()['paper']
    assert paper['processing_status'] == 'failed'
    assert paper['has_extracted_text'] is True

    monkeypatch.setattr('app.services.paper_service.embed_texts', _deterministic_embed)
    retry_resp = client.post(f"/api/papers/{paper['id']}/reindex")
    assert retry_resp.status_code == 200
    assert retry_resp.json()['paper']['processing_status'] == 'indexed'
    assert retry_resp.json()['paper']['chunk_count'] >= 1


def test_sqlite_migration_preserves_existing_phase2_records(tmp_path):
    db_path = tmp_path / 'legacy_phase2.db'
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE papers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            authors TEXT NOT NULL DEFAULT '',
            publication_year INTEGER,
            abstract TEXT NOT NULL DEFAULT '',
            journal TEXT NOT NULL DEFAULT '',
            doi TEXT NOT NULL DEFAULT '',
            file_path TEXT NOT NULL DEFAULT '',
            upload_date TEXT NOT NULL DEFAULT '2026-01-01T00:00:00Z'
        );
        INSERT INTO papers (title, authors, publication_year)
        VALUES ('Legacy Phase 2 Paper', 'Author X', 2023);
        """
    )
    conn.commit()
    conn.close()

    class LegacyDbConfig(TestingConfig):
        DATABASE_PATH = str(db_path)
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')

    migrated_app = create_app(LegacyDbConfig)
    client = make_authenticated_client(migrated_app)
    resp = client.get('/api/papers')
    assert resp.status_code == 200
    papers = resp.json()['papers']
    assert len(papers) == 1
    assert papers[0]['title'] == 'Legacy Phase 2 Paper'
    assert papers[0]['processing_status'] == 'pending'
