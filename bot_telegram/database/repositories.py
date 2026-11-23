"""
Repository layer — all database access goes through these classes.

Each repository is instantiated with an AsyncSession and is single-use per
request / scheduler tick. This keeps transactions short-lived.
"""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Account, AppSetting, Group, SendHistory


# ── Helpers ────────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── Group repository ───────────────────────────────────────────────────────────

class GroupRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(
        self,
        telegram_chat_id: str,
        display_name: str,
        notes: Optional[str] = None,
        account_id: str = "1",
    ) -> Group:
        group = Group(
            telegram_chat_id=telegram_chat_id,
            display_name=display_name,
            notes=notes,
            account_id=account_id,
        )
        self.session.add(group)
        await self.session.commit()
        await self.session.refresh(group)
        return group

    async def get_by_id(self, group_id: int) -> Optional[Group]:
        result = await self.session.execute(select(Group).where(Group.id == group_id))
        return result.scalar_one_or_none()

    async def get_by_chat_id(
        self, telegram_chat_id: str, account_id: Optional[str] = None
    ) -> Optional[Group]:
        stmt = select(Group).where(Group.telegram_chat_id == telegram_chat_id)
        if account_id is not None:
            stmt = stmt.where(Group.account_id == account_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def get_all(self) -> list[Group]:
        result = await self.session.execute(select(Group).order_by(Group.created_at))
        return list(result.scalars().all())

    async def get_active(self) -> list[Group]:
        result = await self.session.execute(
            select(Group).where(Group.is_active.is_(True)).order_by(Group.created_at)
        )
        return list(result.scalars().all())

    async def remove(self, group_id: int) -> bool:
        group = await self.get_by_id(group_id)
        if group is None:
            return False
        await self.session.delete(group)
        await self.session.commit()
        return True

    async def toggle_active(self, group_id: int) -> Optional[Group]:
        group = await self.get_by_id(group_id)
        if group is None:
            return None
        group.is_active = not group.is_active
        group.updated_at = _now()
        await self.session.commit()
        await self.session.refresh(group)
        return group

    async def set_account(self, group_id: int, account_id: str) -> Optional[Group]:
        group = await self.get_by_id(group_id)
        if group is None:
            return None
        group.account_id = account_id
        group.updated_at = _now()
        await self.session.commit()
        await self.session.refresh(group)
        return group

    async def set_message_override(self, group_id: int, text: Optional[str]) -> Optional[Group]:
        group = await self.get_by_id(group_id)
        if group is None:
            return None
        group.message_override = text.strip() if text and text.strip() else None
        group.updated_at = _now()
        await self.session.commit()
        await self.session.refresh(group)
        return group

    async def get_by_account(self, account_id: str) -> list[Group]:
        result = await self.session.execute(
            select(Group).where(Group.account_id == account_id).order_by(Group.created_at)
        )
        return list(result.scalars().all())

    async def update_send_result(
        self,
        group_id: int,
        result: str,
        error: Optional[str] = None,
    ) -> None:
        await self.session.execute(
            update(Group)
            .where(Group.id == group_id)
            .values(
                last_send_at=_now(),
                last_send_result=result,
                last_error=error,
                updated_at=_now(),
            )
        )
        await self.session.commit()

    async def count_all(self) -> int:
        result = await self.session.execute(select(func.count()).select_from(Group))
        return result.scalar() or 0

    async def count_active(self) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Group).where(Group.is_active.is_(True))
        )
        return result.scalar() or 0


# ── Send history repository ────────────────────────────────────────────────────

class SendHistoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record(
        self,
        group_id: int,
        result: str,
        error_message: Optional[str] = None,
        message_preview: Optional[str] = None,
    ) -> None:
        entry = SendHistory(
            group_id=group_id,
            result=result,
            error_message=error_message,
            message_preview=message_preview,
        )
        self.session.add(entry)
        await self.session.commit()

    async def count_by_result(self, result: str) -> int:
        r = await self.session.execute(
            select(func.count())
            .select_from(SendHistory)
            .where(SendHistory.result == result)
        )
        return r.scalar() or 0

    async def last_n(self, n: int = 20) -> list[SendHistory]:
        result = await self.session.execute(
            select(SendHistory).order_by(SendHistory.sent_at.desc()).limit(n)
        )
        return list(result.scalars().all())


# ── Account repository ──────────────────────────────────────────────────────────

class AccountRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_all(self) -> list[Account]:
        result = await self.session.execute(select(Account).order_by(Account.id))
        return list(result.scalars().all())

    async def get_by_id(self, account_id: int) -> Optional[Account]:
        result = await self.session.execute(select(Account).where(Account.id == account_id))
        return result.scalar_one_or_none()

    async def create(
        self,
        label: str,
        username: Optional[str],
        phone: Optional[str],
        api_id: int,
        api_hash: str,
        session_string: str,
    ) -> Account:
        account = Account(
            label=label,
            username=username,
            phone=phone,
            api_id=api_id,
            api_hash=api_hash,
            session_string=session_string,
            status="active",
        )
        self.session.add(account)
        await self.session.commit()
        await self.session.refresh(account)
        return account

    async def set_message(self, account_id: int, text: str) -> None:
        await self.session.execute(
            update(Account)
            .where(Account.id == account_id)
            .values(message_text=text, updated_at=_now())
        )
        await self.session.commit()

    async def set_status(self, account_id: int, status: str) -> None:
        await self.session.execute(
            update(Account)
            .where(Account.id == account_id)
            .values(status=status, updated_at=_now())
        )
        await self.session.commit()


# ── Settings repository ────────────────────────────────────────────────────────

class SettingsRepository:
    """
    Key/value store backed by the app_settings table.

    Known keys
    ----------
    automation_enabled  : "true" | "false"
    frequency_type      : "minutes" | "hours" | "daily"
    frequency_value     : str(int)   — X for minutes/hours
    daily_time          : "HH:MM"    — for daily mode
    message_text        : the message body to send
    cooldown_minutes    : str(int)
    last_run_at         : ISO 8601 timestamp
    next_run_at         : ISO 8601 timestamp (informational, set by scheduler)
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        result = await self.session.execute(
            select(AppSetting).where(AppSetting.key == key)
        )
        row = result.scalar_one_or_none()
        return row.value if row else default

    async def set(self, key: str, value: str) -> None:
        result = await self.session.execute(
            select(AppSetting).where(AppSetting.key == key)
        )
        row = result.scalar_one_or_none()
        if row:
            row.value = value
            row.updated_at = _now()
        else:
            self.session.add(AppSetting(key=key, value=value))
        await self.session.commit()

    async def get_all(self) -> dict[str, str]:
        result = await self.session.execute(select(AppSetting))
        return {row.key: row.value for row in result.scalars().all() if row.value is not None}
