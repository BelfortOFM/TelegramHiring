"""
Admin-only access middleware.

Any update (message or callback) not originating from ADMIN_CHAT_ID is silently
dropped. This is the sole security gate — keep it on every router.
"""
import logging
from typing import Any, Awaitable, Callable, Optional

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

from config.settings import settings

logger = logging.getLogger(__name__)


class AdminOnlyMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user_id: Optional[int] = None

        if isinstance(event, Update):
            if event.message:
                user_id = event.message.from_user.id if event.message.from_user else None
            elif event.callback_query:
                user_id = (
                    event.callback_query.from_user.id
                    if event.callback_query.from_user
                    else None
                )

        if user_id != settings.ADMIN_CHAT_ID:
            logger.warning("Blocked non-admin update from user_id=%s", user_id)
            return  # drop the event

        return await handler(event, data)
