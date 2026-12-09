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
    class IsolatedDiscoveryConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'discovery_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')
        CHROMA_COLLECTION_NAME = 'test_discovery_papers'
        CHUNK_SIZE = 180
        CHUNK_OVERLAP = 40
        RAG_TOP_K = 4
        RAG_MIN_SIMILARITY = 0.25
        GROQ_API_KEY = 'gsk_test_discovery_key_1234567890'
        GROQ_MODEL = 'openai/gpt-oss-120b'

    return create_app(IsolatedDiscoveryConfig)


@pytest.fixture()
def client(app):
    return make_authenticated_client(app)


def _patch_embeddings(monkeypatch):
    monkeypatch.setattr('app.services.paper_service.embed_texts', _deterministic_embed)
    monkeypatch.setattr('app.services.rag_service.embed_query', lambda q: _deterministic_embed([q])[0])


def _seed_sample_papers(client):
    p1 = client.post(
        '/api/papers/upload',
        files={
            'file': (
                'dense_rag.pdf',
                _build_text_pdf_bytes(
                    [
                        'Dense retrieval outperforms sparse BM25 matching for multi-document RAG queries.',
                        'Overlapping 900-character chunks improved citation recall across academic PDFs.',
                    ]
                ),
                'application/pdf',
            )
        },
        data={
            'title': 'Dense Retrieval vs BM25 in RAG',
            'authors': 'A. Sharma',
            'publication_year': '2025',
            'journal': 'ACL Workshop',
            'abstract': 'Evaluates dense retrieval and RAG grounding.',
        },
    ).json()['paper']

    p2 = client.post(
        '/api/papers/upload',
        files={
            'file': (
                'fed_privacy.pdf',
                _build_text_pdf_bytes(
                    [
                        'Federated averaging preserves patient privacy under differential privacy bounds.',
                        'Site heterogeneity causes client drift unless proximal regularization is used.',
                    ]
                ),
                'application/pdf',
            )
        },
        data={
            'title': 'Federated Privacy in Clinical Models',
            'authors': 'M. Verma',
            'publication_year': '2024',
            'journal': 'IEEE TMI',
            'abstract': 'Applies differential privacy to federated clinical risk prediction.',
        },
    ).json()['paper']

    p3 = client.post(
        '/api/papers',
        json={
            'title': 'Sparse Metadata Retrieval Note',
            'authors': 'K. Rao',
            'publication_year': '2023',
            'journal': 'InfoSys',
            'abstract': 'Discusses hybrid retrieval weighting in academic search.',
        },
    ).json()['paper']

    return p1, p2, p3


def test_discover_sorting_and_status_filters(client, monkeypatch):
    _patch_embeddings(monkeypatch)
    _seed_sample_papers(client)

    res_indexed = client.get('/api/discover?status=indexed&sort=title')
    assert res_indexed.status_code == 200
    data_indexed = res_indexed.json()
    titles = [p['title'] for p in data_indexed['library_matches']]
    assert titles == [
        'Dense Retrieval vs BM25 in RAG',
        'Federated Privacy in Clinical Models',
    ]

    res_attention = client.get('/api/discover?status=needs_attention')
    assert res_attention.status_code == 200
    assert [p['title'] for p in res_attention.json()['library_matches']] == [
        'Sparse Metadata Retrieval Note'
    ]


def test_recommend_papers_ranks_semantic_and_returns_topics(client, monkeypatch):
    _patch_embeddings(monkeypatch)
    _seed_sample_papers(client)

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        model='openai/gpt-oss-120b',
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(
                        {
                            'related_topics': [
                                {
                                    'topic': 'Hybrid BM25 + Dense Reranking',
                                    'rationale': 'Combines lexical exactness with semantic recall.',
                                },
                                {
                                    'topic': 'Chunk Boundary Ablations',
                                    'rationale': 'Evaluates citation precision under sliding windows.',
                                },
                            ]
                        }
                    )
                )
            )
        ],
        usage=None,
    )
    monkeypatch.setattr('app.services.groq_service.get_groq_client', lambda: mock_client)

    res = client.post(
        '/api/discover/recommend',
        json={'query': 'dense retrieval BM25 RAG', 'sort': 'relevance', 'top_k': 5},
    )
    assert res.status_code == 200
    body = res.json()
    assert body['count'] >= 1
    top = body['recommendations'][0]
    assert top['title'] == 'Dense Retrieval vs BM25 in RAG'
    assert top['evidence_type'] == 'full_text_semantic'
    assert top['matched_pages']
    assert len(body['related_topics']) == 2


def test_recommend_papers_survives_ai_outage(client, monkeypatch):
    _patch_embeddings(monkeypatch)
    _seed_sample_papers(client)
    monkeypatch.setattr('app.services.rag_service.is_groq_configured', lambda: False)

    res = client.post('/api/discover/recommend', json={'query': 'federated privacy'})
    assert res.status_code == 200
    body = res.json()
    assert body['recommendations'][0]['title'] == 'Federated Privacy in Clinical Models'
    assert body['related_topics'] == []


def test_extract_research_insights_separates_grounded_and_ai_synthesis(client, monkeypatch):
    _patch_embeddings(monkeypatch)
    p1, _, _ = _seed_sample_papers(client)

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        model='openai/gpt-oss-120b',
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=json.dumps(
                        {
                            'key_concepts': [
                                {
                                    'name': 'Overlapping Chunk Retrieval',
                                    'explanation': 'Preserves context across page boundaries.',
                                    'citation': 'Dense Retrieval vs BM25 in RAG, p. 2',
                                }
                            ],
                            'research_gaps': [
                                {
                                    'gap': 'Multimodal table parsing',
                                    'rationale': 'Current chunking focuses on prose streams.',
                                    'grounded_in': 'Dense Retrieval vs BM25 in RAG, p. 1-2',
                                }
                            ],
                            'related_topics': [
                                {
                                    'topic': 'Cross-Encoder Passage Reranking',
                                    'why_relevant': 'Improves top-k ordering.',
                                }
                            ],
                            'synthesis_markdown': (
                                '## Verified Concepts from Library Evidence\n'
                                '- Dense retrieval outperformed BM25 [Dense Retrieval vs BM25 in RAG, p. 1].\n\n'
                                '## AI-Identified Research Gaps & Next Questions\n'
                                '- Evaluate table extraction accuracy.'
                            ),
                        }
                    )
                )
            )
        ],
        usage=None,
    )
    monkeypatch.setattr('app.services.groq_service.get_groq_client', lambda: mock_client)

    res = client.post(
        '/api/discover/insights',
        json={'query': 'dense retrieval BM25 RAG', 'paper_ids': [p1['id']]},
    )
    assert res.status_code == 200
    data = res.json()
    assert data['evidence_status'] == 'grounded'
    assert len(data['grounded_evidence']) >= 1
    assert data['key_concepts'][0]['name'] == 'Overlapping Chunk Retrieval'
    assert data['research_gaps'][0]['gap'] == 'Multimodal table parsing'
    assert 'Verified Concepts from Library Evidence' in data['synthesis_markdown']


def test_compare_methodologies_validation_and_synthesis(client, monkeypatch):
    _patch_embeddings(monkeypatch)
    p1, p2, p3 = _seed_sample_papers(client)

    bad_res = client.post('/api/discover/compare', json={'paper_ids': [p1['id']]})
    assert bad_res.status_code == 400

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        model='openai/gpt-oss-120b',
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=(
                        '## Methodology Comparison Table\n\n'
                        '| Paper | Core Objective | Methodology |\n'
                        '| --- | --- | --- |\n'
                        '| Dense Retrieval vs BM25 in RAG | Passage recall | Overlapping chunk embeddings |\n'
                        '| Federated Privacy in Clinical Models | Patient privacy | Federated averaging + DP |'
                    )
                )
            )
        ],
        usage=None,
    )
    monkeypatch.setattr('app.services.groq_service.get_groq_client', lambda: mock_client)

    res = client.post(
        '/api/discover/compare',
        json={'paper_ids': [p1['id'], p2['id'], p3['id']], 'focus': 'methodology and privacy'},
    )
    assert res.status_code == 200
    data = res.json()
    basis_map = {p['id']: p['evidence_basis'] for p in data['papers']}
    assert basis_map[p1['id']] == 'full_text'
    assert basis_map[p2['id']] == 'full_text'
    assert basis_map[p3['id']] == 'abstract_only'
    assert 'Methodology Comparison Table' in data['comparison']
