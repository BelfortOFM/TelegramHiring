"""
Sender service — uses one or more Telethon clients to post messages to groups.

Design goals
------------
* One call to `send_to_all_groups()` handles a full automation tick.
* Each posting account has its own default message (see message_resolver.py
  for where it's stored). Each group is assigned to exactly one account via
  `Group.account_id`, and may set its own `message_override` to send
  something different from the account's default on that one channel.
* Each group has its own minimum interval (`Group.min_interval_minutes`), so the
  scheduler can tick often while every group is served at the pace it allows.
  Groups without an explicit value fall back to the global cooldown setting.
* A skipped group is a no-op: nothing is written, so its next eligible time keeps
  moving forward from the last *real* send. Stamping the skip would push the
  deadline forward on every tick and freeze the group for good.
* Each real send attempt is recorded in send_history regardless of outcome.
* All Telegram errors are caught and stored — they never propagate up.
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import async_sessionmaker
from telethon import TelegramClient
from telethon.errors import (
    ChannelPrivateError,
    ChatWriteForbiddenError,
    FloodWaitError,
    PeerFloodError,
    SlowModeWaitError,
    UserBannedInChannelError,
    RPCError,
)

from database.models import Group
from database.repositories import GroupRepository, SendHistoryRepository, SettingsRepository
from message_resolver import get_account_default_message

logger = logging.getLogger(__name__)

# Seconds to pause between individual group sends to be a polite API citizen
INTER_SEND_DELAY = 2


class SenderService:
    """
    Wraps the Telethon clients and the DB session factory to send messages on demand.

    Parameters
    ----------
    clients : dict[str, TelegramClient]
        Posting accounts keyed by account id ("1", "2", …).
    db_factory : async_sessionmaker
        Factory used to create short-lived DB sessions per operation.
    """

    def __init__(
        self, clients: dict[str, TelegramClient], db_factory: async_sessionmaker
    ) -> None:
        self.clients = clients
        self.db_factory = db_factory

    # ── Public interface ───────────────────────────────────────────────────────

    def connected_accounts(self) -> list[str]:
        """Account keys whose Telethon client is currently connected."""
        return [key for key, client in self.clients.items() if client.is_connected()]

    async def send_to_all_groups(self) -> dict:
        """
        Send each account's configured message to its eligible active groups.

        A group is eligible when the time since its last send is at least its own
        `min_interval_minutes` (or the global cooldown when unset).

        Returns a summary dict with counts: success, failed, skipped.
        """
        summary = {"success": 0, "failed": 0, "skipped": 0, "total": 0}

        async with self.db_factory() as session:
            group_repo = GroupRepository(session)
            settings_repo = SettingsRepository(session)

            # Load the default message for every connected account (legacy
            # accounts "1"/"2" read app_settings, later ones read their own row
            # — see message_resolver.py).
            messages: dict[str, str] = {}
            for account_id in self.clients:
                text = await get_account_default_message(session, account_id)
                if text and text.strip():
                    messages[account_id] = text

            default_interval = int(
                await settings_repo.get("cooldown_minutes", str(settings.DEFAULT_COOLDOWN_MINUTES))
                or settings.DEFAULT_COOLDOWN_MINUTES
            )
            groups = await group_repo.get_active()

        summary["total"] = len(groups)

        sent_anything = False
        for group in groups:
            account_id = group.account_id or "1"
            message_text = group.message_override or messages.get(account_id)
            result, error = await self._send_one(
                group, account_id, message_text, default_interval
            )
            summary[result] += 1
            if result != "skipped":
                sent_anything = True
                await asyncio.sleep(INTER_SEND_DELAY)

        # Record last_run timestamp only when the tick actually did something.
        if sent_anything:
            async with self.db_factory() as session:
                await SettingsRepository(session).set(
                    "last_run_at", datetime.now(timezone.utc).isoformat()
                )

        logger.info(
            "send_to_all_groups finished: %d success, %d failed, %d skipped (of %d)",
            summary["success"],
            summary["failed"],
            summary["skipped"],
            summary["total"],
        )
        return summary

    async def send_to_one_group(self, group: Group, message_text: str) -> tuple[str, Optional[str]]:
        """Force-send to a single group, bypassing the interval check."""
        client = self._client_for(group.account_id or "1")
        text = group.message_override or message_text
        return await self._do_send(client, group, text)

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _client_for(self, account_id: str) -> Optional[TelegramClient]:
        return self.clients.get(account_id) or self.clients.get("1")

    def _interval_for(self, group: Group, default_interval: int) -> int:
        """Minimum minutes between two sends for this specific group."""
        return group.min_interval_minutes or default_interval

    async def _send_one(
        self,
        group: Group,
        account_id: str,
        message_text: Optional[str],
        default_interval: int,
    ) -> tuple[str, Optional[str]]:
        """Apply the per-group interval, then dispatch the actual send."""
        client = self._client_for(account_id)
        if client is None:
            return "failed", "No posting client configured for this account"

        if not message_text or not message_text.strip():
            return "failed", f"No message configured for account {account_id}"

        interval = self._interval_for(group, default_interval)

        if group.last_send_at is not None:
            last = group.last_send_at
            # Make offset-aware if necessary
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            elapsed = datetime.now(timezone.utc) - last
            if elapsed < timedelta(minutes=interval):
                remaining = int((timedelta(minutes=interval) - elapsed).total_seconds() / 60)
                reason = f"Not due yet — {remaining}min remaining (interval {interval}min)"
                logger.debug("Skipping group %r: %s", group.display_name, reason)
                # Deliberately no DB write: a skip must not move last_send_at.
                return "skipped", reason

        return await self._do_send(client, group, message_text)

    async def _do_send(
        self, client: TelegramClient, group: Group, message_text: str
    ) -> tuple[str, Optional[str]]:
        """Actually call Telethon; capture all expected error types."""
        chat_id: str | int = group.telegram_chat_id
        # Convert numeric IDs stored as strings back to int for Telethon
        if chat_id.lstrip("-").isdigit():
            chat_id = int(chat_id)

        try:
            if not client.is_connected():
                await client.connect()

            await client.send_message(chat_id, message_text)
            logger.info(
                "Sent to %r (%s) via account %s",
                group.display_name,
                group.telegram_chat_id,
                group.account_id or "1",
            )
            await self._finish(group, "success", None, message_text)
            return "success", None

        except FloodWaitError as e:
            msg = f"FloodWait: must wait {e.seconds}s"
            logger.warning("Group %r: %s", group.display_name, msg)
            await self._finish(group, "failed", msg, message_text)
            # Respect Telegram's flood wait
            await asyncio.sleep(min(e.seconds, 60))
            return "failed", msg

        except SlowModeWaitError as e:
            msg = f"SlowMode: must wait {e.seconds}s before next message"
            logger.warning("Group %r: %s", group.display_name, msg)
            await self._finish(group, "failed", msg, message_text)
            return "failed", msg

        except (ChatWriteForbiddenError, UserBannedInChannelError) as e:
            msg = f"No write permission: {type(e).__name__}"
            logger.error("Group %r: %s", group.display_name, msg)
            await self._finish(group, "failed", msg, message_text)
            return "failed", msg

        except ChannelPrivateError:
            msg = "Channel is private or posting account is not a member"
            logger.error("Group %r: %s", group.display_name, msg)
            await self._finish(group, "failed", msg, message_text)
            return "failed", msg

        except PeerFloodError:
            msg = "PeerFlood: too many messages sent recently"
            logger.error("Group %r: %s", group.display_name, msg)
            await self._finish(group, "failed", msg, message_text)
            return "failed", msg

        except RPCError as e:
            msg = f"Telegram RPC error: {e}"
            logger.error("Group %r: %s", group.display_name, msg)
            await self._finish(group, "failed", msg, message_text)
            return "failed", msg

        except Exception as e:  # noqa: BLE001
            msg = f"Unexpected error: {type(e).__name__}: {e}"
            logger.exception("Group %r: %s", group.display_name, msg)
            await self._finish(group, "failed", msg, message_text)
            return "failed", msg

    async def _finish(
        self,
        group: Group,
        result: str,
        error_message: Optional[str],
        message_text: str,
    ) -> None:
        """Record the attempt in history and update the group's last-send state."""
        preview = message_text[:200] if message_text else None
        async with self.db_factory() as session:
            await SendHistoryRepository(session).record(
                group_id=group.id,
                result=result,
                error_message=error_message,
                message_preview=preview,
            )
        async with self.db_factory() as session:
            await GroupRepository(session).update_send_result(group.id, result, error_message)
        # Keep the in-memory instance consistent for the rest of this tick
        group.last_send_at = datetime.now(timezone.utc)
        group.last_send_result = result
