"""
Common handlers: /start, main menu callback, fallback.
"""
import logging

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards.menus import main_menu_kb

logger = logging.getLogger(__name__)
router = Router(name="common")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "👋 <b>ChatterShiring Admin</b>\n\nChoose an action:",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )


@router.callback_query(F.data == "main_menu")
async def cb_main_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "👋 <b>ChatterShiring Admin</b>\n\nChoose an action:",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# ── Catch-all: unknown text while not in a state ───────────────────────────────

@router.message()
async def fallback(message: Message) -> None:
    await message.answer(
        "Use /start to open the menu.",
        reply_markup=main_menu_kb(),
    )
