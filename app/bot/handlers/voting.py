from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.common import confirm_vote_kb, projects_kb, public_results_kb, voter_roles_kb
from app.bot.states import VotingStates
from app.config import get_settings
from app.database.models import VoterRole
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
    voter_role: VoterRole,
    page: int,
) -> None:
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    event, voted = await voting.can_vote(callback.from_user.id)
    if voted:
        await callback.answer("Голос уже учтён", show_alert=True)
        return
    page_projects, total_pages = await voting.list_projects_page(
        event.id, page, settings.projects_per_page
    )
    await state.set_state(VotingStates.choosing_project)
    await state.update_data(voter_role=voter_role.value, page=page)
    text = (
        f"Роль: {voter_role.label}\n\n"
        f"Выберите проект (стр. {page + 1}/{total_pages}):"
    )
    await callback.message.edit_text(
        text,
        reply_markup=projects_kb(
            page_projects,
            voter_role=voter_role,
            page=page,
            total_pages=total_pages,
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "back:roles")
async def back_to_roles(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(VotingStates.choosing_role)
    await callback.message.edit_text(
        "Выберите свою роль для голосования:",
        reply_markup=voter_roles_kb(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("role:"))
async def choose_role(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    try:
        voter_role = VoterRole(callback.data.split(":")[1])
    except ValueError:
        await callback.answer("Неизвестная роль", show_alert=True)
        return
    await _show_projects(callback, session, state, voter_role, 0)


@router.callback_query(F.data.startswith("page:"))
async def change_page(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    _, role_value, page_s = callback.data.split(":")
    try:
        voter_role = VoterRole(role_value)
    except ValueError:
        await callback.answer("Неизвестная роль", show_alert=True)
        return
    await _show_projects(callback, session, state, voter_role, int(page_s))


@router.callback_query(F.data.startswith("proj:"))
async def choose_project(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    _, role_value, project_id_s = callback.data.split(":")
    try:
        voter_role = VoterRole(role_value)
    except ValueError:
        await callback.answer("Неизвестная роль", show_alert=True)
        return
    project_id = int(project_id_s)
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    try:
        project = await voting.get_project(project_id)
    except NotFoundError:
        await callback.answer("Проект недоступен", show_alert=True)
        return

    await state.set_state(VotingStates.confirming)
    await state.update_data(voter_role=voter_role.value, project_id=project_id)
    details = [
        "Подтверждение голоса",
        "",
        f"Роль: {voter_role.label}",
        f"Проект: {project.name}",
    ]
    if project.table_number:
        details.append(f"Стол: {project.table_number}")
    if project.short_description:
        details.extend(["", project.short_description])
    details.extend(
        [
            "",
            "Подтвердить голос? Пока голосование открыто, его можно будет отменить "
            "через меню и проголосовать снова.",
        ]
    )
    text = "\n".join(details)
    if project.logo_file_id:
        await callback.message.answer_photo(
            photo=project.logo_file_id,
            caption=text,
            reply_markup=confirm_vote_kb(voter_role, project_id),
        )
        await callback.message.delete()
    else:
        await callback.message.edit_text(
            text,
            reply_markup=confirm_vote_kb(voter_role, project_id),
        )
    await callback.answer()


@router.callback_query(F.data.startswith("confirm:"))
async def confirm_vote(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    _, role_value, project_id_s = callback.data.split(":")
    try:
        voter_role = VoterRole(role_value)
    except ValueError:
        await callback.answer("Неизвестная роль", show_alert=True)
        return
    settings = get_settings()
    voting = VotingService(session, settings.hmac_secret)
    try:
        result = await voting.cast_vote(
            telegram_id=callback.from_user.id,
            voter_role=voter_role,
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
        f"Роль: {result.voter_role.label}\n"
        f"Проект: {result.project_name}\n\n"
        "Спасибо за участие. Пока голосование открыто, вы можете отменить голос "
        "через меню и проголосовать снова."
    )
    kb = public_results_kb() if event.public_results_enabled else None
    if callback.message.photo:
        await callback.message.answer(text, reply_markup=kb)
    else:
        await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()
