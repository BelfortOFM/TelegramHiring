"""
Automation control handlers.

Covers: start/stop automation, configure frequency, set message text,
force-send, system status.
"""
import logging
from datetime import datetime, timezone
from typing import Optional

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.keyboards.menus import (
    account_choice_kb,
    back_to_main_kb,
    cancel_kb,
    frequency_type_kb,
    main_menu_kb,
)
from bot.states import SetFrequencyStates, SetMessageStates
from config.settings import settings
from database.repositories import GroupRepository, SettingsRepository
from scheduler.jobs import SchedulerManager
from sender.service import SenderService

logger = logging.getLogger(__name__)
router = Router(name="automation")


# ── Start automation ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "automation_start")
async def cb_automation_start(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
    scheduler_manager: SchedulerManager,
) -> None:
    async with db_factory() as session:
        sr = SettingsRepository(session)
        freq_type = await sr.get("frequency_type")
        freq_value = await sr.get("frequency_value")
        daily_time = await sr.get("daily_time")
        message_text = await sr.get("message_text")
        message_text_2 = await sr.get("message_text_2")

    if not ((message_text and message_text.strip()) or (message_text_2 and message_text_2.strip())):
        await callback.answer(
            "Set a message first (✉️ Set Message).", show_alert=True
        )
        return

    if not freq_type:
        await callback.answer(
            "Configure a frequency first (⚙️ Set Frequency).", show_alert=True
        )
        return

    value = daily_time if freq_type == "daily" else freq_value
    description = scheduler_manager.schedule(freq_type, value)

    # Persist state so it survives restart
    async with db_factory() as session:
        sr = SettingsRepository(session)
        await sr.set("automation_enabled", "true")
        next_run = scheduler_manager.next_run_time()
        if next_run:
            await sr.set("next_run_at", next_run.isoformat())

    await callback.message.edit_text(
        f"▶️ <b>Automation started</b>\n\n"
        f"Schedule: {description}\n"
        f"Next run: {_fmt_dt(scheduler_manager.next_run_time())}",
        reply_markup=back_to_main_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# ── Stop automation ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "automation_stop")
async def cb_automation_stop(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
    scheduler_manager: SchedulerManager,
) -> None:
    scheduler_manager.stop_job()

    async with db_factory() as session:
        await SettingsRepository(session).set("automation_enabled", "false")

    await callback.message.edit_text(
        "⏹ <b>Automation stopped.</b>\n\nThe bot is still online; no more automatic sends.",
        reply_markup=back_to_main_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


# ── Set frequency (step 1 — choose type via keyboard) ─────────────────────────

@router.callback_query(F.data == "set_frequency")
async def cb_set_frequency(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text(
        "⚙️ <b>Set Frequency</b>\n\nChoose the send interval type:",
        reply_markup=frequency_type_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data.startswith("freq_type:"))
async def cb_freq_type(callback: CallbackQuery, state: FSMContext) -> None:
    freq_type = callback.data.split(":")[1]
    await state.update_data(freq_type=freq_type)

    if freq_type == "daily":
        await state.set_state(SetFrequencyStates.waiting_daily_time)
        await callback.message.edit_text(
            "📅 <b>Daily time</b>\n\nEnter the time in <code>HH:MM</code> format (UTC).\n\n"
            "Example: <code>09:00</code>",
            reply_markup=cancel_kb(),
            parse_mode="HTML",
        )
    else:
        unit = "minutes" if freq_type == "minutes" else "hours"
        await state.set_state(SetFrequencyStates.waiting_value)
        await callback.message.edit_text(
            f"⏱ <b>Interval</b>\n\nEnter the number of <b>{unit}</b> between sends.\n\n"
            f"Minimum: {'5' if unit == 'minutes' else '1'}",
            reply_markup=cancel_kb(),
            parse_mode="HTML",
        )
    await callback.answer()


@router.message(SetFrequencyStates.waiting_value)
async def fsm_freq_value(
    message: Message,
    state: FSMContext,
    db_factory: async_sessionmaker,
    scheduler_manager: SchedulerManager,
) -> None:
    raw = message.text.strip() if message.text else ""
    if not raw.isdigit():
        await message.answer("Please enter a positive integer.")
        return

    n = int(raw)
    data = await state.get_data()
    freq_type = data["freq_type"]

    min_val = 5 if freq_type == "minutes" else 1
    if n < min_val:
        await message.answer(f"Minimum value is {min_val}.")
        return

    await state.clear()

    async with db_factory() as session:
        sr = SettingsRepository(session)
        await sr.set("frequency_type", freq_type)
        await sr.set("frequency_value", str(n))
        is_running = await sr.get("automation_enabled") == "true"

    # If automation was already running, reschedule immediately
    if is_running:
        description = scheduler_manager.schedule(freq_type, str(n))
        async with db_factory() as session:
            sr = SettingsRepository(session)
            nrt = scheduler_manager.next_run_time()
            if nrt:
                await sr.set("next_run_at", nrt.isoformat())
        reply = (
            f"✅ Frequency updated and rescheduled: {description}\n"
            f"Next run: {_fmt_dt(scheduler_manager.next_run_time())}"
        )
    else:
        unit = "minutes" if freq_type == "minutes" else "hours"
        reply = f"✅ Frequency saved: every {n} {unit}. Start automation to activate."

    await message.answer(reply, reply_markup=main_menu_kb())


@router.message(SetFrequencyStates.waiting_daily_time)
async def fsm_daily_time(
    message: Message,
    state: FSMContext,
    db_factory: async_sessionmaker,
    scheduler_manager: SchedulerManager,
) -> None:
    raw = message.text.strip() if message.text else ""
    parts = raw.split(":")
    if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
        await message.answer("Format must be HH:MM (e.g. 09:30). Try again.")
        return

    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        await message.answer("Invalid time. Hour 00-23, minute 00-59.")
        return

    await state.clear()

    async with db_factory() as session:
        sr = SettingsRepository(session)
        await sr.set("frequency_type", "daily")
        await sr.set("daily_time", raw)
        is_running = await sr.get("automation_enabled") == "true"

    if is_running:
        description = scheduler_manager.schedule("daily", raw)
        async with db_factory() as session:
            sr = SettingsRepository(session)
            nrt = scheduler_manager.next_run_time()
            if nrt:
                await sr.set("next_run_at", nrt.isoformat())
        reply = (
            f"✅ Frequency updated and rescheduled: {description}\n"
            f"Next run: {_fmt_dt(scheduler_manager.next_run_time())}"
        )
    else:
        reply = f"✅ Frequency saved: daily at {raw} UTC. Start automation to activate."

    await message.answer(reply, reply_markup=main_menu_kb())


# ── Set message text ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "set_message")
async def cb_set_message(
    callback: CallbackQuery,
    state: FSMContext,
    db_factory: async_sessionmaker,
) -> None:
    if len(settings.posting_accounts) > 1:
        await callback.message.edit_text(
            "✉️ <b>Set Message</b>\n\nChoose which account's message to edit:",
            reply_markup=account_choice_kb("setmsg_account"),
            parse_mode="HTML",
        )
    else:
        await state.update_data(message_key="message_text")
        await _prompt_message_text(callback, state, db_factory, "message_text")
    await callback.answer()


@router.callback_query(F.data.startswith("setmsg_account:"))
async def cb_setmsg_account(
    callback: CallbackQuery,
    state: FSMContext,
    db_factory: async_sessionmaker,
) -> None:
    account_id = callback.data.split(":")[1]
    message_key = settings.message_key_for(account_id)
    await state.update_data(message_key=message_key)
    await _prompt_message_text(callback, state, db_factory, message_key)


async def _prompt_message_text(
    callback: CallbackQuery,
    state: FSMContext,
    db_factory: async_sessionmaker,
    message_key: str,
) -> None:
    async with db_factory() as session:
        current = await SettingsRepository(session).get(message_key)

    preview = (current[:200] + "…") if current and len(current) > 200 else current
    label = "Account #1" if message_key == "message_text" else f"Account #{message_key.split('_')[-1]}"
    await state.set_state(SetMessageStates.waiting_text)
    await callback.message.edit_text(
        f"✉️ <b>Set Message — {label}</b>\n\n"
        f"Current message:\n<pre>{preview}</pre>\n\n"
        f"Send the <b>new message text</b> to use for this account's sends.\n"
        f"Supports plain text only (no HTML, no markdown).",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(SetMessageStates.waiting_text)
async def fsm_message_text(
    message: Message,
    state: FSMContext,
    db_factory: async_sessionmaker,
) -> None:
    text = message.text.strip() if message.text else ""
    if not text:
        await message.answer("Message cannot be empty. Try again.")
        return
    if len(text) > 4096:
        await message.answer("Message exceeds Telegram's 4096-character limit. Shorten it.")
        return

    data = await state.get_data()
    message_key = data.get("message_key", "message_text")
    await state.clear()

    async with db_factory() as session:
        await SettingsRepository(session).set(message_key, text)

    preview = (text[:100] + "…") if len(text) > 100 else text
    await message.answer(
        f"✅ <b>Message saved.</b>\n\nPreview:\n<pre>{preview}</pre>",
        reply_markup=main_menu_kb(),
        parse_mode="HTML",
    )


# ── Force send ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "force_send")
async def cb_force_send(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
    sender_service: SenderService,
) -> None:
    async with db_factory() as session:
        sr = SettingsRepository(session)
        message_text = await sr.get("message_text")
        message_text_2 = await sr.get("message_text_2")

    if not (
        (message_text and message_text.strip())
        or (message_text_2 and message_text_2.strip())
    ):
        await callback.answer("No message text configured.", show_alert=True)
        return

    await callback.message.edit_text(
        "🚀 <b>Force send in progress…</b>\n\nSending to all active groups now.",
        parse_mode="HTML",
    )
    await callback.answer()

    summary = await sender_service.send_to_all_groups()

    await callback.message.edit_text(
        f"🚀 <b>Force send complete</b>\n\n"
        f"Total groups: {summary['total']}\n"
        f"✅ Success:  {summary['success']}\n"
        f"❌ Failed:   {summary['failed']}\n"
        f"⏭ Skipped:  {summary['skipped']}",
        reply_markup=back_to_main_kb(),
        parse_mode="HTML",
    )


# ── System status ──────────────────────────────────────────────────────────────

@router.callback_query(F.data == "system_status")
async def cb_system_status(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
    scheduler_manager: SchedulerManager,
    sender_service: SenderService,
) -> None:
    async with db_factory() as session:
        sr = SettingsRepository(session)
        gr = GroupRepository(session)
        automation_enabled = await sr.get("automation_enabled", "false")
        freq_type = await sr.get("frequency_type", "—")
        freq_value = await sr.get("frequency_value", "—")
        daily_time = await sr.get("daily_time", "—")
        message_text = await sr.get("message_text")
        message_text_2 = await sr.get("message_text_2")
        last_run = await sr.get("last_run_at")
        total_groups = await gr.count_all()
        active_groups = await gr.count_active()

    job_active = scheduler_manager.is_job_running()
    next_run = scheduler_manager.next_run_time()
    connected = set(sender_service.connected_accounts())

    if freq_type == "daily":
        freq_display = f"Daily at {daily_time} UTC"
    elif freq_type in ("minutes", "hours"):
        freq_display = f"Every {freq_value} {freq_type}"
    else:
        freq_display = "Not configured"

    client_lines = [
        f"Account #{acc}:        {'🟢 Connected' if acc in connected else '🔴 Disconnected'}"
        for acc in settings.posting_accounts
    ]
    msg_1 = f"{len(message_text)} chars" if message_text else "❌ Not set"
    msg_2 = f"{len(message_text_2)} chars" if message_text_2 else "❌ Not set"

    text = (
        f"ℹ️ <b>System Status</b>\n\n"
        f"Automation:        {'▶️ Running' if job_active else '⏹ Stopped'}\n"
        f"DB automation flag: {'true' if automation_enabled == 'true' else 'false'}\n"
        + "\n".join(client_lines) + "\n\n"
        f"Schedule:          {freq_display}\n"
        f"Last run:          {last_run or '—'}\n"
        f"Next run:          {_fmt_dt(next_run)}\n\n"
        f"Groups (total):    {total_groups}\n"
        f"Groups (active):   {active_groups}\n"
        f"Message #1:        {msg_1}\n"
        f"Message #2:        {msg_2}"
    )
    await callback.message.edit_text(text, reply_markup=back_to_main_kb(), parse_mode="HTML")
    await callback.answer()


# ── Helpers ────────────────────────────────────────────────────────────────────

def _fmt_dt(dt: Optional[datetime]) -> str:
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M UTC")
