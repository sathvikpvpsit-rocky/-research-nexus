import sqlite3
from pathlib import Path

import pytest

from app import create_app
from app.config import TestingConfig
from tests.conftest import make_authenticated_client


@pytest.fixture()
def app(tmp_path):
    class IsolatedTestConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'test_research_nexus.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        MAX_UPLOAD_MB = 1
        MAX_CONTENT_LENGTH = 1 * 1024 * 1024

    return create_app(IsolatedTestConfig)


@pytest.fixture()
def client(app):
    return make_authenticated_client(app)


def test_health_and_database_initialization(app, client):
    response = client.get('/api/health')
    assert response.status_code == 200
    payload = response.json()
    assert payload['status'] == 'ok'
    assert payload['database'] == 'connected'

    conn = sqlite3.connect(app.state.config['DATABASE_PATH'])
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    conn.close()
    assert {'papers', 'citations', 'research_history', 'activities'}.issubset(tables)


def test_openapi_swagger_and_redoc_available(client):
    docs_resp = client.get('/docs')
    assert docs_resp.status_code == 200
    assert 'SwaggerUIBundle' in docs_resp.text

    redoc_resp = client.get('/redoc')
    assert redoc_resp.status_code == 200

    schema_resp = client.get('/openapi.json')
    assert schema_resp.status_code == 200
    schema = schema_resp.json()
    assert schema['info']['title'] == 'Research Nexus API'
    for path in (
        '/api/health',
        '/api/dashboard/stats',
        '/api/papers',
        '/api/papers/upload',
        '/api/citations',
        '/api/history',
        '/api/discover',
        '/api/search/semantic',
        '/api/discover/recommend',
        '/api/discover/insights',
        '/api/discover/compare',
        '/api/ai/status',
        '/api/ai/chat',
        '/api/ai/summarize',
        '/api/ai/explore-topic',
        '/api/ai/generate-questions',
        '/api/ai/literature-assistant',
    ):
        assert path in schema['paths']


def test_dashboard_stats_start_at_zero(client):
    response = client.get('/api/dashboard/stats')
    assert response.status_code == 200
    data = response.json()
    assert data['stats']['total_papers'] == 0
    assert data['stats']['total_citations'] == 0
    assert data['stats']['history_count'] == 0
    assert data['stats']['activities_count'] == 0
    assert data['recent_papers'] == []


def test_paper_creation_retrieval_filtering_and_deletion(client):
    create_resp = client.post(
        '/api/papers',
        json={
            'title': 'Retrieval-Augmented Generation for Knowledge-Intensive NLP',
            'authors': 'Patrick Lewis, Ethan Perez',
            'publication_year': 2020,
            'journal': 'NeurIPS',
            'doi': '10.5555/3495724.3496517',
            'abstract': 'Combining parametric and non-parametric memory.',
        },
    )
    assert create_resp.status_code == 201
    paper = create_resp.json()['paper']
    paper_id = paper['id']
    assert paper['title'].startswith('Retrieval-Augmented')
    assert paper['publication_year'] == 2020

    list_resp = client.get('/api/papers?q=Retrieval&year=2020')
    assert list_resp.status_code == 200
    assert list_resp.json()['count'] == 1

    get_resp = client.get(f'/api/papers/{paper_id}')
    assert get_resp.status_code == 200
    assert get_resp.json()['paper']['id'] == paper_id

    del_resp = client.delete(f'/api/papers/{paper_id}')
    assert del_resp.status_code == 200

    missing_resp = client.get(f'/api/papers/{paper_id}')
    assert missing_resp.status_code == 404


def _make_valid_one_page_pdf() -> bytes:
    return (
        b'%PDF-1.4\n'
        b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n'
        b'2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n'
        b'3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n'
        b'xref\n0 4\n'
        b'0000000000 65535 f \n'
        b'0000000009 00000 n \n'
        b'0000000058 00000 n \n'
        b'0000000115 00000 n \n'
        b'trailer\n<< /Size 4 /Root 1 0 R >>\n'
        b'startxref\n190\n%%EOF\n'
    )


def test_pdf_upload_validation_and_storage(app, client):
    upload_resp = client.post(
        '/api/papers/upload',
        files={'file': ('attention_paper.pdf', _make_valid_one_page_pdf(), 'application/pdf')},
        data={
            'title': 'Attention Is All You Need',
            'authors': 'Ashish Vaswani, Noam Shazeer',
            'publication_year': '2017',
            'journal': 'NeurIPS',
        },
    )
    assert upload_resp.status_code == 201
    uploaded = upload_resp.json()['paper']
    assert uploaded['file_path'].endswith('_attention_paper.pdf')
    assert uploaded['file_size'] > 0
    stored_file = Path(app.state.config['UPLOAD_FOLDER']) / uploaded['file_path']
    assert stored_file.is_file()

    # Reject non-PDF extension
    bad_ext = client.post(
        '/api/papers/upload',
        files={'file': ('notes.txt', b'hello', 'text/plain')},
        data={'title': 'Notes'},
    )
    assert bad_ext.status_code == 400

    # Reject spoofed PDF without %PDF- header
    spoofed_pdf = client.post(
        '/api/papers/upload',
        files={'file': ('fake.pdf', b'NOT_A_PDF_DATA', 'application/pdf')},
        data={'title': 'Fake'},
    )
    assert spoofed_pdf.status_code == 400

    # Reject empty PDF
    empty_pdf = client.post(
        '/api/papers/upload',
        files={'file': ('empty.pdf', b'', 'application/pdf')},
        data={'title': 'Empty'},
    )
    assert empty_pdf.status_code == 400

    # Delete removes file from disk
    del_resp = client.delete(f"/api/papers/{uploaded['id']}")
    assert del_resp.status_code == 200
    assert not stored_file.exists()


def test_oversized_upload_returns_413(client):
    oversized = b'%PDF-1.4\n' + b'0' * (1024 * 1024 + 512)
    resp = client.post(
        '/api/papers/upload',
        files={'file': ('large.pdf', oversized, 'application/pdf')},
        data={'title': 'Too Large'},
    )
    assert resp.status_code == 413


def test_citations_storage_and_dashboard_stats(client):
    paper_resp = client.post(
        '/api/papers',
        json={'title': 'Deep Residual Learning', 'authors': 'Kaiming He', 'publication_year': 2016},
    )
    paper_id = paper_resp.json()['paper']['id']

    cit_resp = client.post(
        '/api/citations',
        json={
            'paper_id': paper_id,
            'citation_style': 'APA',
            'citation_text': 'He, K. (2016). Deep Residual Learning.',
        },
    )
    assert cit_resp.status_code == 201
    citation = cit_resp.json()['citation']
    assert citation['paper_id'] == paper_id
    assert citation['paper_title'] == 'Deep Residual Learning'

    list_resp = client.get('/api/citations')
    assert list_resp.status_code == 200
    assert list_resp.json()['count'] == 1

    stats_resp = client.get('/api/dashboard/stats')
    assert stats_resp.status_code == 200
    stats = stats_resp.json()['stats']
    assert stats['total_papers'] == 1
    assert stats['total_citations'] == 1
    assert stats['history_count'] >= 2

    history_resp = client.get('/api/history')
    assert history_resp.status_code == 200
    assert history_resp.json()['count'] >= 2

    del_cit = client.delete(f"/api/citations/{citation['id']}")
    assert del_cit.status_code == 200
    assert client.get('/api/citations').json()['count'] == 0


def test_error_handling_and_parameterized_safety(client):
    # Invalid JSON payload
    assert (
        client.post(
            '/api/papers',
            content='not-json',
            headers={'Content-Type': 'application/json'},
        ).status_code
        == 400
    )
    # Missing title
    assert client.post('/api/papers', json={'authors': 'Anon'}).status_code == 400
    # Invalid year
    assert client.post('/api/papers', json={'title': 'Valid', 'publication_year': 1700}).status_code == 400
    # Missing paper on GET/DELETE
    assert client.get('/api/papers/99999').status_code == 404
    assert client.delete('/api/papers/99999').status_code == 404
    # Invalid citation style & missing paper FK
    assert client.post('/api/citations', json={'citation_style': 'CHICAGO', 'citation_text': 'abc'}).status_code == 400
    assert client.post('/api/citations', json={'paper_id': 99999, 'citation_style': 'APA', 'citation_text': 'abc'}).status_code == 404
    # SQL-like string in query param does not break parameterized query
    injection_resp = client.get("/api/papers?q=' OR '1'='1")
    assert injection_resp.status_code == 200
    assert injection_resp.json()['count'] == 0


def test_cors_headers_for_local_frontend(client):
    allowed_origins = [
        'http://localhost:5173',
        'http://localhost:5174',
        'http://127.0.0.1:5174',
        'http://localhost:5175',
        'http://localhost:4173',
    ]
    for origin in allowed_origins:
        resp = client.get('/api/health', headers={'Origin': origin})
        assert resp.status_code == 200
        assert resp.headers.get('access-control-allow-origin') == origin

    # Preflight OPTIONS check from port 5174
    preflight = client.options(
        '/api/ai/chat',
        headers={
            'Origin': 'http://localhost:5174',
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'Content-Type',
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get('access-control-allow-origin') == 'http://localhost:5174'

    # Untrusted external origins must not receive CORS allowance
    blocked = client.get('/api/health', headers={'Origin': 'https://untrusted.example.com'})
    assert blocked.status_code == 200
    assert blocked.headers.get('access-control-allow-origin') is None


def test_security_path_traversal_and_secret_hygiene(client, app):
    from tests.test_rag import _build_text_pdf_bytes

    pdf_bytes = _build_text_pdf_bytes(['Path traversal verification content for academic repository.'])
    resp = client.post(
        '/api/papers/upload',
        files={'file': ('../../outside/../../evil.pdf', pdf_bytes, 'application/pdf')},
        data={'title': 'Traversal Safety Paper'},
    )
    assert resp.status_code == 201
    saved = resp.json()['paper']
    stored_path = Path(app.state.config['UPLOAD_FOLDER']).resolve() / Path(saved['file_path']).name
    assert stored_path.parent == Path(app.state.config['UPLOAD_FOLDER']).resolve()
    assert stored_path.is_file()

    # Invalid sort parameter is rejected cleanly with 400
    bad_sort = client.post(
        '/api/discover/recommend',
        json={'query': 'verification', 'sort': 'year_desc; DROP TABLE papers;'},
    )
    assert bad_sort.status_code == 400

    # Health and AI status endpoints must never leak credentials
    for endpoint in ('/api/health', '/api/ai/status'):
        raw = client.get(endpoint).text
        assert 'gsk_' not in raw
        assert 'GROQ_API_KEY' not in raw
