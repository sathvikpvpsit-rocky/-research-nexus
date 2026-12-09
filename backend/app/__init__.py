import sqlite3
import time
from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import (
    BASE_DIR,
    Config,
    bind_request_context,
    config_to_dict,
    reset_request_context,
    set_fallback_config,
)
from app.database.db import close_db, get_db, init_db
from app.logging_config import configure_logging
from app.routes.ai import router as ai_router
from app.routes.auth import router as auth_router
from app.routes.citations import router as citations_router
from app.routes.dashboard import router as dashboard_router
from app.routes.discover import router as discover_router
from app.routes.evaluation import router as evaluation_router
from app.routes.export import router as export_router
from app.routes.history import router as history_router
from app.routes.notes import router as notes_router
from app.routes.papers import router as papers_router
from app.routes.workspace import router as workspace_router
from app.schemas import HealthResponse
from app.services.auth_service import clear_current_user
from app.services.embedding_service import (
    get_embedding_model_name,
    get_embedding_provider,
    get_expected_embedding_dimension,
)
from app.services.groq_service import is_groq_configured, list_live_chat_models
from app.services.vector_service import get_vector_store_stats


def _format_validation_error(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return 'Invalid request payload.'
    first = errors[0]
    err_type = first.get('type', '')
    if err_type == 'json_invalid':
        return 'Request body must be valid JSON.'
    loc = [str(part) for part in first.get('loc', ()) if part not in ('body', 'query')]
    field_name = '.'.join(loc)
    msg = str(first.get('msg') or 'Invalid input.')
    if msg.startswith('Value error, '):
        msg = msg[len('Value error, '):]
    return f'{field_name}: {msg}' if field_name else msg


def create_app(config_class=Config) -> FastAPI:
    """Application factory for the Research Nexus FastAPI backend."""
    settings = config_to_dict(config_class)
    set_fallback_config(settings)

    raw_log_dir = (settings.get('LOG_DIR') or '').strip()
    if settings.get('TESTING') or raw_log_dir.lower() in {'none', 'stdout', 'off'}:
        log_dir = None
    else:
        log_dir = raw_log_dir or (BASE_DIR / 'logs')
    logger = configure_logging(log_dir=log_dir)

    Path(settings['UPLOAD_FOLDER']).mkdir(parents=True, exist_ok=True)
    Path(settings['DATABASE_PATH']).parent.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title='Research Nexus API',
        description=(
            'Backend REST API for Research Nexus – Explore and Research Assistant. '
            'Provides academic PDF ingestion, SQLite3 metadata & citation management, '
            'Sentence-Transformer embeddings, persistent ChromaDB semantic retrieval, '
            'and Groq Cloud source-grounded RAG endpoints.'
        ),
        version='2.0.0',
        docs_url='/docs',
        redoc_url='/redoc',
        openapi_url='/openapi.json',
    )
    app.state.config = settings

    regex_parts = []
    if settings.get('ALLOW_VITE_DEV_ORIGINS', True):
        regex_parts.append(r'^https?://(localhost|127\.0\.0\.1):(517\d|417\d)$')
    custom_regex = (settings.get('CORS_ORIGIN_REGEX') or '').strip()
    if custom_regex:
        regex_parts.append(custom_regex)
    allow_origin_regex = '|'.join(f'(?:{part})' for part in regex_parts) if regex_parts else None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.get('CORS_ORIGINS', [])),
        allow_origin_regex=allow_origin_regex,
        allow_credentials=False,
        allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
        allow_headers=['Content-Type', 'Authorization'],
    )

    init_db(settings)

    @app.middleware('http')
    async def request_context_middleware(request: Request, call_next):
        cfg = getattr(request.app.state, 'config', settings)
        max_bytes = cfg.get('MAX_CONTENT_LENGTH')
        content_length = request.headers.get('content-length')
        if max_bytes is not None and content_length:
            try:
                if int(content_length) > int(max_bytes):
                    max_mb = cfg.get('MAX_UPLOAD_MB', 16)
                    return JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content={'error': f'Uploaded file exceeds the {max_mb} MB limit.'},
                    )
            except ValueError:
                pass

        token, _ctx = bind_request_context(cfg)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 1)
            if response.status_code >= 500:
                logger.error(
                    '%s %s -> %s (%sms)',
                    request.method,
                    request.url.path,
                    response.status_code,
                    elapsed_ms,
                )
            else:
                logger.info(
                    '%s %s -> %s (%sms)',
                    request.method,
                    request.url.path,
                    response.status_code,
                    elapsed_ms,
                )
            return response
        finally:
            clear_current_user()
            close_db()
            reset_request_context(token)

    @app.exception_handler(sqlite3.Error)
    async def sqlite_exception_handler(request: Request, exc: sqlite3.Error):
        logger.exception('SQLite3 failure on %s %s: %s', request.method, request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={'error': 'Database operation could not be completed. Please try again.'},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        msg = _format_validation_error(exc)
        logger.warning('Validation failed on %s %s: %s', request.method, request.url.path, msg)
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                'error': msg,
                'detail': exc.errors(),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        if exc.status_code == status.HTTP_404_NOT_FOUND and exc.detail == 'Not Found':
            msg = 'Resource not found.'
        elif exc.status_code == status.HTTP_405_METHOD_NOT_ALLOWED:
            msg = 'HTTP method not allowed on this endpoint.'
        else:
            msg = str(exc.detail or 'Request failed.')
        if exc.status_code >= 500:
            logger.error('HTTP %s on %s %s: %s', exc.status_code, request.method, request.url.path, msg)
        return JSONResponse(status_code=exc.status_code, content={'error': msg})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception('Unhandled server exception on %s %s: %s', request.method, request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={'error': 'Internal server error.'},
        )

    app.include_router(auth_router)
    app.include_router(papers_router)
    app.include_router(citations_router)
    app.include_router(dashboard_router)
    app.include_router(history_router)
    app.include_router(ai_router)
    app.include_router(discover_router)
    app.include_router(evaluation_router)
    app.include_router(workspace_router)
    app.include_router(notes_router)
    app.include_router(export_router)

    @app.get('/api/health', response_model=HealthResponse, tags=['Health'], summary='Backend health check')
    def health_check():
        db = get_db()
        db.execute('SELECT 1').fetchone()
        cfg = app.state.config
        return {
            'status': 'ok',
            'database': 'connected',
            'service': 'research-nexus-backend',
            'ai': {
                'provider': 'groq',
                'configured': is_groq_configured(),
                'default_model': cfg.get('GROQ_MODEL'),
                'allowed_models': list_live_chat_models(),
            },
            'rag': {
                'embedding_provider': get_embedding_provider(),
                'embedding_model': get_embedding_model_name(),
                'embedding_dimension': get_expected_embedding_dimension(),
                **get_vector_store_stats(),
            },
        }

    return app
