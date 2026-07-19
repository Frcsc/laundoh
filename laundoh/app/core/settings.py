
from pydantic_settings import (
    BaseSettings,
    # PydanticBaseSettingsSource,
    SettingsConfigDict
)
from typing import Optional
from .utils_settings import SqlAlchemySettings, AuthSettings, DataBaseSettings

class GlobalSettings(BaseSettings):
    ENV_STATE: Optional[str] = "dev"
    REDIS_URL: str = "redis://redis:6379/0"


class ProdSettings(GlobalSettings):
    model_config = SettingsConfigDict(env_nested_delimiter="__")
    SQLALCHEMY_DATABASE_URL: SqlAlchemySettings
    DATABASE_SETTINGS: DataBaseSettings = DataBaseSettings()
    AUTH_JWT: AuthSettings


class DevSettings(ProdSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
    SQLALCHEMY_DATABASE_URL: SqlAlchemySettings = SqlAlchemySettings(
        SQLALCHEMY_DATABASE_URL="sqlite+aiosqlite:///./laundoh.db"
    )
    AUTH_JWT: AuthSettings = AuthSettings(SECRET_KEY="dev-secret-key")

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