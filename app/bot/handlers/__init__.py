from aiogram import Router

from app.bot.handlers.admin import router as admin_router
from app.bot.handlers.start import router as start_router
from app.bot.handlers.voting import router as voting_router


def setup_routers() -> Router:
    root = Router()
    root.include_router(start_router)
    root.include_router(voting_router)
    root.include_router(admin_router)
    return root
