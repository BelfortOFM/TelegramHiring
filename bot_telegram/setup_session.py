"""
Interactive script to generate a Telethon StringSession for a posting account.

Run once per account:
    python setup_session.py

It asks which account (1 or 2), reads the corresponding api_id/api_hash,
requests the login code, then prints the session string to copy into .env.

Account 1 -> POSTING_SESSION_STRING
Account 2 -> POSTING_2_SESSION_STRING

You will NEVER need to run this again unless you log out the account or the
session expires.

This script is intentionally separate from main.py so the main app never
requires interactive terminal access.
"""
import asyncio

from telethon import TelegramClient
from telethon.sessions import StringSession


async def main() -> None:
    print("=" * 60)
    print("  ChatterShiring — Telethon session generator")
    print("=" * 60)
    print()

    account = input("Which account? (1 or 2) [1]: ").strip() or "1"
    if account not in ("1", "2"):
        print("Invalid choice — must be 1 or 2.")
        return

    prefix = "" if account == "1" else "2"
    env_prefix = "POSTING" if account == "1" else "POSTING_2"

    api_id = int(input(f"Enter {env_prefix}_API_ID: ").strip())
    api_hash = input(f"Enter {env_prefix}_API_HASH: ").strip()
    phone = input("Enter phone number (international format, e.g. +33612345678): ").strip()

    client = TelegramClient(StringSession(), api_id, api_hash)
    await client.start(phone=phone)

    session_string = client.session.save()

    print()
    print("=" * 60)
    print("  Copy the line below into your .env file:")
    print("=" * 60)
    print()
    print(f"{env_prefix}_SESSION_STRING={session_string}")
    print()
    print("Keep this value SECRET — it grants full access to the account.")

    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
