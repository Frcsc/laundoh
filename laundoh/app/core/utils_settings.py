from typing import Annotated

from pydantic import AnyUrl, BaseModel, Field, PostgresDsn, SecretStr, UrlConstraints


class SqlAlchemySettings(BaseModel):
    SQLALCHEMY_DATABASE_URL: (
        PostgresDsn
        | Annotated[AnyUrl, UrlConstraints(allowed_schemes=["sqlite+aiosqlite"])]
    )


class AuthSettings(BaseModel):
    SECRET_KEY: SecretStr = Field(min_length=32)
    TOKEN_TYPE: str = "bearer"
    TOKEN_EXPIRE_MINS: int = 60
    ALGORITHM: str = "HS256"


class DataBaseSettings(BaseModel):
    """Database settings."""

    # HOST: str
    # PORT: int
    # USERNAME: str
    # PASSWORD: SecretStr
    # DATABASE_NAME: str
    SCHEMA_NAME: str = "public"  # Default schema is public
