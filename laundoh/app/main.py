import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.user import router as user_router
from app.core.settings import settings

logging.basicConfig(
    level=settings.LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    force=True,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """
    Runs once per process: initialise DB, etc.
    """

    yield  # Application runs here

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
    allow_origins=["*"],  # tighten later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user_router, prefix="/user")


@app.get("/ai/health", tags=["health"])
async def root():
    return {"status": "ok", "version": app.version}
