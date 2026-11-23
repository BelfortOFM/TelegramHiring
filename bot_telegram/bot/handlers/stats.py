"""
Statistics handler — full per-group breakdown and global counters.
"""
import logging
from datetime import datetime, timezone
from typing import Optional

from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.keyboards.menus import back_to_main_kb
from database.repositories import GroupRepository, SendHistoryRepository, SettingsRepository
from scheduler.jobs import SchedulerManager

logger = logging.getLogger(__name__)
router = Router(name="stats")

# Max groups to show individually before truncating
MAX_DETAIL_GROUPS = 30


@router.callback_query(F.data == "stats")
async def cb_stats(
    callback: CallbackQuery,
    db_factory: async_sessionmaker,
    scheduler_manager: SchedulerManager,
) -> None:
    async with db_factory() as session:
        gr = GroupRepository(session)
        hr = SendHistoryRepository(session)
        sr = SettingsRepository(session)

        total_groups = await gr.count_all()
        active_groups = await gr.count_active()
        total_success = await hr.count_by_result("success")
        total_failed = await hr.count_by_result("failed")
        total_skipped = await hr.count_by_result("skipped")
        last_run = await sr.get("last_run_at")
        groups = await gr.get_all()

    next_run = scheduler_manager.next_run_time()

    lines = [
        "📊 <b>Statistics</b>\n",
        f"Groups (total):   {total_groups}",
        f"Groups (active):  {active_groups}",
        f"Total success:    ✅ {total_success}",
        f"Total failed:     ❌ {total_failed}",
        f"Total skipped:    ⏭ {total_skipped}",
        f"Last run:         {last_run or '—'}",
        f"Next run:         {_fmt_dt(next_run)}",
        "",
        "<b>Per-group last result:</b>",
    ]

    shown = groups[:MAX_DETAIL_GROUPS]
    for g in shown:
        icon = {
            "success": "✅",
            "failed":  "❌",
            "skipped": "⏭",
            None:      "—",
        }.get(g.last_send_result, "?")

        last_send = g.last_send_at.strftime("%m-%d %H:%M") if g.last_send_at else "Never"
        active_flag = "●" if g.is_active else "○"

        line = f"{active_flag} {icon} <b>{g.display_name}</b>  ({last_send})"
        if g.last_error and g.last_send_result == "failed":
            line += f"\n    └ <i>{g.last_error[:80]}</i>"
        lines.append(line)

    if len(groups) > MAX_DETAIL_GROUPS:
        lines.append(f"\n… and {len(groups) - MAX_DETAIL_GROUPS} more groups.")

    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=back_to_main_kb(),
        parse_mode="HTML",
    )
    await callback.answer()


def _fmt_dt(dt: Optional[datetime]) -> str:
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M UTC")
