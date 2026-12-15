from fastapi import APIRouter

from app.api.routes import (
    assistants,
    auth,
    conversations,
    games,
    health,
    llm_profiles,
    tones,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(assistants.router, prefix="/assistants", tags=["assistants"])
api_router.include_router(tones.router, prefix="/tones", tags=["tones"])
api_router.include_router(conversations.router, prefix="/conversations", tags=["conversations"])
api_router.include_router(
    games.conversation_router,
    prefix="/conversations",
    tags=["games"],
)
api_router.include_router(
    games.session_router,
    prefix="/game-sessions",
    tags=["games"],
)
api_router.include_router(llm_profiles.router, prefix="/llm-profiles", tags=["config"])
