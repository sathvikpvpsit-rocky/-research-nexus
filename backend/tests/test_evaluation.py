import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app import create_app
from app.config import TestingConfig
from tests.conftest import make_authenticated_client
from tests.test_rag import _build_text_pdf_bytes, _deterministic_embed


@pytest.fixture()
def app(tmp_path):
    class IsolatedEvalConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'eval_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        CHROMA_COLLECTION_NAME = 'test_eval_papers'
        CHUNK_SIZE = 150
        CHUNK_OVERLAP = 30
        RAG_TOP_K = 3
        RAG_MIN_SIMILARITY = 0.2

    return create_app(IsolatedEvalConfig)


@pytest.fixture()
def client(app):
    return make_authenticated_client(app)


def test_evaluation_metrics_catalog_and_empty_context_scoring(monkeypatch, client):
    metrics_resp = client.get('/api/evaluations/metrics')
    assert metrics_resp.status_code == 200
    keys = {m['key'] for m in metrics_resp.json()}
    assert keys == {
        'answer_relevance',
        'answer_correctness',
        'context_relevance',
        'faithfulness',
        'retrieval_quality',
        'source_support',
    }

    monkeypatch.setattr('app.services.evaluation_service.embed_texts', _deterministic_embed)
    judge_json = json.dumps(
        {
            'answer_relevance_score': 0.9,
            'answer_relevance_reason': 'Directly answers the question.',
            'answer_correctness_score': 0.85,
            'answer_correctness_reason': 'Matches standard retrieval concepts.',
            'faithfulness_score': 0.92,
            'faithfulness_reason': 'Grounded in supplied passage.',
            'source_support_reason': 'Explicit bracket citation matches source.',
        }
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        model='llama-3.3-70b-versatile',
        choices=[SimpleNamespace(message=SimpleNamespace(content=judge_json))],
        usage=None,
    )
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_client)

    # Without contexts, faithfulness/retrieval/source_support must honestly be 0.0
    no_ctx_resp = client.post(
        '/api/evaluations',
        json={
            'question': 'How does dense retrieval work?',
            'answer': 'Dense retrieval maps text to vector embeddings.',
            'contexts': [],
        },
    )
    assert no_ctx_resp.status_code == 201
    ev = no_ctx_resp.json()['evaluation']
    assert ev['scores']['context_relevance'] == 0.0
    assert ev['scores']['faithfulness'] == 0.0
    assert ev['scores']['retrieval_quality'] == 0.0
    assert ev['scores']['source_support'] == 0.0
    assert ev['scores']['answer_relevance'] > 0.0


def test_run_rag_and_evaluate_with_uploaded_pdf_and_persistence(monkeypatch, client):
    monkeypatch.setattr('app.services.paper_service.embed_texts', _deterministic_embed)
    monkeypatch.setattr('app.services.rag_service.embed_query', lambda q: _deterministic_embed([q])[0])
    monkeypatch.setattr('app.services.evaluation_service.embed_texts', _deterministic_embed)

    pdf_bytes = _build_text_pdf_bytes(
        [
            'Dense retrieval encodes passages into 384-dim embeddings for RAG grounding.',
            'Overlapping chunking improved retrieval recall across academic PDF documents.',
        ]
    )
    paper = client.post(
        '/api/papers/upload',
        files={'file': ('rag_eval.pdf', pdf_bytes, 'application/pdf')},
        data={'title': 'Dense Retrieval Evaluation Study', 'authors': 'A. Author'},
    ).json()['paper']

    judge_json = json.dumps(
        {
            'answer_relevance_score': 0.94,
            'answer_relevance_reason': 'Directly addresses dense retrieval.',
            'answer_correctness_score': 0.91,
            'answer_correctness_reason': 'Accurate against ground truth.',
            'faithfulness_score': 0.96,
            'faithfulness_reason': 'Every claim matches page 1.',
            'source_support_reason': 'Properly cites [Dense Retrieval Evaluation Study, p. 1].',
        }
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        SimpleNamespace(
            model='llama-3.3-70b-versatile',
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='Dense retrieval encodes passages into embeddings [Dense Retrieval Evaluation Study, p. 1].'
                    )
                )
            ],
            usage=None,
        ),
        SimpleNamespace(
            model='llama-3.3-70b-versatile',
            choices=[SimpleNamespace(message=SimpleNamespace(content=judge_json))],
            usage=None,
        ),
    ]
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_client)

    run_resp = client.post(
        '/api/evaluations/run-rag',
        json={
            'question': 'How does dense retrieval represent passages?',
            'reference_answer': 'It encodes passages into 384-dim dense embeddings.',
            'paper_id': paper['id'],
            'prompt_technique': 'contextual',
        },
    )
    assert run_resp.status_code == 201
    ev = run_resp.json()['evaluation']
    assert ev['paper_id'] == paper['id']
    assert len(ev['contexts']) >= 1
    assert ev['scores']['faithfulness'] > 0.7
    assert ev['scores']['retrieval_quality'] > 0.5
    assert ev['scores']['source_support'] > 0.5
    assert ev['scores']['overall_score'] > 0.6

    list_resp = client.get('/api/evaluations')
    assert list_resp.status_code == 200
    assert list_resp.json()['count'] == 1

    del_resp = client.delete(f"/api/evaluations/{ev['id']}")
    assert del_resp.status_code == 200
    assert client.get('/api/evaluations').json()['count'] == 0


def test_evaluation_handles_unparseable_judge_output_without_fake_scores(monkeypatch, client):
    monkeypatch.setattr('app.services.evaluation_service.embed_texts', _deterministic_embed)
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        model='llama-3.3-70b-versatile',
        choices=[SimpleNamespace(message=SimpleNamespace(content='Not valid JSON response'))],
        usage=None,
    )
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_client)

    fail_resp = client.post(
        '/api/evaluations',
        json={'question': 'What is RAG?', 'answer': 'Retrieval-Augmented Generation.'},
    )
    assert fail_resp.status_code == 502
    assert 'no scores were fabricated' in fail_resp.json()['error'].lower()
    assert client.get('/api/evaluations').json()['count'] == 0
