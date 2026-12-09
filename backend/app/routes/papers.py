from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.config import get_config
from app.schemas import (
    DeleteMessageResponse,
    PaperCreateRequest,
    PaperListResponse,
    PaperSingleResponse,
)
from app.services.auth_service import require_current_user
from app.services.paper_service import (
    PayloadTooLargeError,
    ValidationError,
    create_paper_record,
    delete_paper_by_id,
    get_paper_by_id,
    list_papers,
    process_and_index_paper,
    validate_and_save_pdf,
)

router = APIRouter(
    prefix='/api/papers',
    tags=['Papers'],
    dependencies=[Depends(require_current_user)],
)


def _path_stem(filename: str | None) -> str:
    if not filename:
        return ''
    base = filename.rsplit('.', 1)[0]
    return base.replace('_', ' ').replace('-', ' ').strip()


@router.get('', response_model=PaperListResponse, summary='List uploaded academic papers')
def handle_list_papers(
    q: str = Query(default='', description='Search substring across title, authors, journal, and abstract.'),
    year: str = Query(default='', description='Filter by publication year or "all".'),
):
    try:
        papers = list_papers(
            upload_folder=get_config()['UPLOAD_FOLDER'],
            query=q,
            year=year,
        )
        return {'papers': papers, 'count': len(papers)}
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    '',
    response_model=PaperSingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Create a metadata-only paper record',
)
def handle_create_paper(payload: PaperCreateRequest):
    try:
        paper = create_paper_record(
            data=payload.model_dump(),
            upload_folder=get_config()['UPLOAD_FOLDER'],
        )
        return {'paper': paper}
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    '/upload',
    response_model=PaperSingleResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Upload an academic PDF paper, extract text, and index vectors',
)
def handle_upload_paper(
    file: UploadFile | None = File(default=None),
    title: str | None = Form(default=None),
    authors: str = Form(default=''),
    publication_year: str = Form(default=''),
    abstract: str = Form(default=''),
    journal: str = Form(default=''),
    doi: str = Form(default=''),
):
    if file is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Missing file field in multipart form data.',
        )

    upload_folder = get_config()['UPLOAD_FOLDER']
    try:
        stored_name = validate_and_save_pdf(file, upload_folder)
        fallback_title = _path_stem(file.filename)
        metadata = {
            'title': title or fallback_title,
            'authors': authors,
            'publication_year': publication_year,
            'abstract': abstract,
            'journal': journal,
            'doi': doi,
        }
        paper = create_paper_record(
            data=metadata,
            upload_folder=upload_folder,
            file_path=stored_name,
        )
        try:
            processed_paper = process_and_index_paper(
                paper['id'],
                upload_folder,
                reject_corrupted=True,
            )
        except ValidationError:
            delete_paper_by_id(paper['id'], upload_folder)
            raise

        return {'paper': processed_paper}
    except PayloadTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    '/{paper_id}/reindex',
    response_model=PaperSingleResponse,
    summary='Retry or force PDF extraction and vector indexing',
)
def handle_reindex_paper(paper_id: int):
    upload_folder = get_config()['UPLOAD_FOLDER']
    existing = get_paper_by_id(paper_id, upload_folder)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Paper with id {paper_id} was not found.',
        )

    try:
        updated = process_and_index_paper(paper_id, upload_folder, force=True)
        return {'paper': updated}
    except ValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    '/{paper_id}',
    response_model=PaperSingleResponse,
    summary='Get paper details by ID',
)
def handle_get_paper(paper_id: int):
    paper = get_paper_by_id(paper_id, get_config()['UPLOAD_FOLDER'])
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Paper with id {paper_id} was not found.',
        )
    return {'paper': paper}


@router.delete(
    '/{paper_id}',
    response_model=DeleteMessageResponse,
    summary='Delete a paper across SQLite3, disk storage, and ChromaDB',
)
def handle_delete_paper(paper_id: int):
    deleted = delete_paper_by_id(paper_id, get_config()['UPLOAD_FOLDER'])
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f'Paper with id {paper_id} was not found.',
        )
    return {'message': 'Paper deleted successfully.', 'id': paper_id}
