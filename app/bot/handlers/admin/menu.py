from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.common import (
    admin_menu_kb,
    confirm_reset_kb,
    project_actions_kb,
    projects_admin_kb,
)
from app.bot.states import AdminProjectStates
from app.config import get_settings
from app.database.models import EventStatus
from app.services.export_service import ExportService
from app.services.project_service import ProjectService
from app.services.result_service import ResetForbiddenError, ResultService

router = Router(name="admin")


def _is_admin(user_id: int) -> bool:
    return get_settings().is_admin(user_id)


async def _guard(message_or_cb: Message | CallbackQuery) -> bool:
    user = message_or_cb.from_user
    if user is None or not _is_admin(user.id):
        if isinstance(message_or_cb, CallbackQuery):
            await message_or_cb.answer("Нет доступа", show_alert=True)
        else:
            await message_or_cb.answer("Нет доступа.")
        return False
    return True


async def _render_menu(session: AsyncSession) -> tuple[str, object]:
    results = ResultService(session)
    overview = await results.overview()
    event = overview["event"]
    text = (
        f"Админ-меню\n"
        f"Мероприятие: {event.name}\n"
        f"Статус: {event.status.value}\n"
        f"Голосов: {overview['total_votes']}\n"
        f"Публичные результаты: {'вкл' if event.public_results_enabled else 'выкл'}"
    )
    return text, admin_menu_kb(
        public_enabled=event.public_results_enabled,
        status=event.status.value,
    )


@router.message(Command("admin"))
async def admin_cmd(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if not await _guard(message):
        return
    await state.clear()
    text, kb = await _render_menu(session)
    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "admin:menu")
async def admin_menu(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    if not await _guard(callback):
        return
    await state.clear()
    text, kb = await _render_menu(session)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin:status")
async def admin_status(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    text, kb = await _render_menu(session)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.in_({"admin:open", "admin:close", "admin:finish"}))
async def admin_set_status(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    mapping = {
        "admin:open": EventStatus.open,
        "admin:close": EventStatus.closed,
        "admin:finish": EventStatus.finished,
    }
    status = mapping[callback.data]
    results = ResultService(session)
    await results.set_status(admin_id=callback.from_user.id, status=status)
    text, kb = await _render_menu(session)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer(f"Статус: {status.value}")


@router.callback_query(F.data == "admin:toggle_public")
async def admin_toggle_public(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    results = ResultService(session)
    overview = await results.overview()
    enabled = not overview["event"].public_results_enabled
    await results.set_public_results(admin_id=callback.from_user.id, enabled=enabled)
    text, kb = await _render_menu(session)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    results = ResultService(session)
    overview = await results.overview()
    standings = await results.standings()
    lines = [f"Всего голосов: {overview['total_votes']}", ""]
    for item in standings:
        lines.append(f"{item.voter_role.label} ({item.total_votes} голосов)")
        for place, (name, table, count, share) in enumerate(item.rows[:5], 1):
            award = " — победитель" if count > 0 and place <= item.winner_count else ""
            lines.append(
                f"  {place}. {name} (стол {table or '—'}): {count} ({share:.0f}%){award}"
            )
        lines.append("")
    await callback.message.answer("\n".join(lines))
    await callback.answer()


@router.callback_query(F.data == "admin:projects")
async def admin_projects(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    projects = await ProjectService(session).list_projects()
    if not projects:
        text, kb = await _render_menu(session)
        await callback.message.edit_text("Проектов пока нет.\n\n" + text, reply_markup=kb)
        await callback.answer()
        return
    await callback.message.edit_text(
        "Проекты:",
        reply_markup=projects_admin_kb(projects),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:proj:"))
async def admin_project_card(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    project_id = int(callback.data.split(":")[2])
    projects = await ProjectService(session).list_projects()
    project = next((p for p in projects if p.id == project_id), None)
    if project is None:
        await callback.answer("Не найден", show_alert=True)
        return
    text = (
        f"#{project.id} {project.name}\n"
        f"Стол: {project.table_number or '—'}\n"
        f"Статус: {'активен' if project.is_active else 'архив'}\n\n"
        f"{project.short_description}"
    )
    await callback.message.edit_text(text, reply_markup=project_actions_kb(project.id))
    await callback.answer()


@router.callback_query(F.data.startswith("admin:del:"))
async def admin_delete_project(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    project_id = int(callback.data.split(":")[2])
    result = await ProjectService(session).delete_or_archive(
        admin_id=callback.from_user.id,
        project_id=project_id,
    )
    await callback.answer("Удалён" if result == "deleted" else "Архивирован", show_alert=True)
    projects = await ProjectService(session).list_projects()
    await callback.message.edit_text("Проекты:", reply_markup=projects_admin_kb(projects))


@router.callback_query(F.data == "admin:add_project")
async def admin_add_project(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback):
        return
    await state.set_state(AdminProjectStates.waiting_name)
    await callback.message.answer("Введите название проекта:")
    await callback.answer()


@router.message(AdminProjectStates.waiting_name)
async def admin_project_name(message: Message, state: FSMContext) -> None:
    if not await _guard(message):
        return
    await state.update_data(name=message.text.strip())
    await state.set_state(AdminProjectStates.waiting_description)
    await message.answer("Введите краткое описание:")


@router.message(AdminProjectStates.waiting_description)
async def admin_project_description(message: Message, state: FSMContext) -> None:
    if not await _guard(message):
        return
    await state.update_data(short_description=message.text.strip())
    await state.set_state(AdminProjectStates.waiting_table)
    await message.answer("Введите номер стола:")


@router.message(AdminProjectStates.waiting_table)
async def admin_project_table(message: Message, state: FSMContext) -> None:
    if not await _guard(message):
        return
    await state.update_data(table_number=message.text.strip())
    await state.set_state(AdminProjectStates.waiting_logo)
    await message.answer("Пришлите логотип (фото) или отправьте «-», чтобы пропустить:")


@router.message(AdminProjectStates.waiting_logo)
async def admin_project_logo(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if not await _guard(message):
        return
    data = await state.get_data()
    logo_file_id = None
    if message.photo:
        logo_file_id = message.photo[-1].file_id
    elif message.text and message.text.strip() != "-":
        await message.answer("Пришлите фото или «-».")
        return

    project = await ProjectService(session).add_project(
        admin_id=message.from_user.id,
        name=data["name"],
        short_description=data["short_description"],
        table_number=data["table_number"],
        logo_file_id=logo_file_id,
    )
    await state.clear()
    await message.answer(f"Проект «{project.name}» добавлен (id={project.id}).")


@router.callback_query(F.data == "admin:import_csv")
async def admin_import_csv(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback):
        return
    await state.set_state(AdminProjectStates.waiting_csv)
    await callback.message.answer(
        "Пришлите CSV-файл или текст с колонками:\n"
        "name,short_description,table_number"
    )
    await callback.answer()


@router.message(AdminProjectStates.waiting_csv)
async def admin_csv_content(message: Message, session: AsyncSession, state: FSMContext) -> None:
    if not await _guard(message):
        return
    content = None
    if message.document:
        file = await message.bot.get_file(message.document.file_id)
        raw = await message.bot.download_file(file.file_path)
        content = raw.read().decode("utf-8-sig")
    elif message.text:
        content = message.text
    else:
        await message.answer("Пришлите CSV-файл или текст.")
        return

    try:
        count = await ProjectService(session).import_csv(
            admin_id=message.from_user.id,
            content=content,
        )
    except ValueError as exc:
        await message.answer(str(exc))
        return

    await state.clear()
    await message.answer(f"Импортировано проектов: {count}")


@router.callback_query(F.data == "admin:export")
async def admin_export(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _guard(callback):
        return
    path = await ExportService(session).export_xlsx(admin_id=callback.from_user.id)
    payload = BufferedInputFile(path.read_bytes(), filename=path.name)
    await callback.message.answer_document(document=payload, caption="Выгрузка результатов")
    await callback.answer()


@router.callback_query(F.data == "admin:reset")
async def admin_reset(callback: CallbackQuery, state: FSMContext) -> None:
    if not await _guard(callback):
        return
    await state.set_state(AdminProjectStates.confirm_reset)
    await callback.message.edit_text(
        "Сбросить ВСЕ голоса и защиту от повторного голосования?\n"
        "Операция доступна только при закрытом голосовании.",
        reply_markup=confirm_reset_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:reset_yes")
async def admin_reset_yes(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    if not await _guard(callback):
        return
    try:
        votes, guards = await ResultService(session).reset_votes(admin_id=callback.from_user.id)
    except ResetForbiddenError as exc:
        await callback.answer(str(exc), show_alert=True)
        return
    await state.clear()
    text, kb = await _render_menu(session)
    await callback.message.edit_text(
        f"Сброшено: голосов {votes}, ключей {guards}.\n\n{text}",
        reply_markup=kb,
    )
    await callback.answer()
