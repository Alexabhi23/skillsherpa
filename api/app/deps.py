"""FastAPI dependencies: auth, DB session, rate limiting."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated
from urllib.error import URLError

import httpx
import jwt
from fastapi import Cookie, Depends, Header, HTTPException, status
from jwt import PyJWKClient
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.config import get_settings
from app.db import get_session
from app.models import Event, Profile, User


@lru_cache(maxsize=4)
def _jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url)


def _verify_neon_bearer(token: str, session: Session) -> User:
    settings = get_settings()
    if not settings.NEON_AUTH_JWKS_URL:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Neon Auth JWKS not configured"
        )
    try:
        signing_key = _jwks_client(
            settings.NEON_AUTH_JWKS_URL
        ).get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["EdDSA", "RS256", "ES256"],
            options={"verify_aud": False},
        )
        email = (
            str(payload.get("email") or f"{payload['sub']}@neon-auth.local")
            .strip()
            .lower()
        )
    except (
        jwt.PyJWKClientConnectionError,
        httpx.HTTPError,
        URLError,
        TimeoutError,
    ) as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Neon Auth JWKS unavailable",
        ) from exc
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid Neon Auth token"
        ) from exc

    user = session.exec(select(User).where(User.email == email)).first()
    if user is None:
        try:
            user = User(email=email, password_hash="neon-managed-auth")
            session.add(user)
            session.flush()
            session.add(Profile(user_id=user.id))
            session.add(
                Event(
                    user_id=user.id,
                    name="signup",
                    props=json.dumps({"provider": "neon_auth"}),
                )
            )
            session.commit()
            session.refresh(user)
        except IntegrityError:
            session.rollback()
            user = session.exec(select(User).where(User.email == email)).first()
            if user is None:
                raise
    return user


def get_current_user(
    session: Annotated[Session, Depends(get_session)],
    session_token: Annotated[str | None, Cookie()] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    """Authenticate via Neon Auth Bearer JWT (JWKS) or local httpOnly session cookie."""
    if authorization and authorization.lower().startswith("bearer "):
        bearer = authorization.split(" ", 1)[1].strip()
        if bearer:
            return _verify_neon_bearer(bearer, session)

    if not session_token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    settings = get_settings()
    try:
        payload = jwt.decode(
            session_token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id: str = payload["sub"]
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError, KeyError) as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token") from exc

    user = session.exec(select(User).where(User.id == user_id)).first()
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


# Convenience type aliases
CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_session)]
