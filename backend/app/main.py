from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import guest, health, moderation
from app.config import settings
from app.ws import chat

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(guest.router)
app.include_router(moderation.router)
app.include_router(chat.router)
