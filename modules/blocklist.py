# ╔══════════════════════════════════════════╗
# ║   Miss Cherry - Blocklist Module         ║
# ╚══════════════════════════════════════════╝

import html
import re
from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message
from core.config import cfg
from core.filters import can_change_info_filter
from core.compat import is_chat_admin, is_owner_status
from core.translator import _
from core.database import (
    add_blocklist, remove_blocklist, get_blocklist, clear_blocklist,
    get_chat_settings, set_chat_setting, is_approved, add_warn, get_warn_settings, get_sudos
)
from utils.rich import edit_menu, page_nav_row, paginate, send_menu
from utils.string_helpers import bl_pattern_to_regex
from utils.chat_helpers import apply_action


@Client.on_message(filters.command("addblocklist") & ~filters.private & can_change_info_filter)
async def cmd_add_blocklist(client: Client, message: Message):
    args = message.text.split(None, 1)
    if len(args) < 2:
        return await message.reply("Usage: <code>/addblocklist &lt;trigger&gt;</code>")
    trigger = args[1].strip().lower()
    await add_blocklist(message.chat.id, trigger)
    await message.reply(await _(message.chat.id, "blocklist.added", trigger=trigger))


@Client.on_message(filters.command("rmblocklist") & ~filters.private & can_change_info_filter)
async def cmd_rm_blocklist(client: Client, message: Message):
    args = message.text.split(None, 1)
    if len(args) < 2:
        return await message.reply("Usage: <code>/rmblocklist &lt;trigger&gt;</code>")
    trigger = args[1].strip().lower()
    await remove_blocklist(message.chat.id, trigger)
    await message.reply(await _(message.chat.id, "blocklist.removed", trigger=trigger))


@Client.on_message(filters.command("unblocklistall") & ~filters.private)
async def cmd_unblocklistall(client: Client, message: Message):
    # help text says "creator only" — now it really is (bot owners / sudo also allowed)
    user = message.from_user
    if not user:
        return
    allowed = user.id in cfg.OWNER_ID or user.id in await get_sudos()
    if not allowed:
        try:
            member = await client.get_chat_member(message.chat.id, user.id)
            allowed = is_owner_status(member.status)
        except Exception:
            allowed = False
    if not allowed:
        return await message.reply(await _(message.chat.id, "general.only_creator"))
    await clear_blocklist(message.chat.id)
    await message.reply(await _(message.chat.id, "blocklist.cleared"))


async def _bl_page(chat_id: int, items: list, page: int):
    items = sorted(items, key=lambda i: i["trigger"])
    chunk, page, total = paginate(items, page, per_page=15)
    lines = "\n".join(f"• <code>{html.escape(i['trigger'])}</code>" for i in chunk)
    text = await _(chat_id, "blocklist.list_title", list=lines)
    return text, page_nav_row("bl_pg", page, total)


@Client.on_message(filters.command("blocklist") & ~filters.private)
async def cmd_list_blocklist(client: Client, message: Message):
    items = await get_blocklist(message.chat.id)
    if not items:
        return await message.reply(await _(message.chat.id, "blocklist.list_empty"))
    text, rows = await _bl_page(message.chat.id, items, 1)
    await send_menu(message, text, rows)


@Client.on_callback_query(filters.regex(r"^bl_pg:(\d+)$"))
async def cb_bl_page(client: Client, query: CallbackQuery):
    page = int(query.data.split(":")[1])
    chat_id = query.message.chat.id
    items = await get_blocklist(chat_id)
    if not items:
        return await edit_menu(query, await _(chat_id, "blocklist.list_empty"))
    text, rows = await _bl_page(chat_id, items, page)
    await edit_menu(query, text, rows)
    await query.answer()


@Client.on_message(filters.command("blocklistmode") & ~filters.private & can_change_info_filter)
async def cmd_blocklistmode(client: Client, message: Message):
    valid = ("nothing", "warn", "mute", "kick", "ban")
    args = message.text.split(None, 1)
    if len(args) < 2 or args[1].lower() not in valid:
        return await message.reply(f"Options: <code>{'</code> | <code>'.join(valid)}</code>")
    await set_chat_setting(message.chat.id, "blmode", args[1].lower())
    await message.reply(await _(message.chat.id, "blocklist.mode_set", mode=args[1].lower()))


@Client.on_message(filters.command("blocklistdelete") & ~filters.private & can_change_info_filter)
async def cmd_blocklistdelete(client: Client, message: Message):
    args = message.text.split(None, 1)
    val = args[1].lower() in ("yes", "on") if len(args) > 1 else True
    await set_chat_setting(message.chat.id, "bldelete", val)
    await message.reply(await _(message.chat.id, "blocklist.delete_set", value="Yes" if val else "No"))


@Client.on_message(filters.command("setblocklistreason") & ~filters.private & can_change_info_filter)
async def cmd_setblocklistreason(client: Client, message: Message):
    args = message.text.split(None, 1)
    if len(args) < 2:
        return await message.reply("Usage: <code>/setblocklistreason &lt;text&gt;</code>")
    await set_chat_setting(message.chat.id, "blreason", args[1])
    await message.reply(await _(message.chat.id, "blocklist.reason_set", reason=args[1]))


@Client.on_message(filters.command("resetblocklistreason") & ~filters.private & can_change_info_filter)
async def cmd_resetblocklistreason(client: Client, message: Message):
    await set_chat_setting(message.chat.id, "blreason", "")
    await message.reply(await _(message.chat.id, "blocklist.reason_reset"))


_SCAN = ~filters.private & (filters.text | filters.caption) & ~filters.service & ~filters.regex(r"^/")


@Client.on_message(_SCAN, group=11)
async def check_blocklist(client: Client, message: Message):
    await _scan(client, message)


@Client.on_edited_message(_SCAN, group=11)
async def check_blocklist_edited(client: Client, message: Message):
    """A banned word added by editing the message is caught too."""
    await _scan(client, message)


async def _scan(client: Client, message: Message):
    text = (message.text or message.caption or "")
    if not message.from_user or not text:
        return
    chat_id, user_id = message.chat.id, message.from_user.id
    if await is_chat_admin(client, chat_id, user_id) or await is_approved(chat_id, user_id):
        return
    items = await get_blocklist(chat_id)
    if not items:
        return

    text = text.lower()
    for item in items:
        try:
            hit = re.search(bl_pattern_to_regex(item["trigger"].lower()), text)
        except re.error:
            continue
        if not hit:
            continue

        settings = await get_chat_settings(chat_id)
        mode = settings.get("blmode", "nothing")
        if settings.get("bldelete", True):
            try:
                await message.delete()
            except Exception:
                pass
        try:
            if mode == "warn":
                from modules.warnings import apply_warn_action
                reason = settings.get("blreason") or f"Blocklisted: {item['trigger']}"
                count = await add_warn(chat_id, user_id, reason)
                await apply_warn_action(client, message, message.from_user, count,
                                        await get_warn_settings(chat_id), reason)
            elif mode != "nothing":
                await apply_action(client, chat_id, user_id, mode)
        except Exception:
            pass
        message.stop_propagation()      # message handled — skip filters/chatbot
