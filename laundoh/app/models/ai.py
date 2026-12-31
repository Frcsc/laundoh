import uuid

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base_models import BaseModel


class KnowledgeBase(BaseModel):
    __tablename__ = "knowledge_base"

    created_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id"))
    name: Mapped[str] = mapped_column(String, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true())

    __table_args__ = (CheckConstraint("name = lower(name)", name="name_lowercase"),)


class Conversation(BaseModel):
    __tablename__ = "conversation"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("user.id"), index=True)
    title: Mapped[str | None] = mapped_column(String)


class Message(BaseModel):
    __tablename__ = "message"

    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversation.id"))
    conversation: Mapped["Conversation"] = relationship()
    role: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(Text)
    original_content: Mapped[str | None] = mapped_column(Text)
    moderation_flagged: Mapped[bool | None] = mapped_column(Boolean)
    moderation_categories: Mapped[list[str] | None] = mapped_column(JSON)
    reply_to_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("message.id"), unique=True
    )
    reply_to: Mapped["Message | None"] = relationship(remote_side="Message.id")
    in_history: Mapped[bool] = mapped_column(Boolean, server_default=true())

    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="role"),
        CheckConstraint(
            "(role = 'assistant') = (reply_to_id IS NOT NULL)",
            name="reply_to_matches_role",
        ),
        Index("ix_message_conversation_id_created_at", "conversation_id", "created_at"),
    )
