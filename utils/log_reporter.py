# ╔══════════════════════════════════════════╗
# ║      Miss Cherry - Log Reporter          ║
# ╚══════════════════════════════════════════╝

from datetime import datetime
from html import escape
from pyrogram import Client
from pyrogram.types import Message
from core.config import cfg
from core.database import get_chat_settings
from core.logger import logger


def _tag(user) -> str:
    """Build a clickable mention for the log message."""
    if not user:
        return "Unknown"
    name = escape(user.first_name or "User")
    return f'<a href="tg://user?id={user.id}">{name}</a> (<code>{user.id}</code>)'


async def send_log(client: Client, text: str, chat_id: int = None):
    """
    Send a formatted report to LOG_GROUP_ID and (if configured) the group's /setlog channel.
    Safe no-op if neither is configured, and never raises.
    """
    targets = []
    if cfg.LOG_GROUP_ID:
        targets.append(cfg.LOG_GROUP_ID)
    if chat_id:
        try:
            group_log = (await get_chat_settings(chat_id)).get("log_channel")
            if group_log and group_log not in targets:
                targets.append(int(group_log))
        except Exception:
            pass
    for target in targets:
        try:
            await client.send_message(
                target,
                text,
                disable_web_page_preview=True
            )
        except Exception as e:
            logger.warning(f"Failed to send log to {target}: {e}")


async def log_bot_started(client: Client, message: Message):
    """Report when the bot is added/started in a group via /start."""
    chat = message.chat
    user = message.from_user
    text = (
        "🍒 <b>Bot Started in Group</b>\n\n"
        f"👤 <b>By:</b> {_tag(user)}\n"
        f"💬 <b>Chat:</b> {escape(chat.title or 'Unknown')}\n"
        f"🆔 <b>Chat ID:</b> <code>{chat.id}</code>\n"
        f"🕒 <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    await send_log(client, text)


async def log_action(
    client: Client,
    message: Message,
    action: str,
    target,
    reason: str = "",
    duration: str = ""
):
    """
    Report an admin action (ban/mute/kick/unban/unmute/etc).

    action: e.g. "Banned", "Muted", "Kicked", "Unbanned", "Unmuted"
    target: the user the action was taken on
    """
    chat = message.chat
    admin = message.from_user

    emoji_map = {
        "Banned": "🔨", "Temp Banned": "⏳🔨",
        "Unbanned": "♻️", "Muted": "🔇",
        "Temp Muted": "⏳🔇", "Unmuted": "🔊",
        "Kicked": "👢",
    }
    emoji = emoji_map.get(action, "📋")

    text = (
        f"{emoji} <b>{action}</b>\n\n"
        f"👮 <b>Admin:</b> {_tag(admin)}\n"
        f"🎯 <b>User:</b> {_tag(target)}\n"
        f"💬 <b>Chat:</b> {escape(chat.title or 'Unknown')}\n"
        f"🆔 <b>Chat ID:</b> <code>{chat.id}</code>"
    )
    if duration:
        text += f"\n⏱ <b>Duration:</b> {escape(duration)}"
    if reason:
        text += f"\n📝 <b>Reason:</b> {escape(reason)}"
    text += f"\n🕒 <b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

    await send_log(client, text, chat_id=chat.id)
