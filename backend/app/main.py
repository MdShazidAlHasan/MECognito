from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import conversations, guest, health, moderation, polls
from app.config import settings
from app.db import init_db
from app.ws import chat


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


init_db()

app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(guest.router)
app.include_router(moderation.router)
app.include_router(conversations.router)
app.include_router(polls.router)
app.include_router(chat.router)
