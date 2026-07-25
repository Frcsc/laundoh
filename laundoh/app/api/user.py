from pwdlib import PasswordHash
from app.schemas.user import UserSchema
from fastapi import APIRouter, Body, status
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends
from laundoh.app.core.config import get_db as get_async_db

router = APIRouter()

@router.post("/register", status_code=status.HTTP_200_OK, tags=["user"])
async def register_user(
    db: Annotated[AsyncSession, Depends(get_async_db)],
    user: Annotated[UserSchema, Body(..., embedded=True)]
):
    pass