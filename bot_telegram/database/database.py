"""
Database engine and session factory.

`AsyncSessionLocal` is the session factory used everywhere in the app.
`init_db()` creates all tables on first run.
"""
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from config.settings import settings
from database.models import Base
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    # For SQLite: disable check_same_thread restriction
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
)

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def init_db() -> None:
    """Create all tables if they do not exist yet, then apply migrations."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate)


def _migrate(sync_conn) -> None:
    """Lightweight, idempotent schema migrations for an existing SQLite DB."""
    from sqlalchemy import inspect, text

    inspector = inspect(sync_conn)
    if "groups" not in inspector.get_table_names():
        return

    columns = {c["name"] for c in inspector.get_columns("groups")}
    if "account_id" not in columns:
        sync_conn.execute(
            text("ALTER TABLE groups ADD COLUMN account_id VARCHAR(16) NOT NULL DEFAULT '1'")
        )

    # Detect a legacy single-column UNIQUE on telegram_chat_id (autoindex). It must
    # become a composite UNIQUE(telegram_chat_id, account_id) so the same chat can
    # be assigned to several posting accounts.
    unique_cols = sync_conn.execute(text("PRAGMA index_list('groups')")).fetchall()
    for row in unique_cols:
        seq, name, is_unique = row[0], row[1], row[2]
        if not is_unique:
            continue
        idx_cols = sync_conn.execute(text(f"PRAGMA index_info('{name}')")).fetchall()
        col_names = [c[2] for c in idx_cols]
        if col_names == ["telegram_chat_id"]:
            _rebuild_groups(sync_conn)
            break


def _rebuild_groups(sync_conn) -> None:
    """Rebuild the groups table to replace the single unique with a composite one."""
    from sqlalchemy import text

    sync_conn.execute(text("PRAGMA foreign_keys=OFF"))
    sync_conn.execute(
        text(
            """
            CREATE TABLE groups_new (
                id INTEGER NOT NULL,
                telegram_chat_id VARCHAR(64) NOT NULL,
                display_name VARCHAR(255) NOT NULL,
                is_active BOOLEAN NOT NULL,
                min_interval_minutes INTEGER,
                last_send_at DATETIME,
                last_send_result VARCHAR(16),
                last_error TEXT,
                notes TEXT,
                account_id VARCHAR(16) NOT NULL DEFAULT '1',
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                PRIMARY KEY (id),
                UNIQUE (telegram_chat_id, account_id)
            )
            """
        )
    )
    sync_conn.execute(
        text(
            """
            INSERT INTO groups_new (
                id, telegram_chat_id, display_name, is_active, min_interval_minutes,
                last_send_at, last_send_result, last_error, notes, account_id,
                created_at, updated_at
            )
            SELECT
                id, telegram_chat_id, display_name, is_active, min_interval_minutes,
                last_send_at, last_send_result, last_error, notes, account_id,
                created_at, updated_at
            FROM groups
            """
        )
    )
    sync_conn.execute(text("DROP TABLE groups"))
    sync_conn.execute(text("ALTER TABLE groups_new RENAME TO groups"))
    sync_conn.execute(text("PRAGMA foreign_keys=ON"))
