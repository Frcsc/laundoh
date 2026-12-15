from pydantic import BaseModel, Field, PostgresDsn, SecretStr
from sqlalchemy.engine import make_url


class SqlAlchemySettings(BaseModel):
    SQLALCHEMY_DATABASE_URL: PostgresDsn

    @property
    def async_url(self) -> str:
        url = make_url(self.SQLALCHEMY_DATABASE_URL.unicode_string())
        return url.set(drivername="postgresql+asyncpg").render_as_string(
            hide_password=False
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
