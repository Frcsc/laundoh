import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware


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
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten later
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/laundoh/health", tags=["health"])
async def root():
    return {
        "status": "ok", 
        "version": app.version
    }

@app.post("/test", tags=["test"])
async def test(request: Request):
    print(f"Headers: {dict(request.headers)}")
    print(f"Request body: {await request.body()}")
    return {"message": f"Hello, {request.query_params.get('name', 'World')}!"}