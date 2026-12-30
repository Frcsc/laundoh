import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


class KnowledgeBaseCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Annotated[str, AfterValidator(str.lower)] = Field(
        ..., min_length=1, max_length=200
    )
    description: str | None = Field(default=None, max_length=1000)


class KnowledgeBaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    created_by_id: uuid.UUID
    created_at: datetime


class KnowledgeBaseUpdate(BaseModel):
    is_active: bool


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str | None
    created_at: datetime
    updated_at: datetime


class MessageCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    content: str = Field(..., min_length=1, max_length=2000)
    conversation_id: uuid.UUID | None = None


class AIAnswer(BaseModel):
    answer: str = Field(description="The reply shown to the user")
    in_scope: bool = Field(
        description="False if the question is outside the topics, otherwise true"
    )


class ModerationResult(BaseModel):
    flagged: bool
    categories: list[str]


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    created_at: datetime


class AnswerOut(MessageOut):
    conversation_id: uuid.UUID
    in_scope: bool


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]
