import logging

import pytest

from app import create_app
from app.config import TestingConfig
from app.logging_config import SensitiveDataRedactingFilter
from app.services.embedding_service import (
    EmbeddingServiceError,
    embed_query,
    embed_texts,
    get_embedding_model_name,
    get_embedding_provider,
    get_expected_embedding_dimension,
)
from app.services.paper_service import remove_stored_file
from app.services.vector_service import get_vector_store_stats, query_similar_chunks
from tests.conftest import make_authenticated_client
from tests.test_rag import _build_text_pdf_bytes


@pytest.fixture()
def jina_app(tmp_path):
    class JinaConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'jina_deploy.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        CHROMA_COLLECTION_NAME = 'test_jina_papers'
        EMBEDDING_PROVIDER = 'jina'
        JINA_API_KEY = 'jina_test_secret_token_value_12345'
        JINA_EMBEDDING_MODEL = 'jina-embeddings-v3'
        JINA_EMBEDDING_DIMENSIONS = 512

    return create_app(JinaConfig)


def test_jina_embedding_provider_tasks_dimensions_retries_and_security(monkeypatch, jina_app):
    captured_requests = []

    class FakeResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload
            self.text = str(payload)

        def json(self):
            return self._payload

    class FakeHttpxClient:
        def __init__(self, *args, **kwargs):
            self.calls = 0

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, headers=None, json=None):
            captured_requests.append({'url': url, 'headers': headers, 'json': json})
            # First passage call returns transient 429 to exercise backoff retry
            if len(captured_requests) == 1:
                return FakeResponse(429, {'detail': 'Rate limit hit'})
            inputs = json['input']
            # Return reversed index order to ensure index-based alignment
            data = [
                {'index': idx, 'embedding': [0.02 * (idx + 1)] * 512}
                for idx in reversed(range(len(inputs)))
            ]
            return FakeResponse(200, {'model': json['model'], 'data': data})

    monkeypatch.setattr('app.services.embedding_service.httpx.Client', FakeHttpxClient)
    monkeypatch.setattr('app.services.embedding_service.time.sleep', lambda _s: None)

    client = make_authenticated_client(jina_app)
    health = client.get('/api/health')
    assert health.status_code == 200
    health_data = health.json()
    assert health_data['rag']['embedding_provider'] == 'jina'
    assert health_data['rag']['embedding_model'] == 'jina-embeddings-v3'
    assert health_data['rag']['embedding_dimension'] == 512
    assert 'jina_test_secret_token_value_12345' not in health.text

    # Confirm logging redactor strips Jina keys
    record = logging.LogRecord(
        name='test',
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg='Using key jina_secret_example_token_99999 on request',
        args=(),
        exc_info=None,
    )
    assert SensitiveDataRedactingFilter().filter(record)
    assert 'jina_secret_example_token_99999' not in record.getMessage()
    assert '[REDACTED_JINA_KEY]' in record.getMessage()

    # Exercise embed_texts + embed_query inside configured app
    assert get_embedding_provider() == 'jina'
    assert get_embedding_model_name() == 'jina-embeddings-v3'
    assert get_expected_embedding_dimension() == 512

    passage_vecs = embed_texts(['First chunk', 'Second chunk'])
    assert len(passage_vecs) == 2
    assert len(passage_vecs[0]) == 512
    # Verified index sorting preserved vector alignment
    assert passage_vecs[0][0] < passage_vecs[1][0]

    query_vec = embed_query('What is dense retrieval?')
    assert len(query_vec) == 512

    # Check tasks and Authorization header
    assert captured_requests[1]['json']['task'] == 'retrieval.passage'
    assert captured_requests[1]['json']['dimensions'] == 512
    assert captured_requests[2]['json']['task'] == 'retrieval.query'
    assert captured_requests[2]['headers']['Authorization'] == 'Bearer jina_test_secret_token_value_12345'

    # Missing JINA_API_KEY raises safe 503 error
    jina_app.state.config['JINA_API_KEY'] = ''
    with pytest.raises(EmbeddingServiceError):
        embed_query('missing key check')


def test_chromadb_handles_dimension_switch_and_reindexes_from_stored_text(monkeypatch, tmp_path):
    db_path = str(tmp_path / 'dim_switch.db')
    upload_dir = str(tmp_path / 'uploads')
    chroma_dir = str(tmp_path / 'chroma_db')

    class LocalAppConfig(TestingConfig):
        DATABASE_PATH = db_path
        UPLOAD_FOLDER = upload_dir
        CHROMA_PERSIST_DIR = chroma_dir
        CHROMA_COLLECTION_NAME = 'shared_switch_collection'
        EMBEDDING_PROVIDER = 'local'
        EMBEDDING_DIMENSION = 384

    local_app = create_app(LocalAppConfig)
    monkeypatch.setattr(
        'app.services.paper_service.embed_texts',
        lambda texts: [[0.1] * 384 for _ in texts],
    )
    client_local = make_authenticated_client(local_app, email='switcher@college.edu')
    upload_resp = client_local.post(
        '/api/papers/upload',
        files={
            'file': (
                'switch.pdf',
                _build_text_pdf_bytes(
                    [
                        'Dense retrieval latency was 142 ms in tests while improving Top-5 citation recall by 18.4 percent across 120 academic PDFs.'
                    ]
                ),
                'application/pdf',
            )
        },
        data={'title': 'Switch Dimension Paper'},
    )
    assert upload_resp.status_code == 201
    paper = upload_resp.json()['paper']
    assert paper['processing_status'] == 'indexed'
    assert get_vector_store_stats()['stored_dimension'] == 384

    # Simulate ephemeral file removal + switching provider to 512-d Jina API
    remove_stored_file(paper['file_path'], upload_dir)

    class JinaAppConfig(TestingConfig):
        DATABASE_PATH = db_path
        UPLOAD_FOLDER = upload_dir
        CHROMA_PERSIST_DIR = chroma_dir
        CHROMA_COLLECTION_NAME = 'shared_switch_collection'
        EMBEDDING_PROVIDER = 'jina'
        JINA_API_KEY = 'jina_switch_key_123456'
        JINA_EMBEDDING_DIMENSIONS = 512

    jina_app = create_app(JinaAppConfig)
    monkeypatch.setattr(
        'app.services.paper_service.embed_texts',
        lambda texts: [[0.25] * 512 for _ in texts],
    )
    client_jina = make_authenticated_client(jina_app, email='switcher@college.edu')

    # Querying before re-index handles 384 -> 512 mismatch cleanly without crashing
    matches = query_similar_chunks([0.25] * 512, top_k=3)
    assert matches == []
    assert get_vector_store_stats()['total_chunks'] == 0

    # Re-indexing succeeds from stored SQLite extracted_text even with raw PDF deleted
    reindex_resp = client_jina.post(f"/api/papers/{paper['id']}/reindex")
    assert reindex_resp.status_code == 200
    assert reindex_resp.json()['paper']['processing_status'] == 'indexed'
    assert get_vector_store_stats()['stored_dimension'] == 512

    # Direct process_and_index_paper sanity check also holds 512-d matches
    matches_after = query_similar_chunks([0.25] * 512, top_k=3)
    assert len(matches_after) >= 1
