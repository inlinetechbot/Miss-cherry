# ╔══════════════════════════════════════════╗
# ║       Miss Cherry - Notes Module         ║
# ╚══════════════════════════════════════════╝
#
#   /save <name> <text>       save a text/media/button note (or reply to media/text)
#   /get <name>  or  #name    fetch a note
#   /notes                    paginated list of notes
#   /clear <name>             delete a note
#   /clearall                 delete all notes (creator / owner)
#   /privatenotes on|off      send notes in DM instead of group

import html
import re

from pyrogram import Client, filters, enums
from pyrogram.types import CallbackQuery, Message

from core.compat import is_owner_status
from core.config import cfg
from core.database import (
    add_note, clear_notes, get_chat_settings, get_note, get_notes,
    get_sudos, remove_note, set_chat_setting,
)
from core.filters import can_change_info_filter
from core.logger import logger
from modules.greetings import split_buttons
from utils import rich as R
from utils.helpers import mention
from utils.rich import b, edit_menu, page_nav_row, paginate, send_menu, to_inline

MAX_NOTES = 150
MEDIA_TYPES = ("photo", "video", "animation", "sticker", "document", "audio", "voice", "video_note")
ICONS = {
    "text": "📝", "photo": "🖼", "video": "🎬", "animation": "🎞",
    "sticker": "🎭", "document": "📄", "audio": "🎵", "voice": "🎤", "video_note": "⭕",
}


def _extract_media(msg: Message):
    for t in MEDIA_TYPES:
        media = getattr(msg, t, None)
        if media is not None:
            cap = msg.caption.html if getattr(msg, "caption", None) else ""
            return t, media.file_id, cap
    return None


def _fill(text: str, user, chat) -> str:
    if not user:
        return text
    first = html.escape(user.first_name or "")
    last = html.escape(user.last_name or "")
    full = (f"{first} {last}").strip() or "User"
    uname = f"@{user.username}" if user.username else (first or "User")
    return (
        text.replace("{mention}", mention(user))
            .replace("{fullname}", full)
            .replace("{first}", first or full)
            .replace("{username}", uname)
            .replace("{chatname}", html.escape(getattr(chat, "title", None) or "this chat"))
            .replace("{id}", str(user.id))
    )


def _btn_rows(buttons: list) -> list:
    return [[b(x["t"], url=x["u"], style=x["s"]) for x in row] for row in (buttons or [])]


async def _deliver_note(client: Client, message: Message, note: dict, in_pm: bool = False):
    ftype = note.get("type", "text") or "text"
    text = _fill(note.get("text") or "", message.from_user, message.chat)
    rows = _btn_rows(note.get("buttons") or [])
    markup = to_inline(rows)
    target_id = message.from_user.id if (in_pm and message.from_user) else message.chat.id
    reply_kw = {} if in_pm else {"reply_to_message_id": message.id}

    if ftype == "text":
        if R.rich_enabled() and rows and not in_pm:
            try:
                rm = R.InputRichMessage(html=R.build_html(text or "📝", rows))
                return await client.send_rich_message(target_id, rich_message=rm, **reply_kw)
            except Exception:
                pass
        try:
            return await client.send_message(target_id, text or "📝", reply_markup=markup, **reply_kw)
        except Exception:
            return await client.send_message(
                target_id, text or "📝", reply_markup=markup,
                parse_mode=enums.ParseMode.DISABLED, **reply_kw
            )

    if ftype in ("sticker", "video_note"):
        return await getattr(client, f"send_{ftype}")(target_id, note["file_id"], reply_markup=markup, **reply_kw)
    return await getattr(client, f"send_{ftype}")(
        target_id, note["file_id"], caption=text or None, reply_markup=markup, **reply_kw
    )


@Client.on_message(filters.command("save") & ~filters.private & can_change_info_filter)
async def cmd_save_note(client: Client, message: Message):
    parts = (message.text or "").split(None, 2)
    if len(parts) < 2:
        return await message.reply(
            "Usage: <code>/save &lt;notename&gt; &lt;text&gt;</code>\n"
            "Ya kisi photo/video/sticker/text par reply karke <code>/save &lt;notename&gt;</code>\n"
            "Buttons ke liye: <code>Button: Label - @username - green</code>"
        )
    name = re.sub(r"^#", "", parts[1].strip().lower())
    if not name or len(name) > 48 or not re.fullmatch(r"[a-z0-9_.-]+", name):
        return await message.reply("❌ Note name mein sirf letters, numbers, `_`, `.`, `-` use karein (max 48 chars).")

    raw_inline = parts[2] if len(parts) > 2 else ""
    if message.entities and len(parts) > 2:
        html_parts = message.text.html.split(None, 2)
        if len(html_parts) > 2:
            raw_inline = html_parts[2]

    ftype, file_id, base_text = "text", None, ""
    rep = message.reply_to_message
    if rep:
        media = _extract_media(rep)
        if media:
            ftype, file_id, base_text = media
        elif rep.text:
            base_text = rep.text.html
        else:
            return await message.reply("❌ Ye message type note ke liye supported nahi hai.")

    t1, b1, e1 = split_buttons(base_text)
    t2, b2, e2 = split_buttons(raw_inline)
    text = t2 or t1
    buttons = b2 or b1
    if ftype == "text" and not text:
        return await message.reply("❌ Note mein text ya media hona zaroori hai.")

    notes = await get_notes(message.chat.id)
    if len(notes) >= MAX_NOTES and name not in {n["name"] for n in notes}:
        return await message.reply(f"❌ Limit puri: max {MAX_NOTES} notes per chat.")

    await add_note(message.chat.id, name, text, ftype, file_id, buttons)
    msg = f"✅ Note <code>#{html.escape(name)}</code> saved!"
    errs = e1 + e2
    if errs:
        msg += "\n\n⚠️ <b>Button errors:</b>\n" + "\n".join(f"• {html.escape(e)}" for e in errs)
    await message.reply(msg)


@Client.on_message(filters.command("get") & ~filters.private)
async def cmd_get_note(client: Client, message: Message):
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2:
        return await message.reply("Usage: <code>/get &lt;notename&gt;</code> ya <code>#notename</code>")
    name = re.sub(r"^#", "", parts[1].strip().lower().split()[0])
    note = await get_note(message.chat.id, name)
    if not note:
        return await message.reply(f"❌ Note <code>#{html.escape(name)}</code> nahi mila.")
    priv = (await get_chat_settings(message.chat.id)).get("private_notes", False)
    try:
        await _deliver_note(client, message, note, in_pm=priv)
        if priv and message.from_user:
            await message.reply(f"📩 Note <code>#{html.escape(name)}</code> aapke DM mein bhej diya gaya.")
    except Exception as e:
        if priv:
            await _deliver_note(client, message, note, in_pm=False)
        else:
            logger.warning(f"[Notes] deliver failed: {e!r}")


@Client.on_message(filters.regex(r"^#([A-Za-z0-9_.-]{1,48})\b") & ~filters.private, group=12)
async def hashtag_note_trigger(client: Client, message: Message):
    if message.from_user and message.from_user.is_bot:
        return
    m = re.match(r"^#([A-Za-z0-9_.-]{1,48})\b", (message.text or "").strip())
    if not m:
        return
    name = m.group(1).lower()
    note = await get_note(message.chat.id, name)
    if not note:
        return
    priv = (await get_chat_settings(message.chat.id)).get("private_notes", False)
    try:
        await _deliver_note(client, message, note, in_pm=priv)
        if priv and message.from_user:
            await message.reply(f"📩 Note <code>#{html.escape(name)}</code> aapke DM mein bhej diya gaya.")
    except Exception:
        if priv:
            try:
                await _deliver_note(client, message, note, in_pm=False)
            except Exception:
                pass


def _notes_page(notes: list, page: int):
    notes = sorted(notes, key=lambda n: n["name"])
    chunk, page, total = paginate(notes, page, per_page=15)
    lines = "\n".join(
        f"• {ICONS.get(n.get('type', 'text'), '📝')} <code>#{html.escape(n['name'])}</code>"
        for n in chunk
    )
    text = (
        f"<h3>📝 Saved Notes ({len(notes)})</h3>\n"
        f"<blockquote expandable>{lines}</blockquote>\n"
        f"<aside>Send <code>#name</code> or <code>/get &lt;name&gt;</code> to fetch a note.</aside>"
    )
    rows = page_nav_row("notes_pg", page, total)
    return text, rows


@Client.on_message(filters.command("notes") & ~filters.private)
async def cmd_notes_list(client: Client, message: Message):
    notes = await get_notes(message.chat.id)
    if not notes:
        return await message.reply("📋 Is group mein koi notes save nahi hain.")
    text, rows = _notes_page(notes, 1)
    await send_menu(message, text, rows)


@Client.on_callback_query(filters.regex(r"^notes_pg:(\d+)$"))
async def cb_notes_page(client: Client, query: CallbackQuery):
    page = int(query.data.split(":")[1])
    notes = await get_notes(query.message.chat.id)
    if not notes:
        return await edit_menu(query, "📋 Is group mein koi notes save nahi hain.")
    text, rows = _notes_page(notes, page)
    await edit_menu(query, text, rows)
    await query.answer()


@Client.on_message(filters.command("clear") & ~filters.private & can_change_info_filter)
async def cmd_clear_note(client: Client, message: Message):
    parts = (message.text or "").split(None, 1)
    if len(parts) < 2:
        return await message.reply("Usage: <code>/clear &lt;notename&gt;</code>")
    name = re.sub(r"^#", "", parts[1].strip().lower().split()[0])
    await remove_note(message.chat.id, name)
    await message.reply(f"✅ Note <code>#{html.escape(name)}</code> deleted.")


@Client.on_message(filters.command("clearall") & ~filters.private)
async def cmd_clearall_notes(client: Client, message: Message):
    user = message.from_user
    if not user:
        return
    allowed = user.id in cfg.OWNER_ID or user.id in await get_sudos()
    if not allowed:
        try:
            m = await client.get_chat_member(message.chat.id, user.id)
            allowed = is_owner_status(m.status)
        except Exception:
            allowed = False
    if not allowed:
        return await message.reply("❌ Sirf group creator / bot owner saare notes clear kar sakte hain.")
    await clear_notes(message.chat.id)
    await message.reply("✅ Saare notes delete kar diye gaye.")


@Client.on_message(filters.command("privatenotes") & ~filters.private & can_change_info_filter)
async def cmd_privatenotes(client: Client, message: Message):
    args = (message.text or "").split(None, 1)
    if len(args) < 2:
        cur = (await get_chat_settings(message.chat.id)).get("private_notes", False)
        return await message.reply(f"📩 Private Notes: <b>{'ON ✅' if cur else 'OFF ❌'}</b>")
    val = args[1].strip().lower() in ("on", "yes", "true", "enable")
    await set_chat_setting(message.chat.id, "private_notes", val)
    await message.reply(f"📩 Private Notes: <b>{'ON ✅' if val else 'OFF ❌'}</b>")
