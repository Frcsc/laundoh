from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_db as get_async_db
from app.core.rate_limit import rate_limit
from app.core.security import (
    authenticate_user,
    create_access_token,
    get_current_user,
    get_hashed_password,
    get_user,
    revoke_all_tokens,
)
from app.models.user import Tenant, User, UserProfile
from app.schemas.user import (
    LoginSchema,
    ProfileResponse,
    RegisterResponse,
    TokenResponse,
    UserSchema,
)

router = APIRouter()


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=RegisterResponse,
    tags=["user"],
)
async def register_user(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_async_db)],
    payload: Annotated[UserSchema, Body(...)],
):
    await rate_limit(request, f"register:ip:{request.client.host}", 5, 3600)

    # TODO: Add an email verification flow, then return the same generic response
    # for new and existing emails so registration can't be used to check whether
    # an account exists. See OWASP Authentication Cheat Sheet, "Account creation":
    # https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#account-creation
    existing_user = await get_user(db, payload.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    tenant = await db.scalar(select(Tenant).filter_by(type="default"))
    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Please contact admin",
        )

    password = get_hashed_password(payload.password)

    user = User(
        email=payload.email,
        password=password,
        tenant_id=tenant.id,
        profile=UserProfile(),
    )
    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    await db.refresh(user)

    return {
        "email": user.email,
        "id": user.id,
    }


@router.post(
    "/token",
    status_code=status.HTTP_200_OK,
    response_model=TokenResponse,
    tags=["user"],
)
async def get_access_token(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_async_db)],
    payload: Annotated[LoginSchema, Body(...)],
):
    await rate_limit(request, f"login:ip:{request.client.host}", 20, 60)
    await rate_limit(request, f"login:email:{payload.email.lower()}", 5, 60)

    _, user = await authenticate_user(db, payload.email, payload.password)

    if not _:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user)

    return token


@router.post("/logout", status_code=status.HTTP_200_OK, tags=["user"])
async def logout_user(
    db: Annotated[AsyncSession, Depends(get_async_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    await revoke_all_tokens(db, user)
    return {"message": "User logged out successfully"}


@router.get(
    "/profile",
    status_code=status.HTTP_200_OK,
    response_model=ProfileResponse,
    tags=["user"],
)
async def get_user_profile(user: Annotated[User, Depends(get_current_user)]):
    return {"data": user}
