import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_db
from app.core.security import get_current_superadmin
from app.models.user import User
from app.schemas.user import UserOut, UserRoleUpdate

router = APIRouter(tags=["admin"])


@router.patch("/users/{user_id}/role", response_model=UserOut)
async def update_user_role(
    user_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    superadmin: Annotated[User, Depends(get_current_superadmin)],
    payload: Annotated[UserRoleUpdate, Body(...)],
):
    user = await db.scalar(
        select(User).filter_by(id=user_id).options(selectinload(User.profile))
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    if user.is_superadmin:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The super-admin's role can't be changed",
        )

    user.role = payload.role
    await db.commit()
    return user
