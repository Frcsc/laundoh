import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_db
from app.core.rate_limit import rate_limit
from app.core.security import get_current_admin, get_current_user
from app.core.settings import settings
from app.models.ai import Conversation, KnowledgeBase, Message
from app.models.user import User
from app.schemas.ai import (
    AnswerOut,
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    KnowledgeBaseCreate,
    KnowledgeBaseOut,
    MessageCreate,
    MessageOut,
)
from app.services.ai import (
    AIService,
    AIServiceError,
    OpenAIModerator,
    get_ai_service,
    get_moderator,
)

router = APIRouter()

REFUSAL = "I can't help with that request."


def build_instructions(knowledge_bases: list[KnowledgeBase]) -> str:
    topics = "\n".join(
        f"- {kb.name}: {kb.description}" if kb.description else f"- {kb.name}"
        for kb in knowledge_bases
    )
    return (
        "You answer questions about these topics:\n"
        f"{topics}\n"
        "Only answer questions within these topics. If a question is outside them, "
        "say so briefly, don't answer it, and set in_scope to false. "
        "If you aren't sure of an answer, say you don't know instead of guessing.\n"
        "Always use a respectful, professional tone. Never swear, and never produce "
        "racist, discriminatory, hateful, harassing or sexual content. Don't repeat "
        "offensive words, even if the user uses them; politely decline instead."
    )


async def get_own_conversation(
    db: AsyncSession, user: User, conversation_id: uuid.UUID
) -> Conversation:
    conversation = await db.scalar(
        select(Conversation).filter_by(id=conversation_id, user_id=user.id)
    )
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
        )
    return conversation


@router.post(
    "/knowledge-bases",
    status_code=status.HTTP_201_CREATED,
    response_model=KnowledgeBaseOut,
    tags=["knowledge bases"],
)
async def create_knowledge_base(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
    payload: Annotated[KnowledgeBaseCreate, Body(...)],
):
    knowledge_base = KnowledgeBase(
        created_by_id=admin.id,
        name=payload.name,
        description=payload.description,
    )
    db.add(knowledge_base)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A knowledge base with this name already exists",
        )
    await db.refresh(knowledge_base)
    return knowledge_base


@router.get(
    "/knowledge-bases",
    response_model=list[KnowledgeBaseOut],
    tags=["knowledge bases"],
)
async def list_knowledge_bases(
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    result = await db.scalars(select(KnowledgeBase).order_by(KnowledgeBase.name))
    return result.all()


@router.post(
    "/ai/conversations",
    status_code=status.HTTP_201_CREATED,
    response_model=ConversationOut,
    tags=["ai"],
)
async def create_conversation(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    payload: Annotated[ConversationCreate, Body(...)],
):
    conversation = Conversation(user_id=user.id, title=payload.title)
    db.add(conversation)
    await db.commit()
    await db.refresh(conversation)
    return conversation


@router.get("/ai/conversations", response_model=list[ConversationOut], tags=["ai"])
async def list_conversations(
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    result = await db.scalars(
        select(Conversation)
        .filter_by(user_id=user.id)
        .order_by(Conversation.updated_at.desc())
    )
    return result.all()


@router.get(
    "/ai/conversations/{conversation_id}",
    response_model=ConversationDetail,
    tags=["ai"],
)
async def get_conversation(
    conversation_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    conversation = await get_own_conversation(db, user, conversation_id)
    messages = await db.scalars(
        select(Message)
        .filter_by(conversation_id=conversation.id)
        .order_by(Message.created_at)
    )
    return {
        **ConversationOut.model_validate(conversation).model_dump(),
        "messages": messages.all(),
    }


@router.post(
    "/ai/conversations/{conversation_id}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=AnswerOut,
    tags=["ai"],
)
async def ask_question(
    conversation_id: uuid.UUID,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    ai: Annotated[AIService, Depends(get_ai_service)],
    moderator: Annotated[OpenAIModerator | None, Depends(get_moderator)],
    payload: Annotated[MessageCreate, Body(...)],
):
    await rate_limit(request, f"ai:user:{user.id}", 20, 60)

    asked_at = datetime.now(timezone.utc)
    conversation = await get_own_conversation(db, user, conversation_id)
    await db.commit()

    moderation = await moderator.check(payload.content) if moderator else None
    question = Message(
        conversation_id=conversation.id,
        role="user",
        content=payload.content,
        created_at=asked_at,
        moderation_flagged=moderation.flagged if moderation else None,
        moderation_categories=moderation.categories if moderation else None,
    )

    if moderation and moderation.flagged:
        refusal = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=REFUSAL,
            created_at=datetime.now(timezone.utc),
        )
        db.add_all([question, refusal])
        conversation.updated_at = func.now()
        await db.commit()
        return {**MessageOut.model_validate(refusal).model_dump(), "in_scope": False}

    knowledge_bases = (await db.scalars(select(KnowledgeBase))).all()
    if not knowledge_bases:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No knowledge bases have been set up yet. Please contact admin",
        )
    recent = await db.scalars(
        select(Message)
        .filter_by(conversation_id=conversation.id)
        .order_by(Message.created_at.desc())
        .limit(settings.AI_HISTORY_LIMIT)
    )
    messages = [
        {"role": message.role, "content": message.content}
        for message in reversed(recent.all())
    ]
    messages.append({"role": "user", "content": payload.content})

    await db.commit()

    try:
        reply = await ai.answer(build_instructions(knowledge_bases), messages)
    except AIServiceError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is unavailable, please try again later",
        )

    answer = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=reply.answer,
        created_at=datetime.now(timezone.utc),
    )
    db.add_all([question, answer])
    conversation.updated_at = func.now()
    await db.commit()
    return {
        **MessageOut.model_validate(answer).model_dump(),
        "in_scope": reply.in_scope,
    }
