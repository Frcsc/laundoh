from datetime import date

from sqlalchemy import Date, ForeignKey, Integer, String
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
    profile: Mapped["UserProfile"] = relationship(back_populates="user")


class UserProfile(BaseModel):
    __tablename__ = "user_profile"

    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), unique=True)
    user: Mapped["User"] = relationship(back_populates="profile")
    address: Mapped[str | None] = mapped_column(String)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    profile_picture_url: Mapped[str | None] = mapped_column(String)
