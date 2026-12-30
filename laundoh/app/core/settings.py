from typing import Literal, Optional, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .utils_settings import AuthSettings, DataBaseSettings, SqlAlchemySettings


class GlobalSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
        hide_input_in_errors=True,
    )

    ENV_STATE: Optional[str] = "dev"
    REDIS_URL: str = "redis://redis:6379/0"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "DEBUG"
    CORS_ORIGINS: list[str] = []
    AI_PROVIDER: Literal["openai", "anthropic"] = "openai"
    AI_MODERATION_ENABLED: bool = True
    OPENAI_MODEL: str = "gpt-6-luna"
    ANTHROPIC_MODEL: str = "claude-haiku-5-5"
    AI_MAX_OUTPUT_TOKENS: int = Field(default=4000, ge=16)
    AI_HISTORY_LIMIT: int = Field(default=20, ge=0)
    AI_REFUSAL_MESSAGE: str = Field(
        default="I can't help with that request.", min_length=1
    )


class ProdSettings(GlobalSettings):
    SQLALCHEMY_DATABASE_URL: SqlAlchemySettings
    DATABASE_SETTINGS: DataBaseSettings = DataBaseSettings()
    AUTH_JWT: AuthSettings
    OPENAI_API_KEY: SecretStr | None = Field(default=None, min_length=1)
    ANTHROPIC_API_KEY: SecretStr | None = Field(default=None, min_length=1)

    @field_validator("OPENAI_API_KEY", "ANTHROPIC_API_KEY", mode="before")
    @classmethod
    def empty_key_is_unset(cls, value):
        return value or None

    @model_validator(mode="after")
    def require_ai_provider_key(self) -> Self:
        key_name = f"{self.AI_PROVIDER.upper()}_API_KEY"
        if getattr(self, key_name) is None:
            raise ValueError(
                f"{key_name} is required when AI_PROVIDER is {self.AI_PROVIDER}"
            )
        if self.AI_MODERATION_ENABLED and self.OPENAI_API_KEY is None:
            raise ValueError(
                "OPENAI_API_KEY is required when AI_MODERATION_ENABLED is true"
            )
        return self


class DevSettings(ProdSettings):
    pass


class FactorySettings:
    def __init__(self, env_state: Optional[str]):
        self.env_state = env_state

    def __call__(self):
        if self.env_state == "dev":
            return DevSettings()

        elif self.env_state == "prod":
            return ProdSettings()

        else:
            raise ValueError(f"Invalid ENV_STATE: {self.env_state}")


settings = FactorySettings(GlobalSettings().ENV_STATE)()
