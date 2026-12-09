import io

import pytest
from pypdf import PdfReader

from app import create_app
from app.config import TestingConfig
from tests.conftest import make_authenticated_client


@pytest.fixture()
def app(tmp_path):
    class IsolatedNotesConfig(TestingConfig):
        DATABASE_PATH = str(tmp_path / 'notes_export_test.db')
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        CHROMA_PERSIST_DIR = str(tmp_path / 'chroma_db')

    return create_app(IsolatedNotesConfig)


def test_notes_crud_search_paper_attachment_and_isolation(app):
    alice = make_authenticated_client(app, email='alice.notes@college.edu', full_name='Alice Notes')
    bob = make_authenticated_client(app, email='bob.notes@college.edu', full_name='Bob Notes')

    paper = alice.post(
        '/api/papers',
        json={'title': 'Dense Passage Retrieval Paper', 'authors': 'V. Karpukhin', 'publication_year': 2020},
    ).json()['paper']

    # Create note attached to paper
    create_resp = alice.post(
        '/api/notes',
        json={
            'paper_id': paper['id'],
            'title': 'BM25 vs Dense Embeddings',
            'content': 'Dense vectors handle paraphrases cleanly while BM25 excels on rare entity names.',
            'topic': 'Information Retrieval',
            'tags': 'dense,bm25',
        },
    )
    assert create_resp.status_code == 201
    note = create_resp.json()['note']
    assert note['paper_title'] == 'Dense Passage Retrieval Paper'
    assert note['topic'] == 'Information Retrieval'

    # Search by query, topic, and paper_id
    assert alice.get('/api/notes?q=paraphrases').json()['count'] == 1
    assert alice.get('/api/notes?topic=Information%20Retrieval').json()['count'] == 1
    assert alice.get(f"/api/notes?paper_id={paper['id']}").json()['count'] == 1
    assert alice.get('/api/notes?q=nonexistent').json()['count'] == 0

    # Edit note
    upd_resp = alice.put(
        f"/api/notes/{note['id']}",
        json={'title': 'Updated Retrieval Notes', 'topic': 'Hybrid Search'},
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()['note']['title'] == 'Updated Retrieval Notes'
    assert upd_resp.json()['note']['topic'] == 'Hybrid Search'

    # Bob cannot list, edit, export, or delete Alice's note
    assert bob.get('/api/notes').json()['count'] == 0
    assert bob.put(f"/api/notes/{note['id']}", json={'title': 'Hijack'}).status_code == 404
    assert bob.delete(f"/api/notes/{note['id']}").status_code == 404
    assert bob.get(f"/api/export/note/{note['id']}?format=pdf").status_code == 404

    # Delete note
    assert alice.delete(f"/api/notes/{note['id']}").status_code == 200
    assert alice.get('/api/notes').json()['count'] == 0


def test_pdf_and_txt_exports_across_summaries_notes_findings_and_insights(app):
    alice = make_authenticated_client(app, email='exporter@college.edu', full_name='R. Nair')
    paper = alice.post(
        '/api/papers',
        json={'title': 'Grounded RAG Evaluation', 'authors': 'A. Sharma', 'publication_year': 2025},
    ).json()['paper']

    note = alice.post(
        '/api/notes',
        json={
            'paper_id': paper['id'],
            'title': 'Recall Benchmark Note',
            'content': 'Overlapping 900-character chunks improved Top-5 recall@page by 18.4 percent.',
            'topic': 'RAG',
        },
    ).json()['note']

    summary = alice.post(
        '/api/workspace/summaries',
        json={
            'paper_id': paper['id'],
            'paper_title': paper['title'],
            'summary_markdown': '### 1. Research Objective\nEvaluate citation grounding accuracy.',
        },
    ).json()['summary']

    finding = alice.post(
        '/api/workspace/findings',
        json={
            'paper_id': paper['id'],
            'title': 'Latency Measurement',
            'finding_text': 'Mean CPU retrieval latency remained 142 milliseconds.',
            'topic': 'Performance',
        },
    ).json()['finding']

    # 1. Export Note as readable multi-line PDF
    pdf_resp = alice.get(f"/api/export/note/{note['id']}?format=pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers['content-type'] == 'application/pdf'
    assert pdf_resp.content.startswith(b'%PDF-1.4')
    reader = PdfReader(io.BytesIO(pdf_resp.content))
    extracted = '\n'.join(p.extract_text() or '' for p in reader.pages)
    assert 'Recall Benchmark Note' in extracted
    assert 'Grounded RAG Evaluation' in extracted
    assert 'R. Nair' in extracted
    assert '18.4 percent' in extracted

    # 2. Export Note as TXT
    txt_resp = alice.get(f"/api/export/note/{note['id']}?format=txt")
    assert txt_resp.status_code == 200
    assert 'text/plain' in txt_resp.headers['content-type']
    assert 'Recall Benchmark Note' in txt_resp.text
    assert '18.4 percent' in txt_resp.text

    # 3. Export Saved Summary & Finding as PDF
    sum_pdf = alice.get(f"/api/export/summary/{summary['id']}?format=pdf")
    assert sum_pdf.status_code == 200
    assert 'Evaluate citation grounding' in (PdfReader(io.BytesIO(sum_pdf.content)).pages[0].extract_text() or '')

    find_txt = alice.get(f"/api/export/finding/{finding['id']}?format=txt")
    assert find_txt.status_code == 200
    assert '142 milliseconds' in find_txt.text

    # 4. Direct POST export for unsaved Research Insights & Paper Comparison
    ins_pdf = alice.post(
        '/api/export',
        json={
            'item_type': 'insight',
            'format': 'pdf',
            'title': 'RAG Research Gaps',
            'content': '## Open Gaps\n- Add table structure parsing and cross-encoder reranking.',
            'source_info': 'Grounded in 2 library PDFs',
        },
    )
    assert ins_pdf.status_code == 200
    assert b'%PDF-1.4' in ins_pdf.content[:12]
