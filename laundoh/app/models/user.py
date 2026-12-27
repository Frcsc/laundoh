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
    profile: Mapped["UserProfile"] = relationship(back_populates="user")

    __table_args__ = (
        CheckConstraint("role IN ('admin', 'member')", name="role"),
        Index(
            "uq_user_single_superadmin",
            "is_superadmin",
            unique=True,
            postgresql_where="is_superadmin",
        ),
    )


class UserProfile(BaseModel):
    __tablename__ = "user_profile"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id"), unique=True)
    user: Mapped["User"] = relationship(back_populates="profile")
    address: Mapped[str | None] = mapped_column(String)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    profile_picture_url: Mapped[str | None] = mapped_column(String)
