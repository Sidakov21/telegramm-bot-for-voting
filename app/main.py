import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher, types
from aiogram.fsm.storage.memory import MemoryStorage
from alembic import command
from alembic.config import Config

from app.bot.handlers import setup_routers
from app.bot.middlewares import DbSessionMiddleware
from app.config import get_settings
from app.database.repositories.event_repo import EventRepository
from app.database.session import dispose_engine, init_engine


def run_migrations() -> None:
    cfg = Config("alembic.ini")
    settings = get_settings()
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(cfg, "head")


async def bootstrap_event(session_factory) -> None:
    settings = get_settings()
    async with session_factory() as session:
        repo = EventRepository(session)
        event = await repo.ensure_default_event(settings.event_name)
        logging.info("Event ready id=%s status=%s", event.id, event.status.value)


async def main() -> None:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)

    session_factory = init_engine()
    await bootstrap_event(session_factory)

    bot = Bot(token=settings.bot_token)
    await bot.set_my_commands([
        types.BotCommand(command="start", description="Запустить голосование"),
        types.BotCommand(command="admin", description="Меню администратора"),
    ])
    dp = Dispatcher(storage=MemoryStorage())
    dp.update.middleware(DbSessionMiddleware(session_factory))
    dp.include_router(setup_routers())

    logging.info("Starting bot polling")
    try:
        await dp.start_polling(bot)
    finally:
        await dispose_engine()
        await bot.session.close()


if __name__ == "__main__":
    run_migrations()
    asyncio.run(main())
