"""
Embedding Generation Service for Research Nexus.

Supports two interchangeable embedding providers configured via EMBEDDING_PROVIDER:
- "local": Local Hugging Face Sentence Transformers (e.g. all-MiniLM-L6-v2, 384-d) for offline/local runs.
- "jina" (or "api"): Jina Embeddings v3 REST API (https://api.jina.ai/v1/embeddings) over httpx
  for low-memory cloud deployments (avoids loading PyTorch/transformers into 512 MB containers).
"""

import os
import threading
import time

import httpx

from app.config import get_config
from app.logging_config import get_logger

os.environ.setdefault('HF_HUB_DISABLE_XET', '1')
os.environ.setdefault('HF_HUB_DISABLE_SYMLINKS_WARNING', '1')

_logger = get_logger('research_nexus.embeddings')
_VALID_JINA_MRL_DIMENSIONS = {32, 64, 128, 256, 512, 768, 1024}
_JINA_BATCH_SIZE = 64


class EmbeddingServiceError(Exception):
    """Raised when embedding generation fails."""

    def __init__(self, message: str, status_code: int = 503):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


_MODEL_LOCK = threading.Lock()
_LOADED_MODELS: dict = {}


def get_embedding_provider() -> str:
    """Return active embedding provider ('jina' or 'local')."""
    raw = (get_config().get('EMBEDDING_PROVIDER') or 'local').strip().lower()
    if raw in {'jina', 'api', 'jina_api'}:
        return 'jina'
    return 'local'


def get_embedding_model_name() -> str:
    """Return the configured embedding model identifier for the active provider."""
    cfg = get_config()
    if get_embedding_provider() == 'jina':
        return (cfg.get('JINA_EMBEDDING_MODEL') or 'jina-embeddings-v3').strip()
    return (cfg.get('EMBEDDING_MODEL') or 'sentence-transformers/all-MiniLM-L6-v2').strip()


def get_expected_embedding_dimension() -> int:
    """Return expected vector dimension for the active embedding provider and model."""
    cfg = get_config()
    if get_embedding_provider() == 'jina':
        dim = int(cfg.get('JINA_EMBEDDING_DIMENSIONS') or 512)
        if dim not in _VALID_JINA_MRL_DIMENSIONS:
            raise EmbeddingServiceError(
                f'Unsupported JINA_EMBEDDING_DIMENSIONS={dim}. Allowed: {sorted(_VALID_JINA_MRL_DIMENSIONS)}.',
                status_code=500,
            )
        return dim
    return int(cfg.get('EMBEDDING_DIMENSION') or 384)


def _get_local_model():
    model_name = (get_config().get('EMBEDDING_MODEL') or 'sentence-transformers/all-MiniLM-L6-v2').strip()
    with _MODEL_LOCK:
        if model_name in _LOADED_MODELS:
            return _LOADED_MODELS[model_name]

        try:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(model_name)
            _LOADED_MODELS[model_name] = model
            return model
        except Exception as exc:
            _logger.warning('Failed to load local SentenceTransformer model=%s: %s', model_name, exc)
            raise EmbeddingServiceError(
                f"Unable to load embedding model '{model_name}'. Verify installation or network cache."
            ) from exc


def _embed_via_jina_api(texts: list[str], task: str = 'retrieval.passage') -> list[list[float]]:
    cfg = get_config()
    api_key = (cfg.get('JINA_API_KEY') or '').strip()
    if not api_key:
        raise EmbeddingServiceError(
            'Jina Embeddings API key (JINA_API_KEY) is not configured on the backend.',
            status_code=503,
        )

    api_url = (cfg.get('JINA_API_URL') or 'https://api.jina.ai/v1/embeddings').strip()
    model = get_embedding_model_name()
    dimensions = get_expected_embedding_dimension()
    timeout_seconds = float(cfg.get('JINA_TIMEOUT_SECONDS') or 30.0)

    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json',
    }
    all_vectors: list[list[float]] = []

    with httpx.Client(timeout=timeout_seconds) as client:
        for start in range(0, len(texts), _JINA_BATCH_SIZE):
            batch = texts[start : start + _JINA_BATCH_SIZE]
            payload = {
                'model': model,
                'task': task,
                'dimensions': dimensions,
                'normalized': True,
                'input': batch,
            }

            response = None
            last_exc: Exception | None = None
            for attempt in range(3):
                try:
                    response = client.post(api_url, headers=headers, json=payload)
                    last_exc = None
                except httpx.TimeoutException as exc:
                    last_exc = exc
                    if attempt < 2:
                        time.sleep(0.8 * (2**attempt))
                        continue
                    _logger.warning('Jina embedding API request timed out after retries.')
                    raise EmbeddingServiceError(
                        'Embedding service timed out. Please try again.', status_code=504
                    ) from exc
                except httpx.RequestError as exc:
                    _logger.warning('Jina embedding API connection failed: %s', exc)
                    raise EmbeddingServiceError(
                        'Unable to connect to Jina Embeddings service.', status_code=502
                    ) from exc

                if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                    time.sleep(0.8 * (2**attempt))
                    continue
                break

            if last_exc is not None or response is None:
                raise EmbeddingServiceError('Embedding generation failed.', status_code=502)

            if response.status_code == 401:
                _logger.error('Jina embedding API rejected authentication for model=%s', model)
                raise EmbeddingServiceError(
                    'Jina API authentication failed. Verify JINA_API_KEY on the backend.',
                    status_code=502,
                )
            if response.status_code == 429:
                _logger.warning('Jina embedding API rate limit exceeded for model=%s', model)
                raise EmbeddingServiceError(
                    'Embedding API rate limit exceeded. Please wait briefly and try again.',
                    status_code=429,
                )
            if response.status_code >= 400:
                detail = ''
                try:
                    detail = str((response.json() or {}).get('detail') or '').strip()
                except Exception:
                    detail = ''
                _logger.warning(
                    'Jina embedding API returned HTTP %s: %s',
                    response.status_code,
                    detail or response.text[:160],
                )
                raise EmbeddingServiceError(
                    detail or 'Embedding service returned an upstream error.',
                    status_code=502,
                )

            try:
                body = response.json()
                items = body.get('data') or []
                items_sorted = sorted(items, key=lambda item: int(item.get('index', 0)))
                batch_vectors = [list(item['embedding']) for item in items_sorted]
            except (ValueError, KeyError, TypeError) as exc:
                raise EmbeddingServiceError(
                    'Received invalid response payload from Jina Embeddings API.',
                    status_code=502,
                ) from exc

            if len(batch_vectors) != len(batch):
                raise EmbeddingServiceError(
                    'Jina Embeddings API returned an incomplete batch.',
                    status_code=502,
                )
            for vec in batch_vectors:
                if len(vec) != dimensions:
                    raise EmbeddingServiceError(
                        f'Embedding dimension mismatch from Jina API: expected {dimensions}, got {len(vec)}.',
                        status_code=502,
                    )
            all_vectors.extend(batch_vectors)

    return all_vectors


def embed_texts(texts: list[str], task: str = 'retrieval.passage') -> list[list[float]]:
    """Generate normalized dense vector embeddings for document passages or text snippets."""
    if not texts:
        return []

    cleaned = [t.strip() for t in texts if isinstance(t, str) and t.strip()]
    if not cleaned:
        return []

    if get_embedding_provider() == 'jina':
        return _embed_via_jina_api(cleaned, task=task)

    model = _get_local_model()
    try:
        vectors = model.encode(
            cleaned,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [vec.tolist() if hasattr(vec, 'tolist') else list(vec) for vec in vectors]
    except Exception as exc:
        raise EmbeddingServiceError('Failed to generate document embeddings.') from exc


def embed_query(query: str) -> list[float]:
    """Generate a normalized dense vector embedding for a single search query."""
    if not isinstance(query, str) or not query.strip():
        raise EmbeddingServiceError('Search query cannot be empty.', status_code=400)
    vectors = embed_texts([query.strip()], task='retrieval.query')
    if not vectors:
        raise EmbeddingServiceError('Failed to generate query embedding.')
    return vectors[0]
