"""Login, invitations and account management."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.auth import (
    COOKIE,
    admin_user,
    create_invite,
    current_user,
    hash_password,
    hash_token,
    start_session,
    verify_password,
)
from app.core.rag.embeddings import get_redis
from app.models.database import ApiKey, Invite, LoginSession, User, utcnow
from app.models.db import get_db

router = APIRouter(tags=["accounts"])
log = logging.getLogger(__name__)

MAX_ATTEMPTS = 10
ATTEMPT_WINDOW = 15 * 60
# checked when the address is unknown, so both cases take the same time
_DUMMY_HASH = hash_password("no account uses this")


class Login(BaseModel):
    email: str
    password: str = Field(max_length=1024)


class AcceptInvite(BaseModel):
    email: str = Field(max_length=320)
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=10, max_length=1024)


class PasswordChange(BaseModel):
    current: str = Field(max_length=1024)
    new: str = Field(min_length=10, max_length=1024)


class InviteCreate(BaseModel):
    email: str = Field(max_length=320, pattern=r"^\s*[^@\s]+@[^@\s]+\s*$")
    is_admin: bool = False


class UserUpdate(BaseModel):
    is_admin: bool | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    is_admin: bool
    is_active: bool


def _out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        is_admin=user.is_admin,
        is_active=user.is_active,
    )


def _normalize(email: str) -> str:
    return email.strip().lower()


def _counter(email: str) -> str:
    return f"login:{hash_token(email)}"


async def _limit_attempts(email: str) -> None:
    redis = await get_redis()
    if not redis:
        log.warning("Redis unavailable, login attempts are not limited")
        return
    counter = _counter(email)
    attempts = await redis.incr(counter)
    if attempts == 1:
        await redis.expire(counter, ATTEMPT_WINDOW)
    if attempts > MAX_ATTEMPTS:
        raise HTTPException(429, "Too many attempts. Wait 15 minutes and try again.")


@router.post("/auth/login", response_model=UserOut)
async def login(data: Login, response: Response, db: AsyncSession = Depends(get_db)) -> UserOut:
    email = _normalize(data.email)
    await _limit_attempts(email)
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    stored = user.password_hash if user else _DUMMY_HASH
    valid = await asyncio.to_thread(verify_password, data.password, stored)
    if not user or not valid or not user.is_active:
        raise HTTPException(401, "The email or password is not correct")
    await db.execute(delete(LoginSession).where(LoginSession.expires_at < utcnow()))
    await start_session(db, user, response)
    if redis := await get_redis():
        await redis.delete(_counter(email))
    return _out(user)


@router.post("/auth/logout", status_code=204)
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)) -> None:
    if token := request.cookies.get(COOKIE):
        await db.execute(delete(LoginSession).where(LoginSession.token_hash == hash_token(token)))
        await db.commit()
    response.delete_cookie(COOKIE)


@router.get("/auth/me", response_model=UserOut)
async def me(user: User = Depends(current_user)) -> UserOut:
    return _out(user)


@router.post("/auth/password", status_code=204)
async def change_password(
    data: PasswordChange,
    response: Response,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    if not await asyncio.to_thread(verify_password, data.current, user.password_hash):
        raise HTTPException(400, "The current password is not correct")
    user.password_hash = await asyncio.to_thread(hash_password, data.new)
    await db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    await start_session(db, user, response)


async def _open_invite(db: AsyncSession, token: str) -> Invite:
    query = select(Invite).where(
        Invite.token_hash == hash_token(token), Invite.expires_at > utcnow()
    )
    invite = (await db.execute(query)).scalar_one_or_none()
    if not invite:
        raise HTTPException(404, "This invitation was already used or has expired")
    return invite


@router.get("/auth/invites/{token}")
async def read_invite(token: str, db: AsyncSession = Depends(get_db)) -> dict:
    email = (await _open_invite(db, token)).email
    name = await db.scalar(select(User.name).where(User.email == email))
    return {"email": email, "name": name or ""}


@router.post("/auth/invites/{token}", response_model=UserOut)
async def accept_invite(
    token: str, data: AcceptInvite, response: Response, db: AsyncSession = Depends(get_db)
) -> UserOut:
    invite = await _open_invite(db, token)
    email = invite.email or _normalize(data.email)
    if "@" not in email:
        raise HTTPException(400, "Enter a valid email address")
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user and not invite.email:
        raise HTTPException(409, "This email already has an account. Log in instead.")
    password_hash = await asyncio.to_thread(hash_password, data.password)
    # the delete decides who wins when the same link is used twice at once
    used = await db.execute(delete(Invite).where(Invite.id == invite.id))
    if not used.rowcount:
        raise HTTPException(404, "This invitation was already used or has expired")
    if not invite.email:
        await db.execute(delete(Invite).where(Invite.email == ""))  # older first-admin links
    if user:  # a reset link: only an admin can create one for an existing account
        user.password_hash = password_hash
        await db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    else:
        user = User(
            email=email,
            name=data.name.strip(),
            password_hash=password_hash,
            is_admin=invite.is_admin,
        )
        db.add(user)
        await db.flush()
    await start_session(db, user, response)
    return _out(user)


@router.get("/users", response_model=list[UserOut])
async def list_users(
    _: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> list[UserOut]:
    users = (await db.execute(select(User).order_by(User.name))).scalars()
    return [_out(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str,
    data: UserUpdate,
    _: User = Depends(admin_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(user, field, value)
    await db.flush()
    admins = select(func.count(User.id)).where(User.is_admin, User.is_active)
    if not (await db.execute(admins)).scalar():
        raise HTTPException(400, "At least one active admin must remain")
    if not user.is_active:
        await db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
        await db.execute(delete(ApiKey).where(ApiKey.user_id == user.id))
    await db.commit()
    return _out(user)


@router.post("/users/{user_id}/reset-link")
async def create_reset_link(
    user_id: str, _: User = Depends(admin_user), db: AsyncSession = Depends(get_db)
) -> dict:
    """For someone who forgot their password. Works like an invitation."""
    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(404, "User not found")
    await db.execute(delete(Invite).where(Invite.email == user.email))
    _, link = await create_invite(db, user.email)
    return {"link": link, "days": settings.invite_days}


@router.get("/invites")
async def list_invites(
    _: User = Depends(admin_user), db: AsyncSession = Depends(get_db)
) -> list[dict]:
    query = select(Invite).where(Invite.expires_at > utcnow(), Invite.email != "")
    return [
        {"id": i.id, "email": i.email, "is_admin": i.is_admin}
        for i in (await db.execute(query)).scalars()
    ]


@router.post("/invites")
async def invite_user(
    data: InviteCreate, _: User = Depends(admin_user), db: AsyncSession = Depends(get_db)
) -> dict:
    email = _normalize(data.email)
    if (await db.execute(select(User.id).where(User.email == email))).first():
        raise HTTPException(409, "This email already has an account")
    await db.execute(delete(Invite).where(Invite.email == email))
    invite, link = await create_invite(db, email, data.is_admin)
    # the link is only readable now, the database keeps a hash
    return {"id": invite.id, "email": email, "link": link, "days": settings.invite_days}


@router.delete("/invites/{invite_id}", status_code=204)
async def delete_invite(
    invite_id: str, _: User = Depends(admin_user), db: AsyncSession = Depends(get_db)
) -> None:
    await db.execute(delete(Invite).where(Invite.id == invite_id))
    await db.commit()
