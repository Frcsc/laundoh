import logging
from typing import Protocol

from anthropic import AnthropicError, AsyncAnthropic
from fastapi import Request
from openai import AsyncOpenAI, OpenAIError
from pydantic import ValidationError

from app.core.settings import settings
from app.models.ai import KnowledgeBase
from app.schemas.ai import AIAnswer, ModerationResult

logger = logging.getLogger(__name__)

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


class AIServiceError(Exception):
    pass


class AIService(Protocol):
    async def answer(
        self, instructions: str, messages: list[dict[str, str]]
    ) -> AIAnswer: ...

    async def close(self) -> None: ...


class OpenAIService:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY.get_secret_value(),
            timeout=60,
            max_retries=1,
        )

    async def answer(
        self, instructions: str, messages: list[dict[str, str]]
    ) -> AIAnswer:
        try:
            response = await self._client.responses.parse(
                model=settings.OPENAI_MODEL,
                instructions=instructions,
                input=messages,
                text_format=AIAnswer,
                max_output_tokens=settings.AI_MAX_OUTPUT_TOKENS,
                store=False,
            )
        except (OpenAIError, ValidationError) as exc:
            logger.error("OpenAI request failed: %s", type(exc).__name__)
            raise AIServiceError from exc

        parsed = response.output_parsed
        if response.status != "completed" or parsed is None or not parsed.answer:
            logger.error(
                "OpenAI returned no full answer: status=%s details=%s",
                response.status,
                response.incomplete_details,
            )
            raise AIServiceError
        return parsed

    async def close(self) -> None:
        await self._client.close()


class AnthropicService:
    def __init__(self) -> None:
        self._client = AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY.get_secret_value(),
            timeout=60,
            max_retries=1,
        )

    async def answer(
        self, instructions: str, messages: list[dict[str, str]]
    ) -> AIAnswer:
        try:
            response = await self._client.messages.parse(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=settings.AI_MAX_OUTPUT_TOKENS,
                system=instructions,
                messages=messages,
                output_format=AIAnswer,
            )
        except (AnthropicError, ValidationError) as exc:
            logger.error("Anthropic request failed: %s", type(exc).__name__)
            raise AIServiceError from exc

        parsed = response.parsed_output
        if response.stop_reason != "end_turn" or parsed is None or not parsed.answer:
            logger.error(
                "Anthropic returned no full answer: stop_reason=%s",
                response.stop_reason,
            )
            raise AIServiceError
        return parsed

    async def close(self) -> None:
        await self._client.close()


class OpenAIModerator:
    def __init__(self) -> None:
        self._client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY.get_secret_value(),
            timeout=10,
            max_retries=1,
        )

    async def check(self, text: str) -> ModerationResult | None:
        try:
            response = await self._client.moderations.create(
                model="omni-moderation-latest", input=text
            )
        except OpenAIError as exc:
            logger.warning(
                "Moderation unavailable, not checked: %s", type(exc).__name__
            )
            return None

        result = response.results[0]
        categories = result.categories.model_dump(by_alias=True)
        return ModerationResult(
            flagged=result.flagged,
            categories=sorted(name for name, hit in categories.items() if hit),
        )

    async def close(self) -> None:
        await self._client.close()


def get_moderator(request: Request) -> OpenAIModerator | None:
    return request.app.state.moderator


def create_ai_service() -> AIService:
    if settings.AI_PROVIDER == "anthropic":
        return AnthropicService()
    return OpenAIService()


def get_ai_service(request: Request) -> AIService:
    return request.app.state.ai
