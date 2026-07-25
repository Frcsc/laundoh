from sqlalchemy import (
    Index,
    Integer,
    String,
    ForeignKey,
)
from sqlalchemy.orm import mapped_column, relationship, Mapped
from app.models.base_models import BaseModel


class User(BaseModel):
    __tablename__ = 'user'

    name: Mapped[str] = mapped_column(String, nullable=True)
    email: Mapped[str] = mapped_column(String, unique=True)
    password: Mapped[str] = mapped_column(String, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    profile: Mapped["UserProfile"] = relationship(back_populates="user")

    __table_args__ = (
        Index(
            "idx_user_email_phone", "email"
        ),
    )

class UserProfile(BaseModel):
    __tablename__ = 'user_profile'
    
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), unique=True)
    user: Mapped["User"] = relationship(back_populates="profile")
    address: Mapped[str] = mapped_column(String, nullable=True)
    date_of_birth: Mapped[str] = mapped_column(String, nullable=True)
    profile_picture_url: Mapped[str] = mapped_column(String, nullable=True)