import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from app.api.admin import router as admin_router
from app.api.ai import router as ai_router
from app.api.user import router as user_router
from app.core.settings import settings
from app.services.ai import OpenAIModerator, create_ai_service

app_logger = logging.getLogger("app")
if not app_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    app_logger.addHandler(handler)
app_logger.setLevel(settings.LOG_LEVEL)
app_logger.propagate = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs once per process: initialise DB, etc.
    """
    app.state.redis = Redis.from_url(
        settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1
    )

    app.state.ai = create_ai_service()
    app.state.moderator = OpenAIModerator() if settings.AI_MODERATION_ENABLED else None

    yield  # Application runs here

    await app.state.ai.close()
    if app.state.moderator:
        await app.state.moderator.close()
    await app.state.redis.aclose()

    # 3) Graceful shutdown tasks (nothing yet)
    logging.info("Shutting down LaundohBot")


app = FastAPI(
    title="Laundoh API",
    version="0.0.1",
    lifespan=lifespan,
    redirect_slashes=False,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(user_router, prefix="/user")
app.include_router(admin_router, prefix="/admin")
app.include_router(ai_router)


@app.get("/ai/health", tags=["health"])
async def root():
    return {"status": "ok", "version": app.version}
