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
    class IsolatedWorkspaceConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'workspace_isolation.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        CHROMA_COLLECTION_NAME = 'test_workspace_isolation'
        CHUNK_SIZE = 160
        CHUNK_OVERLAP = 30
        RAG_MIN_SIMILARITY = 0.15

    return create_app(IsolatedWorkspaceConfig)


def test_two_user_accounts_have_complete_data_and_vector_isolation(app, monkeypatch):
    monkeypatch.setattr('app.services.paper_service.embed_texts', _deterministic_embed)
    monkeypatch.setattr('app.services.rag_service.embed_query', lambda q: _deterministic_embed([q])[0])
    monkeypatch.setattr('app.services.evaluation_service.embed_texts', _deterministic_embed)

    alice = make_authenticated_client(app, email='alice@college.edu', full_name='Alice')
    bob = make_authenticated_client(app, email='bob@college.edu', full_name='Bob')

    # Alice uploads an indexed PDF paper
    alice_paper = alice.post(
        '/api/papers/upload',
        files={
            'file': (
                'alice_rag.pdf',
                _build_text_pdf_bytes(
                    [
                        'Alice secret retrieval augmented generation experiment achieves 94% dense recall.',
                        'Overlapping chunk boundary strategies reduced hallucinated citations.',
                    ]
                ),
                'application/pdf',
            )
        },
        data={'title': 'Alice Confidential RAG Paper', 'authors': 'Alice', 'publication_year': '2025'},
    ).json()['paper']
    assert alice_paper['processing_status'] == 'indexed'

    # Alice saves a citation, summary, finding, and evaluation
    alice_cit = alice.post(
        '/api/citations',
        json={'paper_id': alice_paper['id'], 'citation_style': 'APA', 'citation_text': 'Alice (2025).'},
    ).json()['citation']

    alice_sum = alice.post(
        '/api/workspace/summaries',
        json={
            'paper_id': alice_paper['id'],
            'paper_title': alice_paper['title'],
            'summary_markdown': '### Objective\nDense retrieval study.',
        },
    ).json()['summary']

    alice_finding = alice.post(
        '/api/workspace/findings',
        json={
            'paper_id': alice_paper['id'],
            'title': 'Dense Recall Gain',
            'finding_text': 'Achieved 94% dense recall on private benchmark.',
            'topic': 'RAG',
        },
    ).json()['finding']

    judge_json = json.dumps(
        {
            'answer_relevance_score': 0.9,
            'answer_relevance_reason': 'Relevant.',
            'answer_correctness_score': 0.9,
            'answer_correctness_reason': 'Correct.',
            'faithfulness_score': 0.95,
            'faithfulness_reason': 'Grounded.',
            'source_support_reason': 'Cited.',
        }
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        model='llama-3.3-70b-versatile',
        choices=[SimpleNamespace(message=SimpleNamespace(content=judge_json))],
        usage=None,
    )
    monkeypatch.setattr('app.services.groq_service.get_groq_client', lambda: mock_client)

    alice_eval = alice.post(
        '/api/evaluations',
        json={
            'question': 'What recall did Alice achieve?',
            'answer': 'Alice achieved 94% recall.',
            'paper_id': alice_paper['id'],
            'auto_retrieve': True,
        },
    ).json()['evaluation']

    # Bob must see ZERO of Alice's data across every workspace endpoint
    assert bob.get('/api/papers').json()['count'] == 0
    assert bob.get('/api/citations').json()['count'] == 0
    assert bob.get('/api/history').json()['count'] == 0
    assert bob.get('/api/evaluations').json()['count'] == 0
    assert bob.get('/api/discover/comparisons').json()['count'] == 0
    assert bob.get('/api/workspace/summaries').json()['count'] == 0
    assert bob.get('/api/workspace/findings').json()['count'] == 0

    bob_overview = bob.get('/api/workspace/overview').json()
    assert bob_overview['counts']['papers'] == 0
    assert bob_overview['counts']['summaries'] == 0
    assert bob_overview['counts']['findings'] == 0

    # Bob's semantic search must NOT return Alice's ChromaDB vectors
    bob_discover = bob.get('/api/discover?q=dense+retrieval+recall').json()
    assert bob_discover['count'] == 0
    assert bob_discover['indexed_papers_count'] == 0

    # Bob cannot read, summarize, cite, or delete Alice's resources
    assert bob.get(f"/api/papers/{alice_paper['id']}").status_code == 404
    assert bob.delete(f"/api/papers/{alice_paper['id']}").status_code == 404
    assert bob.post('/api/ai/summarize', json={'paper_id': alice_paper['id']}).status_code == 404
    assert bob.post(
        '/api/citations',
        json={'paper_id': alice_paper['id'], 'citation_style': 'APA', 'citation_text': 'Hijack'},
    ).status_code == 404
    assert bob.delete(f"/api/citations/{alice_cit['id']}").status_code == 404
    assert bob.delete(f"/api/workspace/summaries/{alice_sum['id']}").status_code == 404
    assert bob.delete(f"/api/workspace/findings/{alice_finding['id']}").status_code == 404
    assert bob.delete(f"/api/evaluations/{alice_eval['id']}").status_code == 404

    # Bob clearing his own history leaves Alice's history intact
    bob.delete('/api/history')
    assert alice.get('/api/history').json()['count'] >= 4

    # Alice still retains all her private records cleanly
    alice_overview = alice.get('/api/workspace/overview').json()
    assert alice_overview['counts']['papers'] == 1
    assert alice_overview['counts']['summaries'] == 1
    assert alice_overview['counts']['findings'] == 1
    assert alice_overview['counts']['citations'] == 1
    assert alice_overview['counts']['evaluations'] == 1
