from sqlalchemy import (
    Index, 
    String,
    ForeignKey,
)
from sqlalchemy.orm import mapped_column, relationship, Mapped
from app.models.base_models import BaseModel


class User(BaseModel):
    __tablename__ = 'user'

    name: Mapped[str] = mapped_column(String, nullable=True)
    email: Mapped[str] = mapped_column(String, unique=True)
    profile: Mapped["UserProfile"] = relationship(back_populates="user")

    __table_args__ = (
        Index(
            "idx_user_email_phone", "email", "phone_number"
        ),
    )

class UserProfile(BaseModel):
    __tablename__ = 'user_profile'
    
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    user: Mapped["User"] = relationship(back_populates="profile")
    address: Mapped[str] = mapped_column(String, nullable=True)
    date_of_birth: Mapped[str] = mapped_column(String, nullable=True)
    profile_picture_url: Mapped[str] = mapped_column(String, nullable=True)

    __table_args__ = (
        Index(
            "idx_user_profile_user_id", "user_id"
        ), 
    )