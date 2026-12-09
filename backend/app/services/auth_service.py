"""
User Authentication, Password Hashing, and Session Token Service.

Uses PBKDF2-HMAC-SHA256 with random 16-byte per-user salts and SHA-256 hashed
opaque session tokens persisted in SQLite3. Never logs or returns password hashes
or token hashes.
"""

import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_request_context
from app.database.db import get_db
from app.logging_config import get_logger

_logger = get_logger('research_nexus.auth')

_PBKDF2_ITERATIONS = 260_000
_SESSION_TTL_HOURS = 24 * 7
_EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')

bearer_scheme = HTTPBearer(auto_error=False)


class AuthError(Exception):
    """Raised when registration, login, or session validation fails."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, _PBKDF2_ITERATIONS)
    return f'pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}'


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        scheme, iter_str, salt_hex, digest_hex = (encoded_hash or '').split('$', 3)
        if scheme != 'pbkdf2_sha256':
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False

    candidate = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def _serialize_user(row) -> dict[str, Any]:
    return {
        'id': row['id'],
        'full_name': row['full_name'],
        'email': row['email'],
        'institution': row['institution'] or '',
        'created_at': row['created_at'],
    }


def _issue_session_for_user(user_id: int) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    expires_at = (
        datetime.now(timezone.utc) + timedelta(hours=_SESSION_TTL_HOURS)
    ).strftime('%Y-%m-%dT%H:%M:%SZ')

    db = get_db()
    db.execute(
        """
        INSERT INTO user_sessions (user_id, token_hash, expires_at, revoked)
        VALUES (?, ?, ?, 0)
        """,
        (user_id, token_hash, expires_at),
    )
    db.commit()
    return raw_token, expires_at


def register_user(
    full_name: str,
    email: str,
    password: str,
    institution: str = '',
) -> dict[str, Any]:
    """Validate registration input, hash password, create user, and issue session token."""
    clean_name = (full_name or '').strip()
    clean_email = (email or '').strip().lower()
    clean_institution = (institution or '').strip()

    if len(clean_name) < 2:
        raise AuthError('Full name must be at least 2 characters.', status_code=400)
    if not _EMAIL_RE.match(clean_email):
        raise AuthError('Please enter a valid email address.', status_code=400)
    if not isinstance(password, str) or len(password) < 8:
        raise AuthError('Password must be at least 8 characters long.', status_code=400)

    db = get_db()
    existing = db.execute('SELECT id FROM users WHERE email = ?', (clean_email,)).fetchone()
    if existing is not None:
        raise AuthError('An account with this email address already exists.', status_code=400)

    pw_hash = hash_password(password)
    cursor = db.execute(
        """
        INSERT INTO users (full_name, email, institution, password_hash)
        VALUES (?, ?, ?, ?)
        """,
        (clean_name, clean_email, clean_institution, pw_hash),
    )
    user_id = cursor.lastrowid

    # Safely attach pre-auth legacy records (user_id IS NULL) to the very first account only
    total_users = db.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if total_users == 1:
        for table in (
            'papers',
            'citations',
            'research_history',
            'activities',
            'evaluations',
            'comparisons',
        ):
            db.execute(
                f'UPDATE {table} SET user_id = ? WHERE user_id IS NULL',
                (user_id,),
            )

    db.commit()
    _logger.info('Registered researcher account user_id=%s', user_id)

    user_row = db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    raw_token, expires_at = _issue_session_for_user(user_id)
    return {
        'access_token': raw_token,
        'token_type': 'bearer',
        'expires_at': expires_at,
        'user': _serialize_user(user_row),
    }


def login_user(email: str, password: str) -> dict[str, Any]:
    """Authenticate user credentials and issue a fresh session token."""
    clean_email = (email or '').strip().lower()
    if not clean_email or not password:
        raise AuthError('Email and password are required.', status_code=400)

    db = get_db()
    user_row = db.execute('SELECT * FROM users WHERE email = ?', (clean_email,)).fetchone()
    if user_row is None or not verify_password(password, user_row['password_hash']):
        _logger.warning('Failed login attempt for email=%s', clean_email)
        raise AuthError('Invalid email or password.', status_code=401)

    raw_token, expires_at = _issue_session_for_user(user_row['id'])
    _logger.info('Authenticated researcher session user_id=%s', user_row['id'])
    return {
        'access_token': raw_token,
        'token_type': 'bearer',
        'expires_at': expires_at,
        'user': _serialize_user(user_row),
    }


def revoke_session_token(raw_token: str) -> None:
    """Revoke the provided active bearer token in SQLite3."""
    if not raw_token:
        return
    token_hash = _hash_token(raw_token)
    db = get_db()
    db.execute('UPDATE user_sessions SET revoked = 1 WHERE token_hash = ?', (token_hash,))
    db.commit()


def authenticate_bearer_token(raw_token: str) -> dict[str, Any] | None:
    """Validate an opaque bearer token against SQLite3 user_sessions and return user dict."""
    if not raw_token:
        return None
    token_hash = _hash_token(raw_token)
    db = get_db()
    row = db.execute(
        """
        SELECT u.*, s.expires_at, s.revoked
        FROM user_sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.token_hash = ?
        """,
        (token_hash,),
    ).fetchone()
    if row is None or int(row['revoked']) == 1:
        return None

    try:
        exp_dt = datetime.strptime(row['expires_at'], '%Y-%m-%dT%H:%M:%SZ').replace(
            tzinfo=timezone.utc
        )
    except ValueError:
        return None
    if exp_dt <= datetime.now(timezone.utc):
        return None

    return _serialize_user(row)


def set_current_user(user: dict[str, Any] | None) -> None:
    ctx = get_request_context()
    if ctx is not None:
        ctx.user = user


def clear_current_user() -> None:
    ctx = get_request_context()
    if ctx is not None:
        ctx.user = None


def get_current_user_id() -> int | None:
    ctx = get_request_context()
    user = ctx.user if ctx is not None else None
    return int(user['id']) if user and user.get('id') is not None else None


def require_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    """FastAPI dependency enforcing Bearer token authentication on protected routes."""
    if credentials is None or credentials.scheme.lower() != 'bearer':
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Authentication required. Please sign in to access your research workspace.',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    user = authenticate_bearer_token(credentials.credentials)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid or expired session token. Please sign in again.',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    set_current_user(user)
    return user
