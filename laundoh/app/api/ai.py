import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_db
from app.core.rate_limit import rate_limit
from app.core.security import get_current_admin, get_current_user
from app.core.settings import settings
from app.db.conversations import get_own_conversation
from app.models.ai import Conversation, KnowledgeBase, Message
from app.models.user import User
from app.schemas.ai import (
    AnswerOut,
    ConversationDetail,
    ConversationOut,
    KnowledgeBaseCreate,
    KnowledgeBaseOut,
    KnowledgeBaseUpdate,
    MessageCreate,
    MessageOut,
)
from app.services.ai import (
    AIService,
    AIServiceError,
    OpenAIModerator,
    build_instructions,
    get_ai_service,
    get_moderator,
    run_checks,
)
from app.services.pii import clean

router = APIRouter()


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
    is_active: Annotated[bool | None, Query()] = None,
):
    query = select(KnowledgeBase).order_by(KnowledgeBase.name)
    if is_active is not None:
        query = query.filter_by(is_active=is_active)
    return (await db.scalars(query)).all()


@router.patch(
    "/knowledge-bases/{knowledge_base_id}",
    response_model=KnowledgeBaseOut,
    tags=["knowledge bases"],
)
async def update_knowledge_base(
    knowledge_base_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
    payload: Annotated[KnowledgeBaseUpdate, Body(...)],
):
    knowledge_base = await db.get(KnowledgeBase, knowledge_base_id)
    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found"
        )
    knowledge_base.is_active = payload.is_active
    await db.commit()
    await db.refresh(knowledge_base)
    return knowledge_base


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
    "/ai/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=AnswerOut,
    tags=["ai"],
)
async def ask_question(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    ai: Annotated[AIService, Depends(get_ai_service)],
    moderator: Annotated[OpenAIModerator | None, Depends(get_moderator)],
    payload: Annotated[MessageCreate, Body(...)],
):
    await rate_limit(request, f"ai:user:{user.id}", 20, 60)

    asked_at = datetime.now(timezone.utc)
    if payload.conversation_id:
        conversation = await get_own_conversation(db, user, payload.conversation_id)
    else:
        conversation = Conversation(id=uuid.uuid4(), user_id=user.id)
    await db.commit()

    cleaned_question = clean(payload.content)
    moderation = await moderator.check(cleaned_question) if moderator else None
    question = Message(
        conversation=conversation,
        role="user",
        content=payload.content,
        created_at=asked_at,
        moderation_flagged=moderation.flagged if moderation else None,
        moderation_categories=moderation.categories if moderation else None,
        in_history=not (moderation and moderation.flagged),
    )

    if moderation and moderation.flagged:
        refusal = Message(
            conversation=conversation,
            role="assistant",
            content=settings.AI_REFUSAL_MESSAGE,
            created_at=datetime.now(timezone.utc),
            reply_to=question,
            in_history=False,
        )
        conversation.updated_at = func.now()
        db.add_all([conversation, question, refusal])
        await db.commit()
        return {
            **MessageOut.model_validate(refusal).model_dump(),
            "conversation_id": conversation.id,
            "in_scope": False,
        }

    knowledge_bases = (
        await db.scalars(select(KnowledgeBase).filter_by(is_active=True))
    ).all()
    if not knowledge_bases:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No knowledge bases have been set up yet. Please contact admin",
        )
    previous_message_at = await db.scalar(
        select(func.max(Message.created_at)).filter_by(conversation_id=conversation.id)
    )
    recent = await db.scalars(
        select(Message)
        .filter_by(conversation_id=conversation.id, in_history=True)
        .order_by(Message.created_at.desc())
        .limit(settings.AI_HISTORY_LIMIT)
    )
    messages = [
        {"role": message.role, "content": clean(message.content)}
        for message in reversed(recent.all())
    ]
    messages.append({"role": "user", "content": cleaned_question})

    await db.commit()

    instructions = build_instructions(knowledge_bases, asked_at, previous_message_at)
    try:
        reply = await ai.answer(instructions, messages)
    except AIServiceError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI service is unavailable, please try again later",
        )

    answer_checks = [moderator.check] if moderator else []
    answer_check = await run_checks(answer_checks, clean(reply.answer))
    answer_flagged = bool(answer_check and answer_check.flagged)

    answer = Message(
        conversation=conversation,
        role="assistant",
        content=settings.AI_REFUSAL_MESSAGE if answer_flagged else reply.answer,
        original_content=reply.answer if answer_flagged else None,
        created_at=datetime.now(timezone.utc),
        reply_to=question,
        moderation_flagged=answer_check.flagged if answer_check else None,
        moderation_categories=answer_check.categories if answer_check else None,
    )
    conversation.updated_at = func.now()
    db.add_all([conversation, question, answer])
    await db.commit()
    return {
        **MessageOut.model_validate(answer).model_dump(),
        "conversation_id": conversation.id,
        "in_scope": False if answer_flagged else reply.in_scope,
    }
