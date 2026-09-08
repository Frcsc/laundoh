import logging

from app.schemas.user import UserSchema
from app.models.user import User, UserProfile
from fastapi import APIRouter, Body, status, HTTPException
from typing import Annotated
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends
from app.core.config import get_db as get_async_db
from app.core.security import (
    get_user, 
    get_current_user,
    get_hashed_password, 
    authenticate_user,
    create_access_token,
    revoke_all_tokens
    )

router = APIRouter()

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    tags=["user"],
)
async def register_user(
    db: Annotated[AsyncSession, Depends(get_async_db)],
    payload: Annotated[UserSchema, Body(...)]
):
    existing_user = await get_user(db, payload.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="A user exists with this email"
        )

    password = get_hashed_password(payload.password)

    user = User(email=payload.email, password=password, profile=UserProfile())
    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user exists with this email",
        )

    await db.refresh(user)

    return {
        'email': user.email,
        'id': user.id,
    }


@router.post(
    '/token',
    status_code=status.HTTP_200_OK,
    tags=['user']
)
async def get_access_token(
    db: Annotated[AsyncSession, Depends(get_async_db)],
    payload: Annotated[UserSchema, Body(...)]
):
    _, user = await authenticate_user(db, payload.email, payload.password)

    if not _:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid user or email"
        )

    token = create_access_token(user)

    return token

@router.post(
    '/logout',
    status_code=status.HTTP_200_OK,
    tags=['user']
)
async def logout_user(
    db: Annotated[AsyncSession, Depends(get_async_db)],
    user: Annotated[User, Depends(get_current_user)]
):
    await revoke_all_tokens(db, user)
    return {"message": "User logged out successfully"}

@router.get(
    '/profile',
    status_code=status.HTTP_200_OK,
    tags=['user']
)
async def get_user_profile(
    user: Annotated[User, Depends(get_current_user)]
):
    return {
        "data": {
            "id": user.id,
            "email": user.email,
            "profile": {
                "address": user.profile.address,
                "date_of_birth": user.profile.date_of_birth,
                "profile_picture_url": user.profile.profile_picture_url
            }
        }
    }
