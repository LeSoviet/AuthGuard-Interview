"""FastAPI dependency wiring: settings, workspace identity and the extractor.

The workspace cookie is the only real logic of phase 0 (PLAN.md): a random token
lives in an httpOnly, SameSite=Lax cookie (Secure in production) and only its
SHA-256 hash is stored, so a database leak cannot mint identities.
"""

from __future__ import annotations

import hashlib
import secrets
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy import select

from app.db.models.workspace import Workspace
from app.db.session import SessionDep
from app.extraction import Extractor, build_extractor
from app.settings import (
    WORKSPACE_COOKIE_MAX_AGE_SECONDS,
    WORKSPACE_COOKIE_NAME,
    Settings,
)


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SettingsDep = Annotated[Settings, Depends(get_settings)]


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def get_workspace(
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
) -> Workspace:
    """Reuse the workspace behind the cookie, or create it on first visit.

    Any unknown token yields a brand new workspace: identity is established once
    and the old cookie is simply replaced.
    """
    token = request.cookies.get(WORKSPACE_COOKIE_NAME)
    if token:
        workspace = await session.scalar(
            select(Workspace).where(Workspace.token_hash == _hash_token(token))
        )
        if workspace is not None:
            return workspace
    token = secrets.token_urlsafe(32)
    workspace = Workspace(token_hash=_hash_token(token))
    session.add(workspace)
    await session.flush()
    response.set_cookie(
        WORKSPACE_COOKIE_NAME,
        token,
        max_age=WORKSPACE_COOKIE_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return workspace


WorkspaceDep = Annotated[Workspace, Depends(get_workspace)]


def get_extractor(settings: SettingsDep) -> Extractor:
    return build_extractor(settings)


ExtractorDep = Annotated[Extractor, Depends(get_extractor)]
