import uuid
from datetime import date

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_models import BaseModel


class Tenant(BaseModel):
    __tablename__ = "tenant"

    name: Mapped[str] = mapped_column(String, unique=True)
    slug: Mapped[str] = mapped_column(String, unique=True)
    type: Mapped[str] = mapped_column(String, server_default="standard")
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("user.id", use_alter=True)
    )
    created_by: Mapped["User"] = relationship(foreign_keys=[created_by_id])
    users: Mapped[list["User"]] = relationship(
        back_populates="tenant", foreign_keys="User.tenant_id"
    )

    __table_args__ = (
        CheckConstraint("type IN ('default', 'standard')", name="type"),
        CheckConstraint("name = lower(name)", name="name_lowercase"),
        Index(
            "uq_tenant_single_default",
            "type",
            unique=True,
            postgresql_where="type = 'default'",
        ),
    )


class User(BaseModel):
    __tablename__ = "user"

    name: Mapped[str | None] = mapped_column(String)
    email: Mapped[str] = mapped_column(String, unique=True)
    password: Mapped[str] = mapped_column(String, nullable=False)
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    role: Mapped[str] = mapped_column(String, server_default="member")
    is_superadmin: Mapped[bool] = mapped_column(Boolean, server_default=false())
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant.id"), index=True
    )
    tenant: Mapped["Tenant | None"] = relationship(
        back_populates="users", foreign_keys=[tenant_id]
    )
    profile: Mapped["UserProfile"] = relationship(back_populates="user")

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'member')", name="role"),
        CheckConstraint(
            "is_superadmin OR tenant_id IS NOT NULL", name="tenant_required"
        ),
    )


class UserProfile(BaseModel):
    __tablename__ = "user_profile"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id"), unique=True)
    user: Mapped["User"] = relationship(back_populates="profile")
    address: Mapped[str | None] = mapped_column(String)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    profile_picture_url: Mapped[str | None] = mapped_column(String)
