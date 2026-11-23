"""
Resolves which message a posting account sends by default.

Accounts "1" and "2" are the original pair: their default message lives in
app_settings ("message_text" / "message_text_2") because the pre-existing
aiogram admin bot (bot/handlers/automation.py) reads and writes those exact
keys. Changing that would break the admin bot's own menus.

Accounts added later through the web panel (id >= 3) are fully self-contained
rows in the accounts table, so their default message lives on Account.message_text
directly.

Either way, a Group.message_override — when set — wins over the account's
default. Callers that already have the group loaded apply that themselves;
this module only resolves the *account* default.
"""
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from database.repositories import AccountRepository, SettingsRepository

LEGACY_ACCOUNT_IDS = {"1", "2"}


def _legacy_key(account_id: str) -> str:
    return "message_text" if account_id == "1" else f"message_text_{account_id}"


async def get_account_default_message(session: AsyncSession, account_id: str) -> Optional[str]:
    if account_id in LEGACY_ACCOUNT_IDS:
        return await SettingsRepository(session).get(_legacy_key(account_id))
    account = await AccountRepository(session).get_by_id(int(account_id))
    return account.message_text if account else None


async def set_account_default_message(session: AsyncSession, account_id: str, text: str) -> None:
    if account_id in LEGACY_ACCOUNT_IDS:
        await SettingsRepository(session).set(_legacy_key(account_id), text)
    else:
        await AccountRepository(session).set_message(int(account_id), text)
