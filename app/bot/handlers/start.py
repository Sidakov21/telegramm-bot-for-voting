from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.common import main_menu_kb, public_results_kb, voter_roles_kb
from app.bot.states import VotingStates
from app.config import Settings, get_settings
from app.database.models import EventStatus, VoterRole
from app.services.result_service import ResultService
from app.services.voting_service import VotingService

router = Router(name="start")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    settings = get_settings()
    is_admin = settings.is_admin(message.from_user.id)

    await message.answer(
        f"Добро пожаловать в бот голосования {settings.event_name}!\n\n"
        "Используйте кнопки меню ниже для управления.",
        reply_markup=main_menu_kb(is_admin=is_admin),
    )


@router.message(F.text == "🗳 Голосовать")
async def start_voting_flow(message: Message, session: AsyncSession, state: FSMContext) -> None:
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
        text = "Ваш голос уже учтён. Чтобы изменить или отменить его, выберите '📊 Мой голос / Отмена'."
        await message.answer(text)
        return

    await state.set_state(VotingStates.choosing_role)
    await message.answer(
        "Выберите свою роль для голосования:",
        reply_markup=voter_roles_kb(),
    )


@router.message(F.text == "📊 Мой голос / Отмена")
async def show_my_vote(message: Message, session: AsyncSession) -> None:
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    event, vote = await voting.get_user_vote(message.from_user.id)

    if not vote:
        await message.answer("Вы ещё не голосовали.")
        return

    project = await voting.get_project(vote.project_id)
    text = (
        f"Ваш текущий голос:\n"
        f"👤 Роль: {VoterRole(vote.voter_role).label}\n"
        f"🚀 Проект: {project.name}\n\n"
    )

    if event.status == EventStatus.open:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="❌ Отменить мой голос",
                        callback_data="vote:cancel_confirm",
                    )
                ]
            ]
        )
        text += "Пока голосование открыто, вы можете отменить свой голос и проголосовать заново."
        await message.answer(text, reply_markup=kb)
    else:
        text += "Голосование закрыто, изменение голоса невозможно."
        await message.answer(text)


@router.callback_query(F.data == "vote:cancel_confirm")
async def process_cancel_vote(callback: CallbackQuery, session: AsyncSession) -> None:
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    event, _ = await voting.can_vote(callback.from_user.id)

    if event.status != EventStatus.open:
        await callback.answer("Голосование закрыто, отмена невозможна.", show_alert=True)
        return

    success = await voting.cancel_vote(callback.from_user.id)
    if success:
        await callback.message.edit_text("Ваш голос был успешно отменён. Теперь вы можете проголосовать снова.")
    else:
        await callback.answer("Голос не найден.", show_alert=True)
        return
    await callback.answer()


@router.callback_query(F.data == "public:results")
async def public_results(callback: CallbackQuery, session: AsyncSession) -> None:
    results = ResultService(session)
    overview = await results.overview()
    if not overview["event"].public_results_enabled:
        await callback.answer("Публичные результаты выключены", show_alert=True)
        return
    text = await results.format_public_summary()
    await callback.message.answer(text)
    await callback.answer()


@router.message(F.text == "⚙️ Админ-меню")
async def admin_menu_text(message: Message, session: AsyncSession, state: FSMContext) -> None:
    from app.bot.handlers.admin.menu import admin_cmd

    await admin_cmd(message, session, state)


@router.message(Command("help"))
async def cmd_help(message: Message, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    await message.answer(
        "Бот народного голосования ЭКСПО.\n"
        "/start — начать голосование\n"
        + ("/admin — меню организатора\n" if settings.is_admin(message.from_user.id) else "")
    )
