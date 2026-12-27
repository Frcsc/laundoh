from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_db
from app.core.settings import settings
from app.models.user import User

JWT = settings.AUTH_JWT
PASSWORD_HASHER = PasswordHash.recommended()
BEARER_SCHEME = HTTPBearer()


def get_hashed_password(password: str):
    return PASSWORD_HASHER.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return PASSWORD_HASHER.verify(password, hashed_password)


async def get_user(db: AsyncSession, email: str):
    result = await db.execute(
        select(User)
        .filter_by(email=email)
        .options(selectinload(User.profile), selectinload(User.tenant))
    )
    return result.scalars().first()


async def authenticate_user(db: AsyncSession, email: str, password: str):
    user = await get_user(db, email)
    if not user:
        return False, None
    if not verify_password(password, user.password):
        return False, None
    return True, user


def create_access_token(user: User):
    to_encode = {"sub": user.email, "ver": user.token_version}
    expire = datetime.now(timezone.utc) + timedelta(minutes=JWT.TOKEN_EXPIRE_MINS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, JWT.SECRET_KEY.get_secret_value(), algorithm=JWT.ALGORITHM
    )
    return {"token": encoded_jwt, "expiry": expire}


async def get_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(BEARER_SCHEME)],
):
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, JWT.SECRET_KEY.get_secret_value(), algorithms=[JWT.ALGORITHM]
        )
        email = payload.get("sub")
        token_version = payload.get("ver")
        if email is None or token_version is None:
            raise credentials_exception
    except InvalidTokenError:
        raise credentials_exception
    user = await get_user(db, email=email)
    if user is None or user.token_version != token_version:
        raise credentials_exception
    return user


async def get_current_superadmin(
    user: Annotated[User, Depends(get_current_user)],
):
    if not user.is_superadmin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super-admin access required",
        )
    return user


async def get_current_admin(user: Annotated[User, Depends(get_current_user)]):
    if user.role != "admin" and not user.is_superadmin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user


async def revoke_all_tokens(db: Annotated[AsyncSession, Depends(get_db)], user: User):
    """Invalidate every access token previously issued to this user (logout-everywhere / password change)."""
    user.token_version += 1
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
