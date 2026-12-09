from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.schemas import (
    AuthLoginRequest,
    AuthMeResponse,
    AuthRegisterRequest,
    AuthTokenResponse,
    MessageOnlyResponse,
)
from app.services.auth_service import (
    AuthError,
    bearer_scheme,
    login_user,
    register_user,
    require_current_user,
    revoke_session_token,
)

router = APIRouter(prefix='/api/auth', tags=['Authentication'])


@router.post(
    '/register',
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary='Register a new researcher account',
)
def handle_register(payload: AuthRegisterRequest):
    try:
        return register_user(
            full_name=payload.full_name,
            email=payload.email,
            password=payload.password,
            institution=payload.institution,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    '/login',
    response_model=AuthTokenResponse,
    summary='Authenticate with email and password to obtain a session token',
)
def handle_login(payload: AuthLoginRequest):
    try:
        return login_user(email=payload.email, password=payload.password)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post(
    '/logout',
    response_model=MessageOnlyResponse,
    summary='Revoke current researcher session token',
)
def handle_logout(
    current_user: dict = Depends(require_current_user),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    _ = current_user
    if credentials is not None:
        revoke_session_token(credentials.credentials)
    return {'message': 'Logged out successfully.'}


@router.get(
    '/me',
    response_model=AuthMeResponse,
    summary='Retrieve currently authenticated user profile',
)
def handle_me(current_user: dict = Depends(require_current_user)):
    return {'user': current_user}
