"""Accounts: passwords, login sessions, API keys, invitations and access rules."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.database import (
    ApiKey,
    Collection,
    CollectionMember,
    Document,
    Invite,
    LoginSession,
    User,
    utcnow,
)
from app.models.db import get_db

log = logging.getLogger(__name__)

COOKIE = "cognira_session"
_SCRYPT = {"n": 2**15, "r": 8, "p": 3, "maxmem": 2**26}


def hash_token(token: str) -> str:
    """For random tokens only. Passwords need hash_password."""
    return hashlib.sha256(token.encode()).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, _, expected = stored.partition("$")
    actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **_SCRYPT).hex()
    return hmac.compare_digest(actual, expected)


async def start_session(db: AsyncSession, user: User, response: Response) -> None:
    token = secrets.token_urlsafe(32)
    lifetime = timedelta(days=settings.session_days)
    db.add(
        LoginSession(token_hash=hash_token(token), user_id=user.id, expires_at=utcnow() + lifetime)
    )
    await db.commit()
    response.set_cookie(
        COOKIE,
        token,
        max_age=int(lifetime.total_seconds()),
        httponly=True,
        samesite="lax",  # also stops other sites from sending requests as the user
        secure=settings.public_url.startswith("https://"),
    )


async def create_invite(
    db: AsyncSession, email: str = "", is_admin: bool = False
) -> tuple[Invite, str]:
    token = secrets.token_urlsafe(32)
    invite = Invite(
        token_hash=hash_token(token),
        email=email,
        is_admin=is_admin,
        expires_at=utcnow() + timedelta(days=settings.invite_days),
    )
    db.add(invite)
    await db.commit()
    return invite, f"{settings.public_url.rstrip('/')}/invite/{token}"


async def current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    scheme, _, bearer = request.headers.get("Authorization", "").partition(" ")
    cookie = request.cookies.get(COOKIE)
    if scheme.lower() == "bearer" and bearer:
        query = (
            select(User)
            .join(ApiKey, ApiKey.user_id == User.id)
            .where(ApiKey.key_hash == hash_token(bearer), ApiKey.is_active)
        )
    elif cookie:
        query = (
            select(User)
            .join(LoginSession, LoginSession.user_id == User.id)
            .where(LoginSession.token_hash == hash_token(cookie), LoginSession.expires_at > utcnow())
        )
    else:
        raise HTTPException(401, "Log in to continue")
    user = (await db.execute(query.where(User.is_active))).scalar_one_or_none()
    if not user:
        raise HTTPException(401, "Log in to continue")
    return user


async def admin_user(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Only an admin can do this")
    return user


def visible_to(user: User) -> ColumnElement[bool]:
    """Collections the user may open. Admins get no extra access to private ones."""
    shared = select(CollectionMember.collection_id).where(CollectionMember.user_id == user.id)
    return or_(Collection.is_team, Collection.owner_id == user.id, Collection.id.in_(shared))


async def open_collection(db: AsyncSession, user: User, collection_id: str) -> Collection:
    query = select(Collection).where(Collection.id == collection_id, visible_to(user))
    collection = (await db.execute(query)).scalar_one_or_none()
    if not collection:
        raise HTTPException(404, "Collection not found")
    return collection


async def open_document(db: AsyncSession, user: User, document_id: str) -> Document:
    query = select(Document).join(Collection).where(Document.id == document_id, visible_to(user))
    document = (await db.execute(query)).scalar_one_or_none()
    if not document:
        raise HTTPException(404, "Document not found")
    return document


def can_manage(user: User, collection: Collection) -> bool:
    return collection.owner_id == user.id or (collection.is_team and user.is_admin)


async def announce_first_admin(db: AsyncSession) -> None:
    """Without any account, print a one-time link that creates the first admin."""
    if (await db.execute(select(func.count(User.id)))).scalar():
        return
    _, link = await create_invite(db, is_admin=True)
    print(f"\n{'=' * 72}\nCreate the first admin account here:\n{link}\n{'=' * 72}\n", flush=True)
