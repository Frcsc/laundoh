from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.settings import settings


def get_engine():
    """Create and return an async SQLAlchemy engine connected to the database.

    Returns:
        sqlalchemy.ext.asyncio.AsyncEngine: An async SQLAlchemy engine instance.
    """
    async_url = (
        settings.SQLALCHEMY_DATABASE_URL.SQLALCHEMY_DATABASE_URL.unicode_string()
    )

    if settings.SQLALCHEMY_DATABASE_URL.SQLALCHEMY_DATABASE_URL.scheme == "postgresql":
        async_url = async_url.replace(
            "postgresql", "postgresql+asyncpg"
        )  # TODO remove when secrets are updated

    # for sqlite change the create_async_engine to create_async_engine('sqlite+aiosqlite:///./test.db')
    if "sqlite" in async_url:
        return create_async_engine(async_url, echo=False, echo_pool=False)

    # IMPORTANT: tell asyncpg to start every connection with our tenant schema
    connect_args = {
        "server_settings": {
            # Set the search_path to the desired schema and pg_temp for temporary tables.
            # Good practice to include pg_temp when setting search_path last.
            # https://stackoverflow.com/questions/72139306/why-include-pg-temp-in-search-path-at-all-when-using-security-definer
            "search_path": f"{settings.DATABASE_SETTINGS.SCHEMA_NAME},pg_temp"
        }
    }

    return create_async_engine(
        async_url,
        echo=False,
        echo_pool=False,
        pool_size=200,  # maximum number of connections
        max_overflow=5,  # maximum number of overflow connections
        pool_timeout=30,  # timeout for getting a connection from the pool
        pool_recycle=1800,  # recycle connections after 30 minutes
        pool_pre_ping=True,  # Add pre-ping to test connections
        connect_args=connect_args,  # set the search_path on connection
    )


engine = get_engine()

SessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
    autoflush=False,
)


async def get_db():
    """Provide an async database session for a request and ensure it is properly closed after use.

    Yields:
        sqlalchemy.ext.asyncio.AsyncSession: An async database session object.
    """
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
