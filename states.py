from aiogram.fsm.state import State, StatesGroup


class ModeratorRegistration(StatesGroup):
    name = State()
    email = State()
    login = State()
    reason = State()
