from aiogram.fsm.state import State, StatesGroup


class VotingStates(StatesGroup):
    choosing_nomination = State()
    choosing_project = State()
    confirming = State()


class AdminProjectStates(StatesGroup):
    waiting_name = State()
    waiting_description = State()
    waiting_table = State()
    waiting_logo = State()
    waiting_csv = State()
    confirm_reset = State()
