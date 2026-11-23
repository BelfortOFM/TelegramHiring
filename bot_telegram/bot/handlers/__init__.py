"""
Register all routers with the dispatcher.

Import order matters for handler precedence — more specific routers first.
"""
from aiogram import Dispatcher

from bot.handlers.groups import router as groups_router
from bot.handlers.automation import router as automation_router
from bot.handlers.stats import router as stats_router
from bot.handlers.common import router as common_router


def register_all_handlers(dp: Dispatcher) -> None:
    dp.include_router(groups_router)
    dp.include_router(automation_router)
    dp.include_router(stats_router)
    dp.include_router(common_router)
