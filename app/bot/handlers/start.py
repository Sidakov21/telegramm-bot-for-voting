from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.common import nominations_kb, public_results_kb
from app.bot.states import VotingStates
from app.config import Settings, get_settings
from app.database.models import EventStatus
from app.services.result_service import ResultService
from app.services.voting_service import VotingService

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    event, voted = await voting.can_vote(message.from_user.id)

    if event.status == EventStatus.draft:
        await message.answer("Голосование ещё готовится. Загляните позже.")
        return

    if event.status == EventStatus.finished:
        text = "Голосование завершено. Спасибо за участие!"
        if event.public_results_enabled:
            await message.answer(text, reply_markup=public_results_kb())
        else:
            await message.answer(text)
        return

    if event.status == EventStatus.closed:
        text = "Голосование сейчас закрыто. Ожидайте открытия."
        if event.public_results_enabled:
            await message.answer(text, reply_markup=public_results_kb())
        else:
            await message.answer(text)
        return

    # open
    if voted:
        text = "Ваш голос уже учтён. Повторное голосование невозможно."
        if event.public_results_enabled:
            await message.answer(text, reply_markup=public_results_kb())
        else:
            await message.answer(text)
        return

    nominations = await voting.list_nominations(event.id)
    await state.set_state(VotingStates.choosing_nomination)
    await message.answer(
        f"Добро пожаловать на {event.name}!\n\n"
        "Выберите одну номинацию, затем один проект. "
        "После подтверждения изменить голос нельзя.",
        reply_markup=nominations_kb(nominations),
    )


@router.callback_query(F.data == "public:results")
async def public_results(callback: CallbackQuery, session: AsyncSession) -> None:
    results = ResultService(session)
    overview = await results.overview()
    event = overview["event"]
    if not event.public_results_enabled:
        await callback.answer("Публичные результаты выключены", show_alert=True)
        return
    text = await results.format_public_summary()
    await callback.message.answer(text)
    await callback.answer()


@router.message(Command("help"))
async def cmd_help(message: Message, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    await message.answer(
        "Бот народного голосования ЭКСПО.\n"
        "/start — начать голосование\n"
        + ("/admin — меню организатора\n" if settings.is_admin(message.from_user.id) else "")
    )
