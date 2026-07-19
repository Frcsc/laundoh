import asyncio
from logging.config import fileConfig

from sqlalchemy import pool, text
from app.models import base
from app.core.settings import settings
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context


SCHEMA = settings.DATABASE_SETTINGS.SCHEMA_NAME

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
target_metadata = base.Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.

# Update database URL
# config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
async_url = settings.SQLALCHEMY_DATABASE_URL.SQLALCHEMY_DATABASE_URL.unicode_string()

if settings.SQLALCHEMY_DATABASE_URL.SQLALCHEMY_DATABASE_URL.scheme == "postgresql":
    async_url = async_url.replace(
        "postgresql", "postgresql+asyncpg"
    ) 

config.set_main_option("sqlalchemy.url", async_url)


def process_revision_directives(context, revision, directives):
    if config.cmd_opts is not None and getattr(config.cmd_opts, "autogenerate", False):
        script = directives[0]
        if script.upgrade_ops.is_empty():
            directives[:] = []
            print("No changes in schema detected, skipping migration file generation.")


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        process_revision_directives=process_revision_directives,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    # Figure out the dialect being used
    dialect = connection.dialect.name  # "postgresql" | "sqlite"

    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        process_revision_directives=process_revision_directives,
    )

    with context.begin_transaction():

        if dialect == "postgresql" and SCHEMA:
            # Create the schema if it does not exist
            context.execute(text(f'CREATE SCHEMA IF NOT EXISTS {SCHEMA}'))
            # Set the search path to the desired schema
            context.execute(text(f'SET search_path TO {SCHEMA}'))

        if dialect == "sqlite":
            # SQLite does not support schemas; no action needed
            pass

        context.run_migrations()

async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine and associate a connection with the context."""

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
