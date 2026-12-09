import logging
import sqlite3

import pytest

from app import create_app
from app.config import TestingConfig
from app.logging_config import SensitiveDataRedactingFilter
from app.services.vector_service import VectorStoreError
from tests.conftest import make_authenticated_client


@pytest.fixture()
def app(tmp_path):
    class IsolatedReliabilityConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'reliability_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')

    return create_app(IsolatedReliabilityConfig)


def test_logging_redacts_secrets_tokens_and_passwords():
    flt = SensitiveDataRedactingFilter()
    rec = logging.LogRecord(
        name='research_nexus',
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg='key=gsk_supersecretkey12345 auth=Bearer mySecretJwtToken999 {"password": "PlainPassword123"}',
        args=(),
        exc_info=None,
    )
    assert flt.filter(rec) is True
    assert 'gsk_supersecretkey12345' not in rec.msg
    assert 'mySecretJwtToken999' not in rec.msg
    assert 'PlainPassword123' not in rec.msg
    assert '[REDACTED_GROQ_KEY]' in rec.msg
    assert '[REDACTED_TOKEN]' in rec.msg
    assert '[REDACTED]' in rec.msg


def test_validation_ai_vector_and_sqlite_error_handling(app, monkeypatch):
    client = make_authenticated_client(app)

    # Empty question rejected with 400
    assert client.post('/api/ai/chat', json={'message': ''}).status_code == 400
    assert client.post('/api/notes', json={'title': '   ', 'content': 'abc'}).status_code == 400
    assert client.post('/api/export', json={'item_type': 'note', 'format': 'exe', 'content': 'abc'}).status_code == 400

    # ChromaDB unavailability handled gracefully on direct semantic search (503)
    def _fail_vector(*args, **kwargs):
        raise VectorStoreError('ChromaDB store temporarily unavailable.')

    monkeypatch.setattr('app.services.rag_service.query_similar_chunks', _fail_vector)
    sem_err = client.post('/api/search/semantic', json={'query': 'dense retrieval'})
    assert sem_err.status_code == 503
    assert 'unavailable' in sem_err.json()['error'].lower()

    # Discover gracefully degrades to metadata matches with semantic_warning when Chroma fails
    disc_res = client.get('/api/discover?q=retrieval&scope=all')
    assert disc_res.status_code == 200
    assert disc_res.json()['semantic_warning'] == 'ChromaDB store temporarily unavailable.'

    # SQLite failure returns safe 503 JSON without leaking internal stack traces
    def _fail_sqlite(*args, **kwargs):
        raise sqlite3.OperationalError('simulated database disk lock')

    monkeypatch.setattr('app.routes.dashboard.get_db', _fail_sqlite)
    db_err = client.get('/api/dashboard/stats')
    assert db_err.status_code == 503
    assert 'simulated database disk lock' not in db_err.text
    assert 'Database operation could not be completed' in db_err.json()['error']
