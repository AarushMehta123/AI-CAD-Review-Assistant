"""Sign up, sign in, sign out, and who is signed in."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel

from app.api.deps import get_auth_service, get_current_user, session_token
from app.core.config import Settings, get_settings
from app.models.domain import User
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


class SignUpRequest(BaseModel):
    name: str
    email: str
    password: str


class SignInRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: str
    name: str
    email: str


def _user(user: User) -> UserResponse:
    return UserResponse(id=user.id, name=user.name, email=user.email)


def _set_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_days * 86400,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )


@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def sign_up(
    payload: SignUpRequest,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    """Create an account and sign it in."""
    user = auth.sign_up(payload.name, payload.email, payload.password)
    _set_cookie(response, auth.start_session(user), settings)
    return _user(user)


@router.post("/login", response_model=UserResponse)
def sign_in(
    payload: SignInRequest,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> UserResponse:
    user = auth.authenticate(payload.email, payload.password)
    _set_cookie(response, auth.start_session(user), settings)
    return _user(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def sign_out(
    request: Request,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> None:
    auth.end_session(session_token(request, settings))
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
    )


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> UserResponse:
    """The signed-in account; 401 when nobody is signed in."""
    return _user(user)
