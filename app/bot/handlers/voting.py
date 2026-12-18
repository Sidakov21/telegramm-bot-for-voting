from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.common import confirm_vote_kb, nominations_kb, projects_kb, public_results_kb
from app.bot.states import VotingStates
from app.config import get_settings
from app.services.voting_service import (
    AlreadyVotedError,
    NotFoundError,
    VotingClosedError,
    VotingService,
)

router = Router(name="voting")


async def _show_projects(
    callback: CallbackQuery,
    session: AsyncSession,
    state: FSMContext,
    nomination_id: int,
    page: int,
) -> None:
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    event, voted = await voting.can_vote(callback.from_user.id)
    if voted:
        await callback.answer("Голос уже учтён", show_alert=True)
        return
    nomination = await voting.get_nomination(nomination_id)
    page_projects, total_pages = await voting.list_projects_page(
        event.id, page, settings.projects_per_page
    )
    await state.set_state(VotingStates.choosing_project)
    await state.update_data(nomination_id=nomination_id, page=page)
    text = (
        f"Номинация: {nomination.name}\n"
        f"{nomination.description}\n\n"
        f"Выберите проект (стр. {page + 1}/{total_pages}):"
    )
    await callback.message.edit_text(
        text,
        reply_markup=projects_kb(
            page_projects,
            nomination_id=nomination_id,
            page=page,
            total_pages=total_pages,
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "back:noms")
async def back_to_nominations(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    event, voted = await voting.can_vote(callback.from_user.id)
    if voted:
        await callback.answer("Голос уже учтён", show_alert=True)
        return
    nominations = await voting.list_nominations(event.id)
    await state.set_state(VotingStates.choosing_nomination)
    await callback.message.edit_text(
        "Выберите одну номинацию:",
        reply_markup=nominations_kb(nominations),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("nom:"))
async def choose_nomination(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    nomination_id = int(callback.data.split(":")[1])
    await _show_projects(callback, session, state, nomination_id, 0)


@router.callback_query(F.data.startswith("page:"))
async def change_page(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    _, nomination_id_s, page_s = callback.data.split(":")
    await _show_projects(callback, session, state, int(nomination_id_s), int(page_s))


@router.callback_query(F.data.startswith("proj:"))
async def choose_project(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    _, nomination_id_s, project_id_s = callback.data.split(":")
    nomination_id = int(nomination_id_s)
    project_id = int(project_id_s)
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    try:
        nomination = await voting.get_nomination(nomination_id)
        project = await voting.get_project(project_id)
    except NotFoundError:
        await callback.answer("Проект или номинация недоступны", show_alert=True)
        return

    await state.set_state(VotingStates.confirming)
    await state.update_data(nomination_id=nomination_id, project_id=project_id)

    logo_note = ""
    text = (
        f"Подтверждение голоса\n\n"
        f"Номинация: {nomination.name}\n"
        f"Проект: {project.name}\n"
        f"Стол: {project.table_number or '—'}\n\n"
        f"{project.short_description}\n\n"
        f"Подтвердить голосование? Изменить голос после этого будет нельзя."
        f"{logo_note}"
    )
    if project.logo_file_id:
        await callback.message.answer_photo(
            photo=project.logo_file_id,
            caption=text,
            reply_markup=confirm_vote_kb(nomination_id, project_id),
        )
        await callback.message.delete()
    else:
        await callback.message.edit_text(
            text,
            reply_markup=confirm_vote_kb(nomination_id, project_id),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm:"))
async def confirm_vote(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    _, nomination_id_s, project_id_s = callback.data.split(":")
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    try:
        result = await voting.cast_vote(
            telegram_id=callback.from_user.id,
            nomination_id=int(nomination_id_s),
            project_id=int(project_id_s),
        )
    except AlreadyVotedError:
        await callback.answer("Голос уже учтён", show_alert=True)
        await state.clear()
        return
    except VotingClosedError:
        await callback.answer("Голосование закрыто", show_alert=True)
        await state.clear()
        return
    except NotFoundError:
        await callback.answer("Данные устарели", show_alert=True)
        return
    except Exception:
        await callback.answer("Не удалось сохранить голос. Попробуйте ещё раз.", show_alert=True)
        raise

    await state.clear()
    event, _ = await voting.can_vote(callback.from_user.id)
    text = (
        "Голос принят!\n\n"
        f"Номинация: {result.nomination_name}\n"
        f"Проект: {result.project_name}\n\n"
        "Спасибо за участие."
    )
    kb = public_results_kb() if event.public_results_enabled else None
    if callback.message.photo:
        await callback.message.answer(text, reply_markup=kb)
    else:
        await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()
