"""Shared FastAPI dependencies: settings, DB session, current user, roles."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import decode_access_token
from app.models import User
from app.models.enums import UserRole


def get_app_settings(request: Request) -> Settings:
    """Settings the running app was created with (lets tests inject their own)."""
    return request.app.state.settings


SettingsDep = Annotated[Settings, Depends(get_app_settings)]


def get_db(request: Request) -> Iterator[Session]:
    """One session per request; commits on success, rolls back on error."""
    session: Session = request.app.state.session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


DbDep = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)
BearerDep = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


def _unauthorized(message: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=message,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_optional_user(settings: SettingsDep, db: DbDep, credentials: BearerDep) -> User | None:
    if credentials is None:
        return None
    try:
        payload = decode_access_token(settings, credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Access token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise _unauthorized("Invalid access token") from exc
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active or user.deleted_at is not None:
        raise _unauthorized("Account not found or inactive")
    return user


OptionalUserDep = Annotated[User | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUserDep) -> User:
    if user is None:
        raise _unauthorized()
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def require_farmer(user: CurrentUserDep) -> User:
    if user.role != UserRole.FARMER:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Farmer account required")
    return user


def require_admin(user: CurrentUserDep) -> User:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Administrator access required")
    return user


FarmerDep = Annotated[User, Depends(require_farmer)]
AdminDep = Annotated[User, Depends(require_admin)]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
