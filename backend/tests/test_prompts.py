import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app import create_app
from app.config import TestingConfig
from tests.conftest import make_authenticated_client


def _mock_completion(content: str, model: str = 'llama-3.3-70b-versatile'):
    return SimpleNamespace(
        model=model,
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=30, completion_tokens=40, total_tokens=70),
    )


@pytest.fixture()
def app(tmp_path):
    class IsolatedPromptConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'prompts_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')

    return create_app(IsolatedPromptConfig)


@pytest.fixture()
def client(app):
    return make_authenticated_client(app)


def test_prompt_catalog_exposes_five_techniques_and_four_roles(client):
    resp = client.get('/api/ai/prompts')
    assert resp.status_code == 200
    data = resp.json()
    technique_ids = {t['id'] for t in data['techniques']}
    role_ids = {r['id'] for r in data['roles']}
    assert technique_ids == {'zero_shot', 'few_shot', 'role_based', 'contextual', 'structured'}
    assert role_ids == {
        'research_assistant',
        'academic_researcher',
        'scientific_reviewer',
        'methodology_expert',
    }


def test_all_five_prompt_techniques_work_across_ai_workflows(monkeypatch, client):
    mock_client = MagicMock()
    monkeypatch.setattr('app.services.groq_service.Groq', lambda **kwargs: mock_client)

    # 1. Zero-Shot on Chat
    mock_client.chat.completions.create.return_value = _mock_completion('Direct zero-shot answer.')
    z_resp = client.post(
        '/api/ai/chat',
        json={
            'message': 'Define dense retrieval.',
            'use_rag': False,
            'prompt_technique': 'zero_shot',
        },
    )
    assert z_resp.status_code == 200
    assert z_resp.json()['prompt_metadata']['technique'] == 'zero_shot'
    sent_zero = mock_client.chat.completions.create.call_args.kwargs['messages']
    assert 'Zero-Shot' in sent_zero[0]['content']
    assert len(sent_zero) == 2  # system + user only

    # 2. Few-Shot on Chat (injects exemplar pair)
    mock_client.chat.completions.create.return_value = _mock_completion('Few-shot styled response.')
    f_resp = client.post(
        '/api/ai/chat',
        json={
            'message': 'Compare dense vs sparse search.',
            'use_rag': False,
            'prompt_technique': 'few_shot',
        },
    )
    assert f_resp.status_code == 200
    assert f_resp.json()['prompt_metadata']['technique'] == 'few_shot'
    sent_few = mock_client.chat.completions.create.call_args.kwargs['messages']
    assert len(sent_few) > 2
    assert 'cosine similarity threshold' in sent_few[1]['content']

    # 3. Role-Based on Summarizer
    sum_json = json.dumps(
        {
            'research_objective': 'Test objective.',
            'problem_statement': 'Test problem.',
            'methodology': 'Test method.',
            'important_findings': 'Test findings.',
            'conclusion': 'Test conclusion.',
            'limitations': 'Test limitations.',
            'future_research_scope': 'Test future work.',
        }
    )
    mock_client.chat.completions.create.return_value = _mock_completion(sum_json)
    r_resp = client.post(
        '/api/ai/summarize',
        json={
            'text': 'We evaluate overlapping 900-character chunking with 384-dimensional embeddings for citation precision.',
            'prompt_technique': 'role_based',
            'prompt_role': 'scientific_reviewer',
        },
    )
    assert r_resp.status_code == 200
    assert r_resp.json()['prompt_metadata']['technique'] == 'role_based'
    assert r_resp.json()['prompt_metadata']['role'] == 'scientific_reviewer'
    sent_role = mock_client.chat.completions.create.call_args.kwargs['messages']
    assert 'Scientific Paper Reviewer' in sent_role[0]['content']

    # 4. Structured on Topic Explorer & Question Generator
    topic_json = json.dumps(
        {
            'topic_overview': 'Overview text.',
            'key_concepts': ['Chunking'],
            'research_directions': ['Reranking'],
            'potential_research_questions': ['RQ1'],
            'related_keywords': ['RAG'],
            'possible_challenges': ['Latency'],
        }
    )
    mock_client.chat.completions.create.return_value = _mock_completion(topic_json)
    t_resp = client.post(
        '/api/ai/explore-topic',
        json={'topic': 'RAG Evaluation', 'prompt_technique': 'structured'},
    )
    assert t_resp.status_code == 200
    assert t_resp.json()['prompt_metadata']['technique'] == 'structured'

    q_json = json.dumps({'questions': [{'question': 'RQ1', 'rationale': 'R', 'approach': 'A'}]})
    mock_client.chat.completions.create.return_value = _mock_completion(q_json)
    q_resp = client.post(
        '/api/ai/generate-questions',
        json={'topic': 'RAG Evaluation', 'count': 1, 'prompt_technique': 'few_shot'},
    )
    assert q_resp.status_code == 200
    assert q_resp.json()['prompt_metadata']['technique'] == 'few_shot'

    # 5. Contextual on Research Gap Insights
    gap_json = json.dumps(
        {
            'key_concepts': [{'name': 'RAG', 'explanation': 'Grounded QA', 'citation': 'Library'}],
            'research_gaps': [{'gap': 'OCR support', 'rationale': 'Image PDFs', 'grounded_in': 'Notes'}],
            'related_topics': [{'topic': 'Hybrid search', 'why_relevant': 'Recall'}],
            'synthesis_markdown': '## Verified Concepts from Library Evidence\n- RAG',
        }
    )
    mock_client.chat.completions.create.return_value = _mock_completion(gap_json)
    g_resp = client.post(
        '/api/discover/insights',
        json={'query': 'RAG citation grounding', 'prompt_technique': 'contextual'},
    )
    assert g_resp.status_code == 200
    assert g_resp.json()['prompt_metadata']['technique'] == 'contextual'


def test_invalid_prompt_technique_or_role_returns_400(client):
    bad_tech = client.post(
        '/api/ai/chat',
        json={'message': 'Hello', 'prompt_technique': 'unknown_tech'},
    )
    assert bad_tech.status_code == 400
    assert 'Unsupported prompt_technique' in bad_tech.json()['error']

    bad_role = client.post(
        '/api/ai/chat',
        json={'message': 'Hello', 'prompt_role': 'unknown_role'},
    )
    assert bad_role.status_code == 400
    assert 'Unsupported prompt_role' in bad_role.json()['error']
