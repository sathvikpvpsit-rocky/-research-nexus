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
    class IsolatedComparisonConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'comparison_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        CHROMA_COLLECTION_NAME = 'test_comparison_papers'
        CHUNK_SIZE = 160
        CHUNK_OVERLAP = 30

    return create_app(IsolatedComparisonConfig)


@pytest.fixture()
def client(app):
    return make_authenticated_client(app)


def test_ten_dimension_paper_comparison_rag_and_persistence(monkeypatch, client):
    monkeypatch.setattr('app.services.paper_service.embed_texts', _deterministic_embed)
    monkeypatch.setattr('app.services.rag_service.embed_query', lambda q: _deterministic_embed([q])[0])

    p1 = client.post(
        '/api/papers/upload',
        files={
            'file': (
                'rag_comp.pdf',
                _build_text_pdf_bytes(
                    [
                        'Objective: reduce citation hallucination using 900-char dense retrieval.',
                        'Results: Top-5 recall improved by 18.4% on 120 Computer Science PDFs.',
                    ]
                ),
                'application/pdf',
            )
        },
        data={'title': 'Grounded RAG Synthesis', 'authors': 'A. Sharma', 'publication_year': '2025'},
    ).json()['paper']

    p2 = client.post(
        '/api/papers/upload',
        files={
            'file': (
                'fed_comp.pdf',
                _build_text_pdf_bytes(
                    [
                        'Objective: protect patient privacy via FedProx with differential privacy.',
                        'Results: AUROC 0.861 across 7 hospital datasets with 4.6% rural clinic recall gap.',
                    ]
                ),
                'application/pdf',
            )
        },
        data={'title': 'Federated Clinical Privacy', 'authors': 'M. Verma', 'publication_year': '2024'},
    ).json()['paper']

    dims_payload = [
        {'key': 'research_objectives', 'label': 'Research Objectives', 'values': {str(p1['id']): 'Reduce hallucinations', str(p2['id']): 'Preserve EHR privacy'}},
        {'key': 'problem_statements', 'label': 'Problem Statements', 'values': {str(p1['id']): 'Unverified citations', str(p2['id']): 'HIPAA data silos'}},
        {'key': 'research_methodologies', 'label': 'Research Methodologies', 'values': {str(p1['id']): 'Dense RAG chunking', str(p2['id']): 'Federated aggregation'}},
        {'key': 'datasets_used', 'label': 'Datasets Used', 'values': {str(p1['id']): '120 CS PDFs', str(p2['id']): '7 hospital cohorts'}},
        {'key': 'algorithms_and_models', 'label': 'Algorithms & Models', 'values': {str(p1['id']): 'all-MiniLM-L6-v2', str(p2['id']): 'FedProx + DP'}},
        {'key': 'experimental_results', 'label': 'Experimental Results', 'values': {str(p1['id']): '+18.4% recall', str(p2['id']): '0.861 AUROC'}},
        {'key': 'strengths', 'label': 'Strengths', 'values': {str(p1['id']): 'Page-level grounding', str(p2['id']): 'Zero raw record sharing'}},
        {'key': 'limitations', 'label': 'Limitations', 'values': {str(p1['id']): 'No OCR support', str(p2['id']): '4.6% rural recall gap'}},
        {'key': 'research_contributions', 'label': 'Research Contributions', 'values': {str(p1['id']): 'Thresholded citation prompt', str(p2['id']): 'Non-IID privacy audit'}},
        {'key': 'future_research_directions', 'label': 'Future Research Directions', 'values': {str(p1['id']): 'Hybrid BM25 fusion', str(p2['id']): 'Fairness-aware clipping'}},
    ]
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        model='llama-3.3-70b-versatile',
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(
                        {
                            'dimensions': dims_payload,
                            'overall_summary': 'Paper 1 advances grounded citation synthesis while Paper 2 protects privacy.',
                            'source_references': ['Grounded RAG Synthesis p.1-2', 'Federated Clinical Privacy p.1-2'],
                        }
                    )
                )
            )
        ],
        usage=None,
    )
    monkeypatch.setattr('app.services.groq_service.get_groq_client', lambda: mock_client)

    comp_resp = client.post(
        '/api/discover/compare',
        json={'paper_ids': [p1['id'], p2['id']], 'focus': 'datasets and experimental metrics'},
    )
    assert comp_resp.status_code == 200
    body = comp_resp.json()
    assert body['id'] is not None
    assert len(body['dimensions']) == 10
    assert {d['key'] for d in body['dimensions']} == {d['key'] for d in dims_payload}
    assert 'grounded citation synthesis' in body['overall_summary'].lower()
    assert len(body['sources']) >= 2
    assert 'Overall Comparison Summary' in body['comparison']

    list_resp = client.get('/api/discover/comparisons')
    assert list_resp.status_code == 200
    assert list_resp.json()['count'] == 1

    del_resp = client.delete(f"/api/discover/comparisons/{body['id']}")
    assert del_resp.status_code == 200
    assert client.get('/api/discover/comparisons').json()['count'] == 0
