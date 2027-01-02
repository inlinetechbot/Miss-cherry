# ╔══════════════════════════════════════════╗
# ║      Miss Cherry - Federation Module     ║
# ╚══════════════════════════════════════════╝
#
#   /newfed <name>        create a federation
#   /delfed               delete your federation
#   /joinfed <fed_id>     link this group to a federation (creator/owner)
#   /leavefed             unlink this group
#   /fedinfo              view current chat's federation
#   /fban <user> [reason] ban user across all groups in the federation
#   /funban <user>        unban user from the federation
#   /fbanlist             paginated fed-ban list

import secrets
from html import escape

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, ChatMemberUpdated, Message

from core.compat import is_owner_status, member_status
from core.config import cfg
from core.database import (
    create_fed, delete_fed, fban_user, funban_user, get_chat_fed,
    get_fban, get_fed, get_fed_bans, get_fed_chats, get_sudos,
    get_user_fed, join_fed, leave_fed,
)
from core.logger import logger
from utils.chat_helpers import do_ban, do_unban
from utils.helpers import get_target_user, mention
from utils.log_reporter import send_log
from utils.rich import b, edit_menu, page_nav_row, paginate, send_menu


async def _is_fed_owner(user_id: int, fed: dict) -> bool:
    return bool(
        user_id in cfg.OWNER_ID
        or user_id in await get_sudos()
        or user_id == fed.get("owner_id")
        or user_id in (fed.get("admins") or [])
    )


@Client.on_message(filters.command("newfed"))
async def cmd_newfed(client: Client, message: Message):
    if not message.from_user:
        return
    args = (message.text or "").split(None, 1)
    if len(args) < 2:
        return await message.reply("Usage: <code>/newfed &lt;federation name&gt;</code>")
    existing = await get_user_fed(message.from_user.id)
    if existing:
        return await message.reply(
            f"ℹ️ Aapki pehle se federation hai: <b>{escape(existing['name'])}</b>\n"
            f"Fed ID: <code>{existing['_id']}</code>"
        )
    fed_id = secrets.token_hex(4)
    name = args[1].strip()[:64]
    await create_fed(fed_id, message.from_user.id, name)
    await message.reply(
        f"✅ Federation created!\n"
        f"• <b>Name:</b> {escape(name)}\n"
        f"• <b>Fed ID:</b> <code>{fed_id}</code>\n\n"
        f"Group mein link karne ke liye chalayein: <code>/joinfed {fed_id}</code>"
    )


@Client.on_message(filters.command("delfed"))
async def cmd_delfed(client: Client, message: Message):
    if not message.from_user:
        return
    fed = await get_user_fed(message.from_user.id)
    if not fed:
        return await message.reply("❌ Aapki koi federation nahi hai.")
    await delete_fed(fed["_id"])
    await message.reply(f"🗑 Federation <b>{escape(fed['name'])}</b> (<code>{fed['_id']}</code>) delete kar di gayi.")


@Client.on_message(filters.command("joinfed") & ~filters.private)
async def cmd_joinfed(client: Client, message: Message):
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
        return await message.reply("❌ Sirf group creator ya bot owner federation link kar sakte hain.")
    args = (message.text or "").split(None, 1)
    if len(args) < 2:
        return await message.reply("Usage: <code>/joinfed &lt;fed_id&gt;</code>")
    fed = await get_fed(args[1].strip())
    if not fed:
        return await message.reply("❌ Ye Fed ID nahi mili.")
    await join_fed(message.chat.id, fed["_id"])
    await message.reply(f"✅ Ye group <b>{escape(fed['name'])}</b> (<code>{fed['_id']}</code>) se link ho gaya!")


@Client.on_message(filters.command("leavefed") & ~filters.private)
async def cmd_leavefed(client: Client, message: Message):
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
        return await message.reply("❌ Sirf group creator ya bot owner federation unlink kar sakte hain.")
    await leave_fed(message.chat.id)
    await message.reply("✅ Group federation se unlink ho gaya.")


@Client.on_message(filters.command("fedinfo") & ~filters.private)
async def cmd_fedinfo(client: Client, message: Message):
    fed_id = await get_chat_fed(message.chat.id)
    if not fed_id:
        return await message.reply("ℹ️ Ye group kisi federation se linked nahi hai.")
    fed = await get_fed(fed_id)
    if not fed:
        return await message.reply("⚠️ Federation data nahi mila.")
    chats = await get_fed_chats(fed_id)
    bans = await get_fed_bans(fed_id)
    await send_menu(
        message,
        "<h3>🌐 Federation Info</h3>\n"
        f"<table><thead><tr><th>Field</th><th>Value</th></tr></thead><tbody>"
        f"<tr><td>Name</td><td>{escape(fed['name'])}</td></tr>"
        f"<tr><td>Fed ID</td><td><code>{fed_id}</code></td></tr>"
        f"<tr><td>Owner ID</td><td><code>{fed['owner_id']}</code></td></tr>"
        f"<tr><td>Connected Chats</td><td><code>{len(chats)}</code></td></tr>"
        f"<tr><td>Total Fed Bans</td><td><code>{len(bans)}</code></td></tr>"
        f"</tbody></table>",
        [[b("✖️ Close", cb="close", style="danger", icon="close")]],
    )


@Client.on_message(filters.command("fban") & ~filters.private)
async def cmd_fban(client: Client, message: Message):
    if not message.from_user:
        return
    fed_id = await get_chat_fed(message.chat.id)
    if not fed_id:
        return await message.reply("❌ Ye group kisi federation se linked nahi hai.")
    fed = await get_fed(fed_id)
    if not await _is_fed_owner(message.from_user.id, fed):
        return await message.reply("❌ Sirf federation owner/sudo fban kar sakte hain.")
    user, reason = await get_target_user(client, message)
    if not user:
        return await message.reply("❌ Target user batayein (reply / @username / id).")
    reason = (reason or "Fed-banned").strip()[:200]
    await fban_user(fed_id, user.id, reason, message.from_user.id)

    chats = await get_fed_chats(fed_id)
    ok = 0
    for cid in chats:
        try:
            await do_ban(client, cid, user.id)
            ok += 1
        except Exception:
            pass
    await message.reply(
        f"🚫 <b>Fed-Banned</b> {mention(user)}\n"
        f"• <b>Fed:</b> {escape(fed['name'])} (<code>{fed_id}</code>)\n"
        f"• <b>Applied in:</b> <code>{ok}/{len(chats)}</code> groups\n"
        f"• <b>Reason:</b> {escape(reason)}"
    )
    await send_log(
        client,
        f"🌐 <b>Fed Ban</b>\n• <b>User:</b> {mention(user)} (<code>{user.id}</code>)\n"
        f"• <b>Fed:</b> {escape(fed['name'])}\n• <b>By:</b> {mention(message.from_user)}\n• <b>Reason:</b> {escape(reason)}",
        chat_id=message.chat.id,
    )


@Client.on_message(filters.command("funban") & ~filters.private)
async def cmd_funban(client: Client, message: Message):
    if not message.from_user:
        return
    fed_id = await get_chat_fed(message.chat.id)
    if not fed_id:
        return await message.reply("❌ Ye group kisi federation se linked nahi hai.")
    fed = await get_fed(fed_id)
    if not await _is_fed_owner(message.from_user.id, fed):
        return await message.reply("❌ Sirf federation owner/sudo funban kar sakte hain.")
    user, _reason = await get_target_user(client, message)
    if not user:
        return await message.reply("❌ Target user batayein.")
    await funban_user(fed_id, user.id)
    chats = await get_fed_chats(fed_id)
    ok = 0
    for cid in chats:
        try:
            await do_unban(client, cid, user.id)
            ok += 1
        except Exception:
            pass
    await message.reply(f"✅ <b>Fed-Unbanned</b> {mention(user)} in <code>{ok}/{len(chats)}</code> groups.")


def _fban_page(fed: dict, bans: list, page: int):
    chunk, page, total = paginate(bans, page, per_page=12)
    lines = "\n".join(
        f"• <code>{x['user_id']}</code> — {escape((x.get('reason') or '—')[:40])}"
        for x in chunk
    )
    text = (
        f"<h3>🚫 Fed Bans: {escape(fed['name'])} ({len(bans)})</h3>\n"
        f"<blockquote expandable>{lines}</blockquote>"
    )
    return text, page_nav_row(f"fban_pg:{fed['_id']}", page, total)


@Client.on_message(filters.command("fbanlist") & ~filters.private)
async def cmd_fbanlist(client: Client, message: Message):
    fed_id = await get_chat_fed(message.chat.id)
    if not fed_id:
        return await message.reply("❌ Ye group kisi federation se linked nahi hai.")
    fed = await get_fed(fed_id)
    bans = await get_fed_bans(fed_id)
    if not bans:
        return await message.reply("✅ Is federation mein koi banned user nahi hai.")
    text, rows = _fban_page(fed, bans, 1)
    await send_menu(message, text, rows)


@Client.on_callback_query(filters.regex(r"^fban_pg:([a-f0-9]+):(\d+)$"))
async def cb_fbanlist_page(client: Client, query: CallbackQuery):
    _, fed_id, page = query.data.split(":")
    fed = await get_fed(fed_id)
    bans = await get_fed_bans(fed_id)
    if not fed or not bans:
        return await edit_menu(query, "✅ Koi fed-bans nahi hain.")
    text, rows = _fban_page(fed, bans, int(page))
    await edit_menu(query, text, rows)
    await query.answer()


@Client.on_chat_member_updated(~filters.private, group=-3)
async def fban_enforce_on_join(client: Client, update: ChatMemberUpdated):
    new = update.new_chat_member
    if not new or not new.user or new.user.is_bot or new.user.is_self:
        return
    if member_status(new) not in ("member", "restricted"):
        return
    chat_id = update.chat.id
    fed_id = await get_chat_fed(chat_id)
    if not fed_id:
        return
    fb = await get_fban(fed_id, new.user.id)
    if not fb:
        return
    try:
        await do_ban(client, chat_id, new.user.id)
        await client.send_message(
            chat_id,
            f"🚫 {mention(new.user)} federation-banned hai aur auto-ban kar diya gaya.\n"
            f"<b>Reason:</b> {escape(fb.get('reason', 'Fed-banned'))}",
        )
    except Exception as e:
        logger.debug(f"[Fed] auto-ban failed in {chat_id}: {e!r}")
