from typing import Literal, Optional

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


class ProdSettings(GlobalSettings):
    SQLALCHEMY_DATABASE_URL: SqlAlchemySettings
    DATABASE_SETTINGS: DataBaseSettings = DataBaseSettings()
    AUTH_JWT: AuthSettings


class DevSettings(ProdSettings):
    SQLALCHEMY_DATABASE_URL: SqlAlchemySettings = SqlAlchemySettings(
        SQLALCHEMY_DATABASE_URL="sqlite+aiosqlite:///./laundoh.db"
    )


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
