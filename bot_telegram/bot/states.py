"""
All FSM (Finite State Machine) state groups used by the bot handlers.
"""
from aiogram.fsm.state import State, StatesGroup


class AddGroupStates(StatesGroup):
    waiting_account = State()
    waiting_chat_id = State()
    waiting_display_name = State()
    waiting_notes = State()


class SetFrequencyStates(StatesGroup):
    # Type is chosen via inline keyboard — no text input needed
    waiting_value = State()       # integer: X minutes or X hours
    waiting_daily_time = State()  # "HH:MM" string


class SetMessageStates(StatesGroup):
    waiting_text = State()
