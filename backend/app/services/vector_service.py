import threading
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_config
from app.logging_config import get_logger
from app.services.embedding_service import get_expected_embedding_dimension

_logger = get_logger('research_nexus.vector')


class VectorStoreError(Exception):
    """Raised when ChromaDB vector operations fail."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


_CHROMA_LOCK = threading.Lock()
_CLIENTS: dict[str, object] = {}


def _detect_stored_dimension(collection) -> int | None:
    meta = getattr(collection, 'metadata', None) or {}
    meta_dim = meta.get('embedding_dimension')
    if meta_dim is not None:
        try:
            return int(meta_dim)
        except (TypeError, ValueError):
            pass

    try:
        sample = collection.peek(limit=1)
        embeddings = sample.get('embeddings')
        if embeddings is not None and len(embeddings) > 0:
            return len(embeddings[0])
    except Exception:
        return None
    return None


def _get_client(persist_dir: str):
    client = _CLIENTS.get(persist_dir)
    if client is None:
        try:
            client = chromadb.PersistentClient(
                path=persist_dir,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            _CLIENTS[persist_dir] = client
        except Exception as exc:
            raise VectorStoreError('Failed to initialize persistent vector store.') from exc
    return client


def _get_collection(
    reset_on_mismatch: bool = True,
    expected_dim: int | None = None,
):
    cfg = get_config()
    persist_dir = str(
        Path(
            cfg.get('CHROMA_PERSIST_DIR')
            or (Path(__file__).resolve().parent.parent / 'chroma_db')
        ).resolve()
    )
    collection_name = (
        cfg.get('CHROMA_COLLECTION_NAME') or 'research_nexus_papers'
    ).strip()
    target_dim = expected_dim if expected_dim is not None else get_expected_embedding_dimension()

    Path(persist_dir).mkdir(parents=True, exist_ok=True)

    with _CHROMA_LOCK:
        client = _get_client(persist_dir)
        try:
            collection = client.get_or_create_collection(
                name=collection_name,
                metadata={
                    'hnsw:space': 'cosine',
                    'embedding_dimension': int(target_dim),
                },
            )
        except Exception as exc:
            raise VectorStoreError('Failed to access vector collection.') from exc

        total = 0
        try:
            total = collection.count()
        except Exception:
            total = 0

        stored_dim = _detect_stored_dimension(collection)
        if stored_dim is not None and stored_dim != int(target_dim):
            if total == 0 or reset_on_mismatch:
                _logger.warning(
                    "ChromaDB collection '%s' dimension (%s) mismatches expected (%s); recreating collection cleanly.",
                    collection_name,
                    stored_dim,
                    target_dim,
                )
                try:
                    client.delete_collection(name=collection_name)
                    collection = client.get_or_create_collection(
                        name=collection_name,
                        metadata={
                            'hnsw:space': 'cosine',
                            'embedding_dimension': int(target_dim),
                        },
                    )
                except Exception as exc:
                    raise VectorStoreError(
                        'Failed to reset ChromaDB collection after embedding dimension change.'
                    ) from exc

        return collection


def paper_has_vectors(paper_id: int) -> bool:
    """Return True if any vectors are currently indexed for paper_id at the active dimension."""
    collection = _get_collection(reset_on_mismatch=True)
    try:
        existing = collection.get(where={'paper_id': int(paper_id)}, limit=1)
        return bool(existing and existing.get('ids'))
    except Exception:
        return False


def delete_paper_vectors(paper_id: int) -> None:
    """Remove all stored vector chunks associated with paper_id."""
    collection = _get_collection(reset_on_mismatch=False)
    try:
        collection.delete(where={'paper_id': int(paper_id)})
    except Exception as exc:
        raise VectorStoreError(
            f'Failed to delete stored vectors for paper {paper_id}.'
        ) from exc


def upsert_paper_chunks(
    paper_id: int,
    chunks: list[dict],
    embeddings: list[list[float]],
) -> int:
    """
    Replace any existing vectors for paper_id and upsert fresh chunks cleanly
    to prevent duplicate indexing.
    """
    if len(chunks) != len(embeddings):
        raise VectorStoreError('Chunk count does not match embedding count.', status_code=500)
    if not chunks:
        return 0

    batch_dim = len(embeddings[0]) if embeddings[0] else 0
    if batch_dim == 0:
        raise VectorStoreError('Chunk embeddings cannot be empty.', status_code=500)
    for vec in embeddings:
        if len(vec) != batch_dim:
            raise VectorStoreError(
                f'Inconsistent chunk embedding dimensions in batch ({len(vec)} != {batch_dim}).',
                status_code=500,
            )

    collection = _get_collection(reset_on_mismatch=True, expected_dim=batch_dim)
    try:
        # Remove any stale chunks for this paper_id before upserting
        collection.delete(where={'paper_id': int(paper_id)})

        ids = [c['chunk_id'] for c in chunks]
        documents = [c['text'] for c in chunks]
        metadatas = [dict(c['metadata']) for c in chunks]

        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        return len(ids)
    except VectorStoreError:
        raise
    except Exception as exc:
        raise VectorStoreError('Failed to store document vectors in ChromaDB.') from exc


def query_similar_chunks(
    query_embedding: list[float],
    top_k: int = 5,
    paper_id: int | None = None,
    min_similarity: float | None = None,
    user_id: int | None = None,
) -> list[dict]:
    """Query ChromaDB for top-k semantically similar passages scoped by user/paper."""
    if not query_embedding:
        raise VectorStoreError('Query embedding cannot be empty.', status_code=500)

    collection = _get_collection(reset_on_mismatch=True, expected_dim=len(query_embedding))
    try:
        total_items = collection.count()
        if total_items == 0:
            return []

        n_results = min(max(1, int(top_k)), total_items)
        query_kwargs: dict = {
            'query_embeddings': [query_embedding],
            'n_results': n_results,
            'include': ['documents', 'metadatas', 'distances'],
        }
        filters: list[dict] = []
        if paper_id is not None:
            filters.append({'paper_id': int(paper_id)})
        if user_id is not None:
            filters.append({'user_id': int(user_id)})
        if len(filters) == 1:
            query_kwargs['where'] = filters[0]
        elif len(filters) > 1:
            query_kwargs['where'] = {'$and': filters}

        raw = collection.query(**query_kwargs)
    except Exception as exc:
        raise VectorStoreError('Failed to query semantic vector index.') from exc

    ids_list = (raw.get('ids') or [[]])[0]
    docs_list = (raw.get('documents') or [[]])[0]
    metas_list = (raw.get('metadatas') or [[]])[0]
    dists_list = (raw.get('distances') or [[]])[0]

    results: list[dict] = []
    for chunk_id, doc_text, meta, dist in zip(
        ids_list, docs_list, metas_list, dists_list, strict=False
    ):
        meta = meta or {}
        similarity = round(max(0.0, 1.0 - float(dist)), 4)
        if min_similarity is not None and similarity < min_similarity:
            continue
        results.append(
            {
                'chunk_id': chunk_id,
                'text': doc_text,
                'paper_id': meta.get('paper_id'),
                'title': meta.get('title', 'Untitled Paper'),
                'page_number': meta.get('page_number'),
                'chunk_index': meta.get('chunk_index'),
                'similarity_score': similarity,
            }
        )

    return results


def get_vector_store_stats() -> dict:
    """Return non-sensitive ChromaDB vector collection counts and dimension."""
    try:
        collection = _get_collection(reset_on_mismatch=False)
        return {
            'collection': collection.name,
            'total_chunks': collection.count(),
            'stored_dimension': _detect_stored_dimension(collection),
        }
    except Exception:
        return {
            'collection': 'unknown',
            'total_chunks': 0,
            'stored_dimension': None,
        }
