from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.database.models import Nomination, Project


def nominations_kb(nominations: list[Nomination]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=n.name, callback_data=f"nom:{n.id}")]
        for n in nominations
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def projects_kb(
    projects: list[Project],
    *,
    nomination_id: int,
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{p.table_number}. {p.name}" if p.table_number else p.name,
                callback_data=f"proj:{nomination_id}:{p.id}",
            )
        ]
        for p in projects
    ]
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(text="« Назад", callback_data=f"page:{nomination_id}:{page - 1}")
        )
    if page < total_pages - 1:
        nav.append(
            InlineKeyboardButton(text="Вперёд »", callback_data=f"page:{nomination_id}:{page + 1}")
        )
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="К номинациям", callback_data="back:noms")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_vote_kb(nomination_id: int, project_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Подтвердить",
                    callback_data=f"confirm:{nomination_id}:{project_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Отмена",
                    callback_data=f"page:{nomination_id}:0",
                )
            ],
        ]
    )


def public_results_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Результаты", callback_data="public:results")]
        ]
    )


def admin_menu_kb(*, public_enabled: bool, status: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Статус голосования", callback_data="admin:status")],
            [
                InlineKeyboardButton(text="Открыть", callback_data="admin:open"),
                InlineKeyboardButton(text="Закрыть", callback_data="admin:close"),
            ],
            [InlineKeyboardButton(text="Завершить (finished)", callback_data="admin:finish")],
            [InlineKeyboardButton(text="Проекты", callback_data="admin:projects")],
            [InlineKeyboardButton(text="Добавить проект", callback_data="admin:add_project")],
            [InlineKeyboardButton(text="Импорт CSV", callback_data="admin:import_csv")],
            [InlineKeyboardButton(text="Статистика", callback_data="admin:stats")],
            [
                InlineKeyboardButton(
                    text=("Публичные результаты: вкл" if public_enabled else "Публичные результаты: выкл"),
                    callback_data="admin:toggle_public",
                )
            ],
            [InlineKeyboardButton(text="Выгрузка Excel", callback_data="admin:export")],
            [InlineKeyboardButton(text="Сброс голосов", callback_data="admin:reset")],
            [InlineKeyboardButton(text=f"Сейчас: {status}", callback_data="admin:status")],
        ]
    )


def projects_admin_kb(projects: list[Project]) -> InlineKeyboardMarkup:
    rows = []
    for p in projects:
        mark = "" if p.is_active else " [архив]"
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{p.id}. {p.name}{mark}",
                    callback_data=f"admin:proj:{p.id}",
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="« В меню", callback_data="admin:menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def project_actions_kb(project_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Удалить / архивировать",
                    callback_data=f"admin:del:{project_id}",
                )
            ],
            [InlineKeyboardButton(text="« К проектам", callback_data="admin:projects")],
        ]
    )


def confirm_reset_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Да, сбросить все голоса", callback_data="admin:reset_yes")],
            [InlineKeyboardButton(text="Отмена", callback_data="admin:menu")],
        ]
    )
