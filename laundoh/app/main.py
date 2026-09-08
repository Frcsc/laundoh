import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.api.user import router as user_router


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
    return {
        "status": "ok", 
        "version": app.version
    }

@app.post("/test", tags=["test"])
async def test(request: Request):
    print(f"Headers: {dict(request.headers)}")
    print(f"Request body: {await request.body()}")
    return {"message": f"Hello, {request.query_params.get('name', 'World')}!"}

@app.post("/api/cms/contact-us/", tags=["test"])
async def contact_us(request: Request):
    print(f"Data: {await request.json()}")
    return {
        "message": "Contact us endpoint is working!",
        "data": []
    }