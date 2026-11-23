"""
Group management handlers.

Covers: list, add (FSM), detail, toggle active, remove with confirmation.
"""
import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.keyboards.menus import (
    account_choice_kb,
    back_to_main_kb,
    cancel_kb,
    confirm_remove_kb,
    group_detail_kb,
    groups_list_kb,
    main_menu_kb,
)
from bot.states import AddGroupStates
from config.settings import settings
from database.repositories import GroupRepository

logger = logging.getLogger(__name__)
router = Router(name="groups")


# ── Group list ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "groups_list")
async def cb_groups_list(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
) -> None:
    async with db_factory() as session:
        groups = await GroupRepository(session).get_all()

    if not groups:
        await callback.message.edit_text(
            "📋 <b>No groups configured yet.</b>\n\nUse ➕ Add Group to get started.",
            reply_markup=back_to_main_kb(),
            parse_mode="HTML",
        )
    else:
        lines = [f"📋 <b>Groups ({len(groups)} total)</b>\n"]
        for g in groups:
            icon = "✅" if g.is_active else "❌"
            acc = f" [A{g.account_id or '1'}]"
            lines.append(
                f"{icon} <b>{g.display_name}</b>{acc}  <code>{g.telegram_chat_id}</code>"
            )
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=groups_list_kb(groups),
            parse_mode="HTML",
        )
    await callback.answer()


# ── Group detail ───────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("group_detail:"))
async def cb_group_detail(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
) -> None:
    group_id = int(callback.data.split(":")[1])

    async with db_factory() as session:
        group = await GroupRepository(session).get_by_id(group_id)

    if group is None:
        await callback.answer("Group not found.", show_alert=True)
        return

    result_icon = {
        "success": "✅",
        "failed": "❌",
        "skipped": "⏭",
        None: "—",
    }.get(group.last_send_result, "?")

    last_send = (
        group.last_send_at.strftime("%Y-%m-%d %H:%M UTC") if group.last_send_at else "Never"
    )

    text = (
        f"<b>{group.display_name}</b>\n"
        f"Chat ID: <code>{group.telegram_chat_id}</code>\n"
        f"Account: #{group.account_id or '1'}\n"
        f"Status: {'Active ✅' if group.is_active else 'Inactive ❌'}\n"
        f"Last send: {last_send}\n"
        f"Last result: {result_icon} {group.last_send_result or '—'}\n"
    )
    if group.last_error:
        text += f"Last error: <i>{group.last_error[:120]}</i>\n"
    if group.notes:
        text += f"Notes: {group.notes}\n"

    await callback.message.edit_text(
        text,
        reply_markup=group_detail_kb(group.id, group.is_active),
        parse_mode="HTML",
    )
    await callback.answer()


# ── Toggle active ──────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("group_toggle:"))
async def cb_group_toggle(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
) -> None:
    group_id = int(callback.data.split(":")[1])

    async with db_factory() as session:
        group = await GroupRepository(session).toggle_active(group_id)

    if group is None:
        await callback.answer("Group not found.", show_alert=True)
        return

    status = "activated ✅" if group.is_active else "deactivated ❌"
    await callback.answer(f"{group.display_name} {status}", show_alert=False)

    # Refresh the detail view
    await cb_group_detail(callback, db_factory)


# ── Change group account ───────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("group_set_account:"))
async def cb_group_set_account(callback: CallbackQuery) -> None:
    group_id = callback.data.split(":")[1]
    await callback.message.edit_text(
        "🔄 <b>Change Account</b>\n\nChoose which posting account sends to this group:",
        reply_markup=account_choice_kb(f"group_account_set:{group_id}", back_data=f"group_detail:{group_id}"),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("group_account_set:"))
async def cb_group_account_set(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
) -> None:
    _, group_id, account_id = callback.data.split(":")

    async with db_factory() as session:
        group = await GroupRepository(session).set_account(int(group_id), account_id)

    if group is None:
        await callback.answer("Group not found.", show_alert=True)
        return

    await callback.answer(f"Now using account #{account_id}", show_alert=False)
    await cb_group_detail(callback, db_factory)


# ── Remove group ───────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("group_remove_confirm:"))
async def cb_group_remove_confirm(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
) -> None:
    group_id = int(callback.data.split(":")[1])

    async with db_factory() as session:
        group = await GroupRepository(session).get_by_id(group_id)

    if group is None:
        await callback.answer("Group not found.", show_alert=True)
        return

    await callback.message.edit_text(
        f"⚠️ Are you sure you want to <b>permanently remove</b> group:\n"
        f"<b>{group.display_name}</b> (<code>{group.telegram_chat_id}</code>)\n\n"
        f"All send history for this group will also be deleted.",
        reply_markup=confirm_remove_kb(group_id),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("group_remove_do:"))
async def cb_group_remove_do(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
) -> None:
    group_id = int(callback.data.split(":")[1])

    async with db_factory() as session:
        repo = GroupRepository(session)
        group = await repo.get_by_id(group_id)
        name = group.display_name if group else "Unknown"
        removed = await repo.remove(group_id)

    if not removed:
        await callback.answer("Group not found.", show_alert=True)
        return

    await callback.answer(f"Group '{name}' removed.", show_alert=False)
    await callback.message.edit_text(
        f"🗑 Group <b>{name}</b> has been removed.",
        reply_markup=back_to_main_kb(),
        parse_mode="HTML",
    )


# ── Add group (FSM) ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "group_add")
async def cb_group_add(callback: CallbackQuery, state: FSMContext) -> None:
    if len(settings.posting_accounts) > 1:
        await state.set_state(AddGroupStates.waiting_account)
        await callback.message.edit_text(
            "➕ <b>Add Group — Account</b>\n\n"
            "Which posting account should send to this group?",
            reply_markup=account_choice_kb("group_add_account"),
            parse_mode="HTML",
        )
    else:
        await state.update_data(account_id="1")
        await _ask_chat_id(callback, state)
    await callback.answer()


@router.callback_query(AddGroupStates.waiting_account, F.data.startswith("group_add_account:"))
async def cb_group_add_account(callback: CallbackQuery, state: FSMContext) -> None:
    account_id = callback.data.split(":")[1]
    await state.update_data(account_id=account_id)
    await _ask_chat_id(callback, state)


async def _ask_chat_id(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AddGroupStates.waiting_chat_id)
    await callback.message.edit_text(
        "➕ <b>Add Group — Chat ID</b>\n\n"
        "Send the Telegram <b>chat ID</b> or <b>username</b>.\n\n"
        "Examples:\n"
        "• <code>@mychannel</code>\n"
        "• <code>-1001234567890</code>",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )


@router.message(AddGroupStates.waiting_chat_id)
async def fsm_add_group_chat_id(message: Message, state: FSMContext) -> None:
    raw = message.text.strip() if message.text else ""
    if not raw:
        await message.answer("Please send a valid chat ID or username.")
        return

    await state.update_data(telegram_chat_id=raw)
    await state.set_state(AddGroupStates.waiting_display_name)
    await message.answer(
        "➕ <b>Add Group — Display name</b>\n\nSend a <b>display name</b> for this group:",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )


@router.message(AddGroupStates.waiting_display_name)
async def fsm_add_group_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip() if message.text else ""
    if not name:
        await message.answer("Please send a non-empty display name.")
        return

    await state.update_data(display_name=name)
    await state.set_state(AddGroupStates.waiting_notes)
    await message.answer(
        "➕ <b>Add Group — Notes</b>\n\n"
        "Optional notes (type <code>skip</code> to leave blank):",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )


@router.message(AddGroupStates.waiting_notes)
async def fsm_add_group_notes(
    message: Message,
    state: FSMContext,
    db_factory: async_sessionmaker,
) -> None:
    notes_raw = message.text.strip() if message.text else "skip"
    notes = None if notes_raw.lower() == "skip" else notes_raw

    data = await state.get_data()
    await state.clear()

    telegram_chat_id: str = data["telegram_chat_id"]
    display_name: str = data["display_name"]
    account_id: str = data.get("account_id", "1")

    async with db_factory() as session:
        repo = GroupRepository(session)
        existing = await repo.get_by_chat_id(telegram_chat_id, account_id)
        if existing:
            await message.answer(
                f"⚠️ Group <code>{telegram_chat_id}</code> is already registered as "
                f"<b>{existing.display_name}</b>.",
                reply_markup=main_menu_kb(),
                parse_mode="HTML",
            )
            return
        group = await repo.add(telegram_chat_id, display_name, notes, account_id)

    await message.answer(
        f"✅ <b>Group added!</b>\n\n"
        f"Name: <b>{group.display_name}</b>\n"
        f"Chat ID: <code>{group.telegram_chat_id}</code>\n"
        f"Account: #{group.account_id}\n"
        f"Status: Active ✅",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )
