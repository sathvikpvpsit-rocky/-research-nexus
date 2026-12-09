import os
from contextvars import ContextVar, Token
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def _resolve_backend_path(raw_value: str | None, default_path: Path) -> str:
    cleaned = (raw_value or '').strip()
    if not cleaned:
        return str(default_path)
    candidate = Path(cleaned)
    return str(candidate if candidate.is_absolute() else (BASE_DIR / candidate).resolve())


class Config:
    """Base configuration for Research Nexus FastAPI backend."""

    TESTING = False
    SECRET_KEY = os.environ.get('APP_SECRET_KEY') or os.environ.get(
        'FLASK_SECRET_KEY', 'dev-local-research-nexus-key'
    )
    LOG_DIR = os.environ.get('LOG_DIR', str(BASE_DIR / 'logs')).strip()
    DATABASE_PATH = _resolve_backend_path(
        os.environ.get('DATABASE_PATH'),
        BASE_DIR / 'app' / 'database' / 'research_nexus.db',
    )
    UPLOAD_FOLDER = _resolve_backend_path(
        os.environ.get('UPLOAD_FOLDER'),
        BASE_DIR / 'app' / 'uploads',
    )
    MAX_UPLOAD_MB = int(os.environ.get('MAX_UPLOAD_MB', '16'))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    ALLOWED_EXTENSIONS = {'pdf'}

    raw_origins = os.environ.get(
        'CORS_ORIGINS',
        'http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174',
    )
    CORS_ORIGINS = [origin.strip().rstrip('/') for origin in raw_origins.split(',') if origin.strip()]
    CORS_ORIGIN_REGEX = os.environ.get('CORS_ORIGIN_REGEX', '').strip()
    ALLOW_VITE_DEV_ORIGINS = os.environ.get('ALLOW_VITE_DEV_ORIGINS', '1') == '1'

    # Groq Cloud Generative AI settings
    GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '').strip()
    GROQ_MODEL = os.environ.get('GROQ_MODEL', 'llama-3.3-70b-versatile').strip()
    raw_models = os.environ.get(
        'GROQ_ALLOWED_MODELS',
        'llama-3.3-70b-versatile,llama-3.1-8b-instant,meta-llama/llama-4-scout-17b-16e-instruct',
    )
    GROQ_ALLOWED_MODELS = [m.strip() for m in raw_models.split(',') if m.strip()]
    GROQ_TIMEOUT_SECONDS = float(os.environ.get('GROQ_TIMEOUT_SECONDS', '30'))
    AI_MAX_PROMPT_CHARS = int(os.environ.get('AI_MAX_PROMPT_CHARS', '24000'))
    AI_MAX_HISTORY_TURNS = int(os.environ.get('AI_MAX_HISTORY_TURNS', '12'))

    # Document Processing, Embeddings (local SentenceTransformers or Jina API) & ChromaDB Vector Store
    EMBEDDING_PROVIDER = os.environ.get('EMBEDDING_PROVIDER', 'local').strip().lower()
    EMBEDDING_MODEL = os.environ.get(
        'EMBEDDING_MODEL',
        'sentence-transformers/all-MiniLM-L6-v2',
    ).strip()
    EMBEDDING_DIMENSION = int(os.environ.get('EMBEDDING_DIMENSION', '384'))
    JINA_API_KEY = os.environ.get('JINA_API_KEY', '').strip()
    JINA_API_URL = os.environ.get('JINA_API_URL', 'https://api.jina.ai/v1/embeddings').strip()
    JINA_EMBEDDING_MODEL = os.environ.get('JINA_EMBEDDING_MODEL', 'jina-embeddings-v3').strip()
    JINA_EMBEDDING_DIMENSIONS = int(os.environ.get('JINA_EMBEDDING_DIMENSIONS', '512'))
    JINA_TIMEOUT_SECONDS = float(os.environ.get('JINA_TIMEOUT_SECONDS', '30'))
    CHROMA_PERSIST_DIR = _resolve_backend_path(
        os.environ.get('CHROMA_PERSIST_DIR'),
        BASE_DIR / 'app' / 'chroma_db',
    )
    CHROMA_COLLECTION_NAME = os.environ.get(
        'CHROMA_COLLECTION_NAME',
        'research_nexus_papers',
    ).strip()
    CHUNK_SIZE = int(os.environ.get('CHUNK_SIZE', '900'))
    CHUNK_OVERLAP = int(os.environ.get('CHUNK_OVERLAP', '150'))
    RAG_TOP_K = int(os.environ.get('RAG_TOP_K', '5'))
    RAG_MIN_SIMILARITY = float(os.environ.get('RAG_MIN_SIMILARITY', '0.25'))


class TestingConfig(Config):
    """Isolated configuration for automated backend test suite."""

    TESTING = True
    EMBEDDING_PROVIDER = 'local'
    EMBEDDING_DIMENSION = 384
    GROQ_API_KEY = 'test-groq-api-key'
    GROQ_MODEL = 'llama-3.3-70b-versatile'
    GROQ_ALLOWED_MODELS = [
        'llama-3.3-70b-versatile',
        'openai/gpt-oss-120b',
        'openai/gpt-oss-20b',
        'qwen/qwen3.8-27b',
    ]


def config_to_dict(config_class=Config) -> dict:
    """Convert an uppercase Config class into a mutable runtime settings dictionary."""
    data = {}
    for key in dir(config_class):
        if key.isupper():
            val = getattr(config_class, key)
            if isinstance(val, list):
                val = list(val)
            elif isinstance(val, set):
                val = set(val)
            data[key] = val
    return data


@dataclass
class RequestContext:
    """Mutable per-request state shared safely across FastAPI async middleware and sync worker threads."""

    config: dict
    db: Any = None
    user: dict | None = None


_ACTIVE_CTX: ContextVar[RequestContext | None] = ContextVar('research_nexus_ctx', default=None)
_FALLBACK_CONFIG: dict = config_to_dict(Config)


def set_fallback_config(cfg: dict) -> None:
    """Store default config dictionary for operations outside an explicit request context."""
    global _FALLBACK_CONFIG
    _FALLBACK_CONFIG = cfg


def bind_request_context(cfg: dict) -> tuple[Token, RequestContext]:
    """Bind a mutable RequestContext for the current HTTP request."""
    ctx = RequestContext(config=cfg)
    return _ACTIVE_CTX.set(ctx), ctx


def reset_request_context(token: Token) -> None:
    """Restore previous request context."""
    _ACTIVE_CTX.reset(token)


def get_request_context() -> RequestContext | None:
    """Return active mutable RequestContext if inside a request."""
    return _ACTIVE_CTX.get()


def get_config() -> dict:
    """Return the active runtime configuration dictionary."""
    ctx = _ACTIVE_CTX.get()
    return ctx.config if ctx is not None else _FALLBACK_CONFIG
