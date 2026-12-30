# ╔══════════════════════════════════════════╗
# ║       Miss Cherry - Locks Module         ║
# ╚══════════════════════════════════════════╝
#
#   /lock <type ...>       lock one or more types (or "all")
#   /unlock <type ...>     unlock one or more types (or "all")
#   /locks                 show active locks in this chat
#   /locktypes             show all supported lock types

import re
from pyrogram import Client, filters
from pyrogram.types import ChatMemberUpdated, Message

from core.compat import is_chat_admin, member_status
from core.database import get_locks, is_approved, set_locks_bulk
from core.filters import can_change_info_filter
from core.logger import logger

LOCK_TYPES = (
    "url",
    "invite",
    "forward",
    "sticker",
    "gif",
    "photo",
    "video",
    "voice",
    "video_note",
    "document",
    "audio",
    "poll",
    "bots",
    "inline",
    "channel",
    "rtl",
)

_ALIASES = {
    "links": "url",
    "link": "url",
    "urls": "url",
    "invites": "invite",
    "forwards": "forward",
    "fwd": "forward",
    "stickers": "sticker",
    "gifs": "gif",
    "animation": "gif",
    "photos": "photo",
    "videos": "video",
    "voices": "voice",
    "videonote": "video_note",
    "videonotes": "video_note",
    "docs": "document",
    "files": "document",
    "file": "document",
    "audios": "audio",
    "polls": "poll",
    "bot": "bots",
    "channels": "channel",
    "arabic": "rtl",
}

_URL_RX = re.compile(r"(?i)(?:https?://|www\.)\S+|\b[a-z0-9-]{2,}\.(?:com|net|org|in|io|me|co|xyz|gg|ly|app|site|online|shop|vip)\b")
_INVITE_RX = re.compile(r"(?i)(?:t\.me|telegram\.me|telegram\.dog)/(?:\+|joinchat/)|tg://join")
_RTL_RX = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u0590-\u05FF]")


def _normalize_types(tokens: list):
    valid, invalid = [], []
    for raw in tokens:
        t = raw.strip().lower()
        t = _ALIASES.get(t, t)
        if t == "all":
            valid.extend(LOCK_TYPES)
        elif t in LOCK_TYPES:
            valid.append(t)
        else:
            invalid.append(raw)
    return list(dict.fromkeys(valid)), invalid


def _has_url(message: Message) -> bool:
    text = message.text or message.caption or ""
    if _URL_RX.search(text):
        return True
    for ent in (message.entities or []) + (message.caption_entities or []):
        name = getattr(ent.type, "name", str(ent.type)).upper()
        if name in ("URL", "TEXT_LINK"):
            return True
    return False


def _has_invite(message: Message) -> bool:
    text = message.text or message.caption or ""
    if _INVITE_RX.search(text):
        return True
    for ent in (message.entities or []) + (message.caption_entities or []):
        url = getattr(ent, "url", None) or ""
        if _INVITE_RX.search(url):
            return True
    return False


def _match_lock(message: Message, locks: dict):
    if locks.get("channel") and not message.from_user and message.sender_chat:
        if message.sender_chat.id != message.chat.id and not getattr(message, "is_automatic_forward", False):
            return "channel"
    if locks.get("forward") and (
        getattr(message, "forward_date", None)
        or getattr(message, "forward_origin", None)
        or getattr(message, "forward_from", None)
        or getattr(message, "forward_from_chat", None)
    ):
        return "forward"
    if locks.get("inline") and getattr(message, "via_bot", None):
        return "inline"
    if locks.get("sticker") and message.sticker:
        return "sticker"
    if locks.get("gif") and message.animation:
        return "gif"
    if locks.get("photo") and message.photo:
        return "photo"
    if locks.get("video") and message.video:
        return "video"
    if locks.get("voice") and message.voice:
        return "voice"
    if locks.get("video_note") and message.video_note:
        return "video_note"
    if locks.get("document") and message.document:
        return "document"
    if locks.get("audio") and message.audio:
        return "audio"
    if locks.get("poll") and message.poll:
        return "poll"
    if locks.get("invite") and _has_invite(message):
        return "invite"
    if locks.get("url") and _has_url(message):
        return "url"
    if locks.get("rtl") and _RTL_RX.search(message.text or message.caption or ""):
        return "rtl"
    return None


@Client.on_message(filters.command("locktypes") & ~filters.private)
async def cmd_locktypes(client: Client, message: Message):
    items = ", ".join(f"<code>{t}</code>" for t in LOCK_TYPES)
    await message.reply(
        f"🔒 <b>Available Lock Types:</b>\n\n{items}\n\n"
        "<i>Use <code>/lock &lt;type&gt;</code> or <code>/lock all</code></i>"
    )


@Client.on_message(filters.command("locks") & ~filters.private)
async def cmd_locks(client: Client, message: Message):
    locks = await get_locks(message.chat.id)
    active = [t for t in LOCK_TYPES if locks.get(t)]
    if not active:
        return await message.reply("🔓 Koi bhi lock active nahi hai is group mein.")
    lines = "\n".join(f"• 🔒 <code>{t}</code>" for t in active)
    await message.reply(f"🔒 <b>Active Locks in this chat:</b>\n\n{lines}")


@Client.on_message(filters.command(["lock", "unlock"]) & ~filters.private & can_change_info_filter)
async def cmd_lock_toggle(client: Client, message: Message):
    cmd = message.command[0].lower()
    enable = cmd == "lock"
    tokens = message.text.split()[1:]
    if not tokens:
        return await message.reply(
            f"Usage: <code>/{cmd} &lt;type ...&gt;</code>\n"
            "Example: <code>/lock url forward sticker</code>\n"
            "See types: <code>/locktypes</code>"
        )
    valid, invalid = _normalize_types(tokens)
    if valid:
        await set_locks_bulk(message.chat.id, {t: enable for t in valid})
    parts = []
    if valid:
        verb = "🔒 Locked" if enable else "🔓 Unlocked"
        parts.append(f"{verb}: " + ", ".join(f"<code>{t}</code>" for t in valid))
    if invalid:
        parts.append("⚠️ Unknown: " + ", ".join(f"<code>{x}</code>" for x in invalid))
    await message.reply("\n".join(parts))


async def _enforce_lock(client: Client, message: Message):
    user = message.from_user
    chat_id = message.chat.id
    if user and (await is_chat_admin(client, chat_id, user.id) or await is_approved(chat_id, user.id)):
        return
    if not user and message.sender_chat and message.sender_chat.id == chat_id:
        return
    locks = await get_locks(chat_id)
    if not any(locks.get(t) for t in LOCK_TYPES):
        return
    hit = _match_lock(message, locks)
    if hit:
        try:
            await message.delete()
            message.stop_propagation()
        except Exception as e:
            logger.debug(f"[Locks] delete failed in {chat_id} ({hit}): {e!r}")


@Client.on_message(~filters.private & ~filters.service & ~filters.regex(r"^/"), group=8)
async def locks_watcher(client: Client, message: Message):
    await _enforce_lock(client, message)


@Client.on_edited_message(~filters.private & ~filters.service & ~filters.regex(r"^/"), group=8)
async def locks_edited_watcher(client: Client, message: Message):
    await _enforce_lock(client, message)


@Client.on_chat_member_updated(~filters.private, group=2)
async def lock_bots_on_join(client: Client, update: ChatMemberUpdated):
    new = update.new_chat_member
    if not new or not new.user or not new.user.is_bot or new.user.is_self:
        return
    if member_status(new) not in ("member", "restricted"):
        return
    chat_id = update.chat.id
    locks = await get_locks(chat_id)
    if not locks.get("bots"):
        return
    actor = update.from_user
    if actor and await is_chat_admin(client, chat_id, actor.id):
        return
    try:
        await client.ban_chat_member(chat_id, new.user.id)
        await client.unban_chat_member(chat_id, new.user.id)
    except Exception as e:
        logger.debug(f"[Locks] failed to kick bot {new.user.id} in {chat_id}: {e!r}")
