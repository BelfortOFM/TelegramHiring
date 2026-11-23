"""
All inline keyboard factories used in bot responses.

Every function returns an InlineKeyboardMarkup so handlers stay clean.
"""
from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from config.settings import settings
from database.models import Group


# ── Main menu ──────────────────────────────────────────────────────────────────

def main_menu_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="📋 Group List",       callback_data="groups_list")
    b.button(text="➕ Add Group",         callback_data="group_add")
    b.button(text="▶️ Start Automation",  callback_data="automation_start")
    b.button(text="⏹ Stop Automation",   callback_data="automation_stop")
    b.button(text="⚙️ Set Frequency",     callback_data="set_frequency")
    b.button(text="✉️ Set Message",       callback_data="set_message")
    b.button(text="📊 Statistics",        callback_data="stats")
    b.button(text="🚀 Force Send Now",    callback_data="force_send")
    b.button(text="ℹ️ System Status",     callback_data="system_status")
    b.adjust(2, 2, 2, 2, 1)
    return b.as_markup()


# ── Group list ─────────────────────────────────────────────────────────────────

def groups_list_kb(groups: list[Group]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for g in groups:
        icon = "✅" if g.is_active else "❌"
        b.button(text=f"{icon} {g.display_name}", callback_data=f"group_detail:{g.id}")
    b.button(text="🔙 Back", callback_data="main_menu")
    b.adjust(1)
    return b.as_markup()


def group_detail_kb(group_id: int, is_active: bool) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    toggle_text = "❌ Deactivate" if is_active else "✅ Activate"
    b.button(text=toggle_text,          callback_data=f"group_toggle:{group_id}")
    b.button(text="🔄 Change Account",   callback_data=f"group_set_account:{group_id}")
    b.button(text="🗑 Remove Group",     callback_data=f"group_remove_confirm:{group_id}")
    b.button(text="🔙 Back to List",     callback_data="groups_list")
    b.adjust(2, 1, 1)
    return b.as_markup()


def confirm_remove_kb(group_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="⚠️ Yes, remove",  callback_data=f"group_remove_do:{group_id}")
    b.button(text="❌ Cancel",        callback_data=f"group_detail:{group_id}")
    b.adjust(2)
    return b.as_markup()


# ── Account selection ──────────────────────────────────────────────────────────

def account_choice_kb(prefix: str, back_data: str = "main_menu") -> InlineKeyboardMarkup:
    """
    Inline keyboard listing the configured posting accounts.

    callback_data emitted: f"{prefix}:{account_id}" (e.g. "group_add_account:1").
    """
    b = InlineKeyboardBuilder()
    for acc in settings.posting_accounts:
        label = "🟢 Account #1 (primary)" if acc == "1" else f"🟢 Account #{acc}"
        b.button(text=label, callback_data=f"{prefix}:{acc}")
    b.button(text="❌ Cancel", callback_data=back_data)
    b.adjust(1)
    return b.as_markup()


# ── Frequency setup ────────────────────────────────────────────────────────────

def frequency_type_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="⏱ Every X minutes", callback_data="freq_type:minutes")
    b.button(text="🕐 Every X hours",   callback_data="freq_type:hours")
    b.button(text="📅 Daily at HH:MM",  callback_data="freq_type:daily")
    b.button(text="❌ Cancel",          callback_data="main_menu")
    b.adjust(1)
    return b.as_markup()


# ── Generic helpers ────────────────────────────────────────────────────────────

def cancel_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="❌ Cancel", callback_data="main_menu")
    return b.as_markup()


def back_to_main_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text="🔙 Main Menu", callback_data="main_menu")
    return b.as_markup()
