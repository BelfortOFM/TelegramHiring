"""
ChatterShiring — entry point.

Startup sequence
----------------
1. Setup logging
2. Init database (create tables)
3. Connect Telethon posting client
4. Create aiogram Bot + Dispatcher
5. Register handlers and middleware
6. Start APScheduler engine
7. Restore automation job if it was running before shutdown
8. Start aiogram long-polling
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from telethon import TelegramClient
from telethon.sessions import StringSession

from bot.handlers import register_all_handlers
from bot.middlewares.auth import AdminOnlyMiddleware
from config.settings import settings
from database.database import AsyncSessionLocal, init_db
from database.repositories import AccountRepository, SettingsRepository
from scheduler.jobs import SchedulerManager
from sender.service import SenderService
from utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


async def build_telethon_clients() -> dict[str, TelegramClient]:
    """Construct and connect the Telethon clients (one per active account).

    An account with status "warmup" or "disabled" (set from the panel) is
    skipped entirely here — it never gets a client, so the scheduler can
    never send through it, whether it's account #1/#2 (env-based) or one
    added later (DB-based).
    """
    async with AsyncSessionLocal() as session:
        db_accounts = {a.id: a for a in await AccountRepository(session).get_all()}

    def status_for(account_id: int) -> str:
        row = db_accounts.get(account_id)
        return row.status if row is not None else "active"

    account_specs: dict[str, tuple[int, str, Optional[str]]] = {}
    if status_for(1) == "active":
        account_specs["1"] = (
            settings.POSTING_API_ID,
            settings.POSTING_API_HASH,
            settings.POSTING_SESSION_STRING,
        )
    if settings.POSTING_2_API_ID and settings.POSTING_2_API_HASH and status_for(2) == "active":
        account_specs["2"] = (
            settings.POSTING_2_API_ID,
            settings.POSTING_2_API_HASH,
            settings.POSTING_2_SESSION_STRING,
        )

    clients: dict[str, TelegramClient] = {}
    for key, (api_id, api_hash, session_string) in account_specs.items():
        session = StringSession(session_string or "")
        client = TelegramClient(
            session,
            api_id,
            api_hash,
            # Use a single connection to stay within rate limits
            connection_retries=3,
        )

        try:
            # connect=True but do NOT start an interactive prompt — if the session
            # is invalid we log a warning and continue (the bot UI still works)
            await client.connect()
            if await client.is_user_authorized():
                me = await client.get_me()
                logger.info(
                    "Posting account %s connected as: %s (@%s)",
                    key,
                    me.first_name,
                    me.username,
                )
            else:
                logger.warning(
                    "Posting account %s NOT authorised — run setup_session.py to "
                    "generate a valid session string. Sends will fail until fixed.",
                    key,
                )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to connect posting account %s — continuing without it", key)

        clients[key] = client

    # Accounts #3 and up are added through the web panel: fully DB-driven,
    # credentials and all. Accounts #1/#2 are skipped here — they already
    # came from the env-based block above.
    for account in db_accounts.values():
        key = str(account.id)
        if account.id in (1, 2) or key in clients:
            continue
        if account.status != "active" or not account.session_string or not account.api_id:
            continue

        client = TelegramClient(
            StringSession(account.session_string),
            account.api_id,
            account.api_hash,
            connection_retries=3,
        )
        try:
            await client.connect()
            if await client.is_user_authorized():
                me = await client.get_me()
                logger.info(
                    "Posting account %s (%s) connected as: %s (@%s)",
                    key,
                    account.label,
                    me.first_name,
                    me.username,
                )
            else:
                logger.warning(
                    "Posting account %s (%s) NOT authorised — re-add it via the panel.",
                    key,
                    account.label,
                )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to connect posting account %s (%s)", key, account.label)

        clients[key] = client

    return clients


async def restore_automation(
    scheduler_manager: SchedulerManager,
    db_factory,
) -> None:
    """Re-schedule the send job if automation was running when the app last stopped."""
    async with db_factory() as session:
        sr = SettingsRepository(session)
        enabled = await sr.get("automation_enabled", "false")
        freq_type = await sr.get("frequency_type")
        freq_value = await sr.get("frequency_value")
        daily_time = await sr.get("daily_time")

    if enabled != "true" or not freq_type:
        return

    value = daily_time if freq_type == "daily" else freq_value
    try:
        description = scheduler_manager.schedule(freq_type, value)
        logger.info("Automation restored: %s", description)
    except Exception:  # noqa: BLE001
        logger.exception("Could not restore automation — please reconfigure via the bot")


async def main() -> None:
    setup_logging()
    logger.info("Starting ChatterShiring…")

    # ── Database ───────────────────────────────────────────────────────────────
    await init_db()
    logger.info("Database initialised")

    # ── Posting clients ────────────────────────────────────────────────────────
    telethon_clients = await build_telethon_clients()

    # ── Services ───────────────────────────────────────────────────────────────
    sender_service = SenderService(telethon_clients, AsyncSessionLocal)
    scheduler_manager = SchedulerManager(sender_service)

    # ── aiogram bot ────────────────────────────────────────────────────────────
    bot = Bot(
        token=settings.ADMIN_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # Attach admin guard to every update
    dp.update.outer_middleware(AdminOnlyMiddleware())

    # Register all route handlers
    register_all_handlers(dp)

    # ── Scheduler ──────────────────────────────────────────────────────────────
    scheduler_manager.start()
    await restore_automation(scheduler_manager, AsyncSessionLocal)

    # ── Graceful shutdown ──────────────────────────────────────────────────────
    async def on_shutdown() -> None:
        logger.info("Shutting down…")
        scheduler_manager.shutdown()
        for client in telethon_clients.values():
            await client.disconnect()
        await bot.session.close()

    dp.shutdown.register(on_shutdown)

    # ── Start polling ──────────────────────────────────────────────────────────
    logger.info("Bot is polling. Press Ctrl+C to stop.")
    await dp.start_polling(
        bot,
        # Inject shared services into every handler via keyword arguments
        db_factory=AsyncSessionLocal,
        sender_service=sender_service,
        scheduler_manager=scheduler_manager,
        allowed_updates=dp.resolve_used_update_types(),
    )


if __name__ == "__main__":
    asyncio.run(main())
