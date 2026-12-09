import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from groq import APITimeoutError, AuthenticationError, RateLimitError

from app import create_app
from app.config import TestingConfig
from tests.conftest import make_authenticated_client


def _mock_groq_completion(content: str, model: str = 'llama-3.3-70b-versatile'):
    return SimpleNamespace(
        model=model,
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=42, completion_tokens=58, total_tokens=100),
    )


def _dummy_httpx_response(status_code: int) -> httpx.Response:
    req = httpx.Request('POST', 'https://api.groq.com/openai/v1/chat/completions')
    return httpx.Response(status_code=status_code, request=req)


@pytest.fixture()
def app(tmp_path):
    class IsolatedAiConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'test_ai.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        AI_MAX_PROMPT_CHARS = 500

    return create_app(IsolatedAiConfig)


@pytest.fixture()
def client(app):
    return make_authenticated_client(app)


def test_health_and_ai_status_do_not_expose_api_key(client):
    health_resp = client.get('/api/health')
    assert health_resp.status_code == 200
    health_text = health_resp.text
    assert 'test-groq-api-key' not in health_text
    assert health_resp.json()['ai']['configured'] is True

    status_resp = client.get('/api/ai/status')
    assert status_resp.status_code == 200
    assert 'test-groq-api-key' not in status_resp.text
    assert status_resp.json()['configured'] is True


def test_ai_chat_with_history_and_paper_context(monkeypatch, client):
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_completion(
        'Dense retrieval uses vector embeddings to match semantic meaning.'
    )
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_client)

    paper_resp = client.post(
        '/api/papers',
        json={
            'title': 'Dense Passage Retrieval',
            'authors': 'Vladimir Karpukhin',
            'publication_year': 2020,
            'abstract': 'We show that retrieval can be practically implemented using dense representations.',
        },
    )
    paper_id = paper_resp.json()['paper']['id']

    chat_resp = client.post(
        '/api/ai/chat',
        json={
            'message': 'How does dense retrieval differ from BM25?',
            'history': [
                {'role': 'user', 'content': 'What is information retrieval?'},
                {'role': 'assistant', 'content': 'It is the process of finding relevant documents.'},
            ],
            'paper_id': paper_id,
            'model': 'llama-3.3-70b-versatile',
        },
    )
    assert chat_resp.status_code == 200
    data = chat_resp.json()
    assert 'Dense retrieval' in data['answer']
    assert data['paper_context']['id'] == paper_id
    assert data['usage']['total_tokens'] == 100

    sent_messages = mock_client.chat.completions.create.call_args.kwargs['messages']
    assert any('What is information retrieval?' in m['content'] for m in sent_messages)
    assert any('Dense Passage Retrieval' in m['content'] for m in sent_messages)


def test_ai_summarize_requires_extracted_text_or_abstract(monkeypatch, client):
    paper_without_text = client.post(
        '/api/papers',
        json={'title': 'Metadata Only Paper', 'authors': 'Author A', 'publication_year': 2024},
    ).json()['paper']

    no_text_resp = client.post(
        '/api/ai/summarize',
        json={'paper_id': paper_without_text['id']},
    )
    assert no_text_resp.status_code == 400
    assert 'does not have extracted text or a stored abstract yet' in no_text_resp.json()['error']

    summary_json = json.dumps(
        {
            'research_objective': 'Evaluate RAG accuracy.',
            'problem_statement': 'LLMs hallucinate without grounding.',
            'methodology': 'Combine dense retriever with generator.',
            'important_findings': 'Improves open-domain QA accuracy.',
            'conclusion': 'Non-parametric memory helps factual recall.',
            'limitations': 'Index update cost.',
            'future_research_scope': 'Joint retriever-generator pretraining.',
        }
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_completion(summary_json)
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_client)

    ok_resp = client.post(
        '/api/ai/summarize',
        json={
            'text': 'Retrieval-augmented generation combines a pretrained seq2seq model with a dense vector index of Wikipedia.',
            'mode': 'structured',
        },
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body['sections']['research_objective'] == 'Evaluate RAG accuracy.'
    assert body['sections']['future_research_scope'] == 'Joint retriever-generator pretraining.'


def test_ai_explore_topic_questions_and_literature_assistant(monkeypatch, client):
    topic_json = json.dumps(
        {
            'topic_overview': 'Federated learning trains models across decentralized clients.',
            'key_concepts': ['FedAvg', 'Differential Privacy'],
            'research_directions': ['Personalized FL'],
            'potential_research_questions': ['How to mitigate non-IID client drift?'],
            'related_keywords': ['Edge AI', 'Secure Aggregation'],
            'possible_challenges': ['Communication bottlenecks'],
        }
    )
    questions_json = json.dumps(
        {
            'questions': [
                {
                    'question': 'How does client heterogeneity impact convergence?',
                    'rationale': 'Non-IID data degrades global weights.',
                    'approach': 'Compare FedAvg and FedProx.',
                }
            ]
        }
    )

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        _mock_groq_completion(topic_json),
        _mock_groq_completion(questions_json),
        _mock_groq_completion('Structured comparison of FedAvg vs FedProx.'),
    ]
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_client)

    topic_resp = client.post('/api/ai/explore-topic', json={'topic': 'Federated Learning'})
    assert topic_resp.status_code == 200
    assert topic_resp.json()['key_concepts'] == ['FedAvg', 'Differential Privacy']

    q_resp = client.post('/api/ai/generate-questions', json={'topic': 'Federated Learning', 'count': 1})
    assert q_resp.status_code == 200
    assert len(q_resp.json()['questions']) == 1

    lit_resp = client.post(
        '/api/ai/literature-assistant',
        json={'query': 'Compare FedAvg and FedProx', 'task_type': 'comparison'},
    )
    assert lit_resp.status_code == 200
    assert 'FedAvg' in lit_resp.json()['response']


def test_ai_validation_missing_key_invalid_model_and_errors(monkeypatch, app, client):
    # Invalid / empty / oversized requests
    assert (
        client.post(
            '/api/ai/chat',
            content='bad',
            headers={'Content-Type': 'application/json'},
        ).status_code
        == 400
    )
    assert client.post('/api/ai/chat', json={'message': '   '}).status_code == 400
    assert client.post('/api/ai/chat', json={'message': 'x' * 501}).status_code == 400
    assert client.post('/api/ai/generate-questions', json={'topic': 'NLP', 'count': 99}).status_code == 400

    # Invalid model
    bad_model = client.post(
        '/api/ai/chat',
        json={'message': 'Hello', 'model': 'non-existent-model-xyz'},
    )
    assert bad_model.status_code == 400
    assert 'Unsupported model' in bad_model.json()['error']

    # Missing API key -> 503
    app.state.config['GROQ_API_KEY'] = ''
    missing_key_resp = client.post('/api/ai/chat', json={'message': 'Hello'})
    assert missing_key_resp.status_code == 503
    app.state.config['GROQ_API_KEY'] = 'test-groq-api-key'

    # Rate limit -> 429
    rate_limit_client = MagicMock()
    rate_limit_client.chat.completions.create.side_effect = RateLimitError(
        message='rate limited',
        response=_dummy_httpx_response(429),
        body=None,
    )
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: rate_limit_client)
    assert client.post('/api/ai/chat', json={'message': 'Hello'}).status_code == 429

    # Timeout -> 504
    timeout_client = MagicMock()
    timeout_client.chat.completions.create.side_effect = APITimeoutError(
        request=httpx.Request('POST', 'https://api.groq.com/openai/v1/chat/completions')
    )
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: timeout_client)
    assert client.post('/api/ai/chat', json={'message': 'Hello'}).status_code == 504

    # Auth failure -> 503 without leaking key
    auth_client = MagicMock()
    auth_client.chat.completions.create.side_effect = AuthenticationError(
        message='invalid test-groq-api-key',
        response=_dummy_httpx_response(401),
        body=None,
    )
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: auth_client)
    auth_resp = client.post('/api/ai/chat', json={'message': 'Hello'})
    assert auth_resp.status_code == 503
    assert 'test-groq-api-key' not in auth_resp.text
