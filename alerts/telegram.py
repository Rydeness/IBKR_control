import asyncio
import logging

import httpx

from config.settings import TELEGRAM_BOT_TOKEN
from storage.database import get_subscribers, add_subscriber, remove_subscriber

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


async def send_to(chat_id: str, text: str, parse_mode: str = "HTML") -> bool:
    """Send a message to a single Telegram chat. Returns True on success."""
    if not TELEGRAM_BOT_TOKEN:
        return False

    url = TELEGRAM_API.format(token=TELEGRAM_BOT_TOKEN, method="sendMessage")
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }

    async with httpx.AsyncClient(timeout=10) as client:
        try:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            if data.get("ok"):
                return True
            logger.warning("Telegram chat %s error: %s", chat_id, data.get("description"))
        except Exception as e:
            logger.error("Telegram send to %s failed: %s", chat_id, e)

    return False


async def send_message(text: str) -> bool:
    """Send a message to all subscribers. Returns True if at least one succeeded."""
    if not TELEGRAM_BOT_TOKEN:
        logger.info("Telegram: skipped (no bot token)")
        return False

    chat_ids = await get_subscribers()
    if not chat_ids:
        logger.info("Telegram: skipped (no subscribers)")
        return False

    any_sent = False
    for chat_id in chat_ids:
        if await send_to(chat_id, text):
            any_sent = True

    return any_sent


WELCOME_TEXT = (
    "Welcome to the Market News Monitor bot!\n\n"
    "I send daily alerts for high-impact market news, SEC filings, "
    "and policy announcements.\n\n"
    "Would you like to subscribe to daily alerts? Reply <b>Yes</b> or <b>No</b>.\n\n"
    "Commands:\n"
    "/subscribe — Subscribe to alerts\n"
    "/unsubscribe — Unsubscribe from alerts"
)


async def _handle_message(msg: dict):
    """Process a single incoming Telegram message."""
    chat = msg.get("chat", {})
    chat_id = str(chat.get("id", ""))
    first_name = chat.get("first_name", "")
    text = (msg.get("text") or "").strip().lower()

    if not chat_id or not text:
        return

    if text == "/start" or text == "/subscribe":
        added = await add_subscriber(chat_id, first_name)
        if added:
            await send_to(chat_id, f"You're now subscribed, {first_name}! You'll receive daily market alerts.")
        else:
            await send_to(chat_id, "You're already subscribed! Use /unsubscribe to opt out.")

    elif text == "/unsubscribe":
        removed = await remove_subscriber(chat_id)
        if removed:
            await send_to(chat_id, "You've been unsubscribed. Send /subscribe to re-subscribe anytime.")
        else:
            await send_to(chat_id, "You're not currently subscribed. Send /subscribe to subscribe.")

    elif text in ("yes", "subscribe"):
        added = await add_subscriber(chat_id, first_name)
        if added:
            await send_to(chat_id, f"Subscribed! You'll receive daily market alerts, {first_name}.")
        else:
            await send_to(chat_id, "You're already subscribed!")

    elif text in ("no", "unsubscribe"):
        await send_to(chat_id, "No problem! Send /subscribe anytime if you change your mind.")

    else:
        await send_to(chat_id, WELCOME_TEXT)


async def run_bot_polling():
    """Long-poll Telegram getUpdates to handle subscriber commands."""
    if not TELEGRAM_BOT_TOKEN:
        logger.warning("Bot polling: no TELEGRAM_BOT_TOKEN, exiting")
        return

    logger.info("Bot polling started")
    url = TELEGRAM_API.format(token=TELEGRAM_BOT_TOKEN, method="getUpdates")
    offset = 0

    async with httpx.AsyncClient(timeout=35) as client:
        while True:
            params = {"offset": offset, "timeout": 30, "allowed_updates": ["message"]}
            try:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

                if not data.get("ok"):
                    logger.warning("getUpdates error: %s", data.get("description"))
                    await asyncio.sleep(5)
                    continue

                for update in data.get("result", []):
                    offset = update["update_id"] + 1
                    msg = update.get("message")
                    if msg:
                        try:
                            await _handle_message(msg)
                        except Exception as e:
                            logger.error("Error handling message: %s", e, exc_info=True)

            except httpx.TimeoutException:
                continue  # Normal for long-polling
            except Exception as e:
                logger.error("Bot polling error: %s", e, exc_info=True)
                await asyncio.sleep(5)
