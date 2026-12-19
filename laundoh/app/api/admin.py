from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_db
from app.core.security import get_current_superadmin
from app.models.user import Tenant, User
from app.schemas.user import TenantCreate, TenantOut

router = APIRouter(tags=["admin"])


@router.post("/tenants", status_code=status.HTTP_201_CREATED, response_model=TenantOut)
async def create_tenant(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_superadmin)],
    payload: Annotated[TenantCreate, Body(...)],
):
    if await db.scalar(select(Tenant.id).filter_by(name=payload.name)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A tenant with this name already exists",
        )
    if await db.scalar(select(Tenant.id).filter_by(slug=payload.slug)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A tenant with this slug already exists",
        )
    if payload.type == "default" and await db.scalar(
        select(Tenant.id).filter_by(type="default")
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A default tenant already exists",
        )

    tenant = Tenant(
        name=payload.name,
        slug=payload.slug,
        type=payload.type,
        created_by_id=admin.id,
    )
    db.add(tenant)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This tenant conflicts with an existing tenant",
        )
    await db.refresh(tenant)
    return tenant


@router.get("/tenants", response_model=list[TenantOut])
async def list_tenants(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_superadmin)],
):
    return (await db.scalars(select(Tenant).order_by(Tenant.created_at))).all()
