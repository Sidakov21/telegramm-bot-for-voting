from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from app.database.models import Project, VoterRole


def main_menu_kb(is_admin: bool = False) -> ReplyKeyboardMarkup:
    buttons = [
        [KeyboardButton(text="🗳 Голосовать")],
        [KeyboardButton(text="📊 Мой голос / Отмена")],
    ]
    if is_admin:
        buttons.append([KeyboardButton(text="⚙️ Админ-меню")])

    return ReplyKeyboardMarkup(
        keyboard=buttons,
        resize_keyboard=True,
        input_field_placeholder="Выберите действие...",
    )


def voter_roles_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=role.label,
                    callback_data=f"role:{role.value}",
                )
            ]
            for role in VoterRole
        ]
    )


def projects_kb(
    projects: list[Project],
    *,
    voter_role: VoterRole,
    page: int,
    total_pages: int,
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=p.name if len(p.name) <= 64 else f"{p.name[:61]}...",
                callback_data=f"proj:{voter_role.value}:{p.id}",
            )
        ]
        for p in projects
    ]
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(
            InlineKeyboardButton(
                text="« Назад",
                callback_data=f"page:{voter_role.value}:{page - 1}",
            )
        )
    if page < total_pages - 1:
        nav.append(
            InlineKeyboardButton(
                text="Вперёд »",
                callback_data=f"page:{voter_role.value}:{page + 1}",
            )
        )
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="К выбору роли", callback_data="back:roles")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_vote_kb(voter_role: VoterRole, project_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Подтвердить",
                    callback_data=f"confirm:{voter_role.value}:{project_id}",
                )
            ],
            [
                InlineKeyboardButton(
                    text="Отмена",
                    callback_data=f"page:{voter_role.value}:0",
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
