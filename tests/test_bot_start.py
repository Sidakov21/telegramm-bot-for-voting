from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.bot.handlers.voting import choose_project
from app.bot.handlers.start import cmd_start
from app.bot.keyboards.common import voter_roles_kb


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("is_admin", "expected_buttons"),
    [
        (False, ["🗳 Голосовать", "📊 Мой голос / Отмена"]),
        (True, ["🗳 Голосовать", "📊 Мой голос / Отмена", "⚙️ Админ-меню"]),
    ],
)
async def test_start_shows_main_keyboard(monkeypatch, is_admin, expected_buttons):
    settings = SimpleNamespace(
        event_name="ЭКСПО",
        is_admin=lambda _user_id: is_admin,
    )
    monkeypatch.setattr("app.bot.handlers.start.get_settings", lambda: settings)
    message = SimpleNamespace(
        from_user=SimpleNamespace(id=123),
        answer=AsyncMock(),
    )
    state = SimpleNamespace(clear=AsyncMock())

    await cmd_start(message, state)

    state.clear.assert_awaited_once()
    keyboard = message.answer.await_args.kwargs["reply_markup"]
    assert [row[0].text for row in keyboard.keyboard] == expected_buttons


def test_voter_role_keyboard_has_all_three_roles():
    keyboard = voter_roles_kb()
    assert [row[0].text for row in keyboard.inline_keyboard] == [
        "Эксперт",
        "Гость",
        "Онлайн-зритель",
    ]


@pytest.mark.asyncio
async def test_project_confirmation_explains_vote_can_be_cancelled(monkeypatch):
    class FakeVotingService:
        def __init__(self, _session, _hmac_secret):
            pass

        async def get_project(self, _project_id):
            return SimpleNamespace(
                name="АураЧек",
                table_number="",
                short_description="",
                logo_file_id=None,
            )

    monkeypatch.setattr(
        "app.bot.handlers.voting.get_settings",
        lambda: SimpleNamespace(hmac_secret="secret"),
    )
    monkeypatch.setattr("app.bot.handlers.voting.VotingService", FakeVotingService)
    message = SimpleNamespace(photo=None, edit_text=AsyncMock())
    callback = SimpleNamespace(
        data="proj:expert:1",
        from_user=SimpleNamespace(id=123),
        message=message,
        answer=AsyncMock(),
    )
    state = SimpleNamespace(set_state=AsyncMock(), update_data=AsyncMock())

    await choose_project(callback, None, state)

    text = message.edit_text.await_args.args[0]
    assert "можно будет отменить" in text
    assert "Изменить голос после этого будет нельзя" not in text
