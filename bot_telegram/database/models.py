"""
SQLAlchemy ORM models — compatible Python 3.9+.
"""
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Group(Base):
    """A target Telegram group / channel the posting account sends to."""

    __tablename__ = "groups"
    __table_args__ = (
        UniqueConstraint("telegram_chat_id", "account_id", name="uq_groups_chat_account"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_chat_id: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Posting account ("1" = primary, "2" = secondary) that sends to this group.
    account_id: Mapped[str] = mapped_column(String(16), default="1", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # Minimum minutes between two sends to this group. Set it above the group's
    # Telegram slow-mode delay; None falls back to the global cooldown setting.
    min_interval_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    last_send_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_send_result: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Per-channel message for this group's account. Overrides the account's
    # default message (see message_resolver.py) when set and non-empty.
    message_override: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    send_history: Mapped[List["SendHistory"]] = relationship(
        "SendHistory", back_populates="group", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Group id={self.id} name={self.display_name!r} active={self.is_active}>"


class SendHistory(Base):
    """Individual send-attempt record for a group."""

    __tablename__ = "send_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    group_id: Mapped[int] = mapped_column(Integer, ForeignKey("groups.id"), nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    message_preview: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    group: Mapped["Group"] = relationship("Group", back_populates="send_history")


class Account(Base):
    """A Telegram posting account (Telethon userbot).

    Accounts #1 (Belgram) and #2 (Belmas) are the original pair: their
    credentials stay in .env and their default message stays in app_settings
    ("message_text" / "message_text_2") for backward compatibility with the
    existing aiogram admin bot. Their rows here exist only so the panel can
    list/display them alongside accounts added later — see message_resolver.py
    for which source of truth applies to a given account id.

    Accounts #3 and up are fully DB-driven: credentials, message and status
    all live on this row, and are added through the web panel's login flow.
    """

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    api_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    api_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    session_string: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    message_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    def __repr__(self) -> str:
        return f"<Account id={self.id} label={self.label!r} status={self.status}>"


class AppSetting(Base):
    """Key/value store for runtime configuration."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
