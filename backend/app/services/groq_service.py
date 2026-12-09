import json
import re
import time

from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    Groq,
    NotFoundError,
    RateLimitError,
)

from app.config import get_config
from app.logging_config import get_logger

_logger = get_logger('research_nexus.ai')

_MODEL_CACHE: dict = {'models': None, 'expires_at': 0.0}
_NON_CHAT_PREFIXES = ('whisper-', 'canopylabs/', 'meta-llama/llama-prompt-guard')


class GroqServiceError(Exception):
    """Base exception for Groq Cloud AI service errors with safe client messages."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GroqConfigurationError(GroqServiceError):
    """Raised when Groq credentials or configuration are missing or invalid."""

    def __init__(self, message: str):
        super().__init__(message, status_code=503)


class GroqValidationError(GroqServiceError):
    """Raised when incoming AI request parameters or model selection are invalid."""

    def __init__(self, message: str):
        super().__init__(message, status_code=400)


class GroqRateLimitError(GroqServiceError):
    """Raised when Groq Cloud API rate limits are exceeded."""

    def __init__(self, message: str = 'Groq API rate limit reached. Please wait and retry.'):
        super().__init__(message, status_code=429)


class GroqTimeoutError(GroqServiceError):
    """Raised when Groq Cloud API does not respond before the configured timeout."""

    def __init__(self, message: str = 'Groq API request timed out. Please try again.'):
        super().__init__(message, status_code=504)


def get_allowed_models() -> list[str]:
    """Return configured list of permitted Groq model identifiers."""
    cfg = get_config()
    configured = cfg.get('GROQ_ALLOWED_MODELS') or []
    default_model = (cfg.get('GROQ_MODEL') or '').strip()
    models = list(dict.fromkeys([m for m in configured if m] + ([default_model] if default_model else [])))
    return models


def is_groq_configured() -> bool:
    """Check if a non-placeholder GROQ_API_KEY is present in backend config."""
    key = (get_config().get('GROQ_API_KEY') or '').strip()
    return bool(key and key != 'your_groq_api_key_here')


def list_live_chat_models() -> list[str]:
    """Query available chat models from Groq Cloud (cached briefly) with config fallback."""
    now = time.time()
    if _MODEL_CACHE['models'] is not None and now < _MODEL_CACHE['expires_at']:
        return _MODEL_CACHE['models']

    if not is_groq_configured() or get_config().get('TESTING'):
        return get_allowed_models()

    try:
        client = get_groq_client()
        response = client.models.list()
        live = [
            m.id
            for m in (getattr(response, 'data', None) or [])
            if getattr(m, 'id', None)
            and not any(m.id.startswith(prefix) for prefix in _NON_CHAT_PREFIXES)
        ]
        if live:
            _MODEL_CACHE['models'] = live
            _MODEL_CACHE['expires_at'] = now + 60.0
            return live
    except Exception:
        pass

    return get_allowed_models()


def resolve_model(requested_model: str | None = None) -> str:
    """Validate and resolve the target Groq model from request or backend default."""
    default_model = (get_config().get('GROQ_MODEL') or 'llama-3.3-70b-versatile').strip()
    chosen = (requested_model or default_model).strip()
    if not chosen:
        raise GroqValidationError('Model identifier cannot be empty.')

    allowed = list(dict.fromkeys(get_allowed_models() + list_live_chat_models()))
    if allowed and chosen not in allowed:
        raise GroqValidationError(
            f"Unsupported model '{chosen}'. Allowed models: {', '.join(allowed)}."
        )
    return chosen


def get_groq_client() -> Groq:
    """Initialize and return a configured official Groq SDK client."""
    cfg = get_config()
    api_key = (cfg.get('GROQ_API_KEY') or '').strip()
    if not api_key or api_key == 'your_groq_api_key_here':
        raise GroqConfigurationError(
            'Groq API key is not configured on the backend server.'
        )
    timeout = float(cfg.get('GROQ_TIMEOUT_SECONDS', 30.0))
    return Groq(api_key=api_key, timeout=timeout, max_retries=1)


def check_model_availability(model_name: str | None = None) -> dict:
    """Verify configured model validity and query Groq model metadata if configured."""
    resolved = resolve_model(model_name)
    if not is_groq_configured():
        return {'model': resolved, 'configured': False, 'available': False}

    client = get_groq_client()
    try:
        info = client.models.retrieve(resolved)
        return {
            'model': getattr(info, 'id', resolved),
            'configured': True,
            'available': True,
        }
    except NotFoundError as exc:
        raise GroqValidationError(f"Groq model '{resolved}' is not available.") from exc
    except AuthenticationError as exc:
        _logger.error('Groq authentication failed for model=%s', resolved)
        raise GroqConfigurationError(
            'Groq API authentication failed. Verify GROQ_API_KEY on the backend.'
        ) from exc
    except RateLimitError as exc:
        _logger.warning('Groq rate limit encountered for model=%s', resolved)
        raise GroqRateLimitError() from exc
    except APITimeoutError as exc:
        _logger.warning('Groq API timeout encountered for model=%s', resolved)
        raise GroqTimeoutError() from exc
    except (APIConnectionError, APIError) as exc:
        raise GroqServiceError('Unable to verify model availability with Groq Cloud.') from exc


def validate_text_input(value, field_name: str, required: bool = True, max_chars: int | None = None) -> str:
    """Validate string prompt fields and enforce maximum character limits."""
    if value is None:
        if required:
            raise GroqValidationError(f'{field_name} is required.')
        return ''

    if not isinstance(value, str):
        raise GroqValidationError(f'{field_name} must be a string.')

    cleaned = value.strip()
    if required and not cleaned:
        raise GroqValidationError(f'{field_name} cannot be empty.')

    limit = max_chars or int(get_config().get('AI_MAX_PROMPT_CHARS', 24000))
    if len(cleaned) > limit:
        raise GroqValidationError(
            f'{field_name} exceeds the maximum allowed length of {limit} characters.'
        )
    return cleaned


def sanitize_history(raw_history) -> list[dict[str, str]]:
    """Validate and bound multi-turn conversation history messages."""
    if raw_history is None:
        return []
    if not isinstance(raw_history, list):
        raise GroqValidationError('history must be a list of message objects.')

    cfg = get_config()
    max_turns = int(cfg.get('AI_MAX_HISTORY_TURNS', 12))
    max_chars = int(cfg.get('AI_MAX_PROMPT_CHARS', 24000))
    sanitized: list[dict[str, str]] = []

    for item in raw_history[-max_turns:]:
        if not isinstance(item, dict):
            raise GroqValidationError('Each history item must be an object with role and content.')
        role = (item.get('role') or '').strip().lower()
        if role not in {'user', 'assistant'}:
            continue
        content = item.get('content')
        if not isinstance(content, str) or not content.strip():
            continue
        sanitized.append({'role': role, 'content': content.strip()[:max_chars]})

    return sanitized


def create_chat_completion(
    messages: list[dict[str, str]],
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 1500,
    response_format: dict | None = None,
) -> dict:
    """Execute a Groq chat completion with timeout, rate-limit, and response validation."""
    resolved_model = resolve_model(model)
    client = get_groq_client()

    kwargs: dict = {
        'model': resolved_model,
        'messages': messages,
        'temperature': temperature,
        'max_tokens': max_tokens,
    }
    if response_format is not None:
        kwargs['response_format'] = response_format

    try:
        completion = client.chat.completions.create(**kwargs)
    except AuthenticationError as exc:
        _logger.error('Groq authentication failed for model=%s', resolved_model)
        raise GroqConfigurationError(
            'Groq API authentication failed. Verify GROQ_API_KEY on the backend.'
        ) from exc
    except RateLimitError as exc:
        _logger.warning('Groq rate limit encountered for model=%s', resolved_model)
        raise GroqRateLimitError() from exc
    except APITimeoutError as exc:
        _logger.warning('Groq API timeout encountered for model=%s', resolved_model)
        raise GroqTimeoutError() from exc
    except (BadRequestError, NotFoundError) as exc:
        body = getattr(exc, 'body', None)
        detail = ''
        if isinstance(body, dict):
            detail = str((body.get('error') or {}).get('message') or '').strip()
        msg = (
            f"Groq rejected the request for model '{resolved_model}': {detail}"
            if detail
            else f"Groq rejected the request for model '{resolved_model}'."
        )
        raise GroqValidationError(msg) from exc
    except APIConnectionError as exc:
        raise GroqServiceError('Could not connect to Groq Cloud API.', status_code=502) from exc
    except APIError as exc:
        raise GroqServiceError('Groq Cloud API returned an upstream error.', status_code=502) from exc

    choices = getattr(completion, 'choices', None) or []
    if not choices:
        raise GroqServiceError('Groq API returned no completion choices.', status_code=502)

    message_obj = getattr(choices[0], 'message', None)
    content = (getattr(message_obj, 'content', None) or '').strip()
    if not content:
        raise GroqServiceError('Groq API returned an empty response.', status_code=502)

    usage_obj = getattr(completion, 'usage', None)
    usage = None
    if usage_obj is not None:
        usage = {
            'prompt_tokens': getattr(usage_obj, 'prompt_tokens', 0),
            'completion_tokens': getattr(usage_obj, 'completion_tokens', 0),
            'total_tokens': getattr(usage_obj, 'total_tokens', 0),
        }

    return {
        'content': content,
        'model': getattr(completion, 'model', resolved_model),
        'usage': usage,
    }


def parse_json_object(raw_text: str) -> dict | None:
    """Parse a JSON object from model output, stripping optional markdown fences."""
    cleaned = (raw_text or '').strip()
    if cleaned.startswith('```'):
        cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned)
        cleaned = re.sub(r'\s*```$', '', cleaned)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
