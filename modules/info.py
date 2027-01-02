# ╔══════════════════════════════════════════╗
# ║   Miss Cherry - Info / Stats / Logs      ║
# ╚══════════════════════════════════════════╝
#
#   /id                    show user/chat/reply IDs
#   /info [user]           Rich card with user status, warns, approval, fban
#   /chatinfo              group info & active protection summary
#   /stats                 bot-wide DB stats (sudo/owner)
#   /cleanservice on|off   auto-delete join/leave/pin service messages
#   /setlog / /unsetlog    set custom per-group moderation log channel

import time
from html import escape

from pyrogram import Client, filters
from pyrogram.types import Message

from core.compat import enum_name, is_admin_status, member_status
from core.database import (
    db, get_antiraid, get_chat_fed, get_chat_settings, get_fban,
    get_flood, get_greeting, get_locks, get_warns, is_approved,
    set_chat_setting,
)
from core.filters import can_change_info_filter, sudo_filter
from utils.helpers import get_target_user, mention
from utils.rich import b, blocknote, heading, pullquote, send_menu, table
from utils.time_parser import seconds_to_str

_BOOT_TIME = time.monotonic()


@Client.on_message(filters.command("id"))
async def cmd_id(client: Client, message: Message):
    lines = [f"💬 <b>Chat ID:</b> <code>{message.chat.id}</code>"]
    if message.from_user:
        lines.append(f"👤 <b>Your ID:</b> <code>{message.from_user.id}</code>")
    if getattr(message, "message_thread_id", None):
        lines.append(f"🧵 <b>Topic ID:</b> <code>{message.message_thread_id}</code>")
    rep = message.reply_to_message
    if rep:
        if rep.from_user:
            lines.append(f"🎯 <b>Replied User ID:</b> <code>{rep.from_user.id}</code>")
        if rep.sender_chat:
            lines.append(f"📢 <b>Sender Chat ID:</b> <code>{rep.sender_chat.id}</code>")
        if rep.sticker:
            lines.append(f"🎭 <b>Sticker ID:</b> <code>{rep.sticker.file_id}</code>")
    await message.reply("\n".join(lines))


@Client.on_message(filters.command(["info", "whois"]))
async def cmd_info(client: Client, message: Message):
    user, _reason = await get_target_user(client, message)
    if not user:
        user = message.from_user
    if not user:
        return await message.reply("❌ User specify karein (reply / @username / id).")

    chat_id = message.chat.id
    is_group = enum_name(message.chat.type) != "private"
    full = escape(f"{user.first_name or ''} {user.last_name or ''}".strip() or "User")
    uname = f"@{user.username}" if user.username else "None"

    user_rows = [
        ["Name", full],
        ["User ID", f"<code>{user.id}</code>"],
        ["Username", uname],
        ["Mention", mention(user)],
    ]
    if getattr(user, "dc_id", None):
        user_rows.append(["DC ID", f"<code>{user.dc_id}</code>"])
    if getattr(user, "is_premium", False):
        user_rows.append(["Premium", "Yes ⭐"])

    sections = [heading("🪪 User Info", level=3), table(["Field", "Details"], user_rows)]

    if is_group:
        try:
            m = await client.get_chat_member(chat_id, user.id)
            st = member_status(m)
        except Exception:
            st = "unknown"
        warns = await get_warns(chat_id, user.id)
        approved = await is_approved(chat_id, user.id)
        grp_lines = [
            f"<b>Role:</b> <code>{st}</code>",
            f"<b>Approved:</b> {'Yes ✅' if approved else 'No'}",
            f"<b>Warnings:</b> <code>{len(warns)}</code>",
        ]
        fed_id = await get_chat_fed(chat_id)
        if fed_id:
            fb = await get_fban(fed_id, user.id)
            if fb:
                grp_lines.append(f"<b>Fed Ban:</b> 🚫 Yes (<code>{escape(fb.get('reason', '—'))}</code>)")
        sections.append(blocknote("\n".join(grp_lines)))

    rows = [[b("✖️ Close", cb="close", style="danger", icon="close")]]
    await send_menu(message, "\n".join(sections), rows)


@Client.on_message(filters.command("chatinfo") & ~filters.private)
async def cmd_chatinfo(client: Client, message: Message):
    chat_id = message.chat.id
    try:
        chat = await client.get_chat(chat_id)
        members = getattr(chat, "members_count", None)
    except Exception:
        chat = message.chat
        members = None

    st = await get_chat_settings(chat_id)
    greet = await get_greeting(chat_id)
    flood = await get_flood(chat_id)
    raid = await get_antiraid(chat_id)
    locks = await get_locks(chat_id)
    active_locks = sum(1 for v in locks.values() if v)

    chat_rows = [
        ["Title", escape(chat.title or "Group")],
        ["Chat ID", f"<code>{chat_id}</code>"],
        ["Type", f"<code>{enum_name(chat.type)}</code>"],
    ]
    if members is not None:
        chat_rows.append(["Members", f"<code>{members}</code>"])

    mod_rows = [
        ["Welcome", "✅" if greet.get("welcome_enabled", True) else "❌"],
        ["Captcha", "✅" if st.get("captcha") else "❌"],
        ["Antiflood", "✅" if (flood.get("limit") or flood.get("timer_count")) else "❌"],
        ["Antiraid", "✅" if raid.get("enabled") else "❌"],
        ["Bio / Abuse Scan", f"{'✅' if st.get('bioscan') else '❌'} / {'✅' if st.get('abusescan') else '❌'}"],
        ["Active Locks", f"<code>{active_locks}</code>"],
        ["Log Channel", f"<code>{st.get('log_channel') or 'Global/Off'}</code>"],
    ]
    text = (
        heading("🏛 Chat Info", level=3) + "\n"
        + table(["Chat", "Details"], chat_rows) + "\n"
        + table(["Module", "State"], mod_rows)
    )
    rows = [[b("⚙️ Settings", cb="cfg:main", style="primary"), b("✖️ Close", cb="close", style="danger", icon="close")]]
    await send_menu(message, text, rows)


@Client.on_message(filters.command("stats") & sudo_filter)
async def cmd_stats(client: Client, message: Message):
    chats = await db.chats.count_documents({"active": {"$ne": False}})
    users = await db.users.count_documents({})
    filters_cnt = await db.filters.count_documents({})
    notes_cnt = await db.notes.count_documents({})
    bl_cnt = await db.blocklist.count_documents({})
    feds_cnt = await db.feds.count_documents({})
    fbans_cnt = await db.fed_bans.count_documents({})
    uptime = seconds_to_str(int(time.monotonic() - _BOOT_TIME))

    text = (
        heading("📊 Miss Cherry Live Stats", level=3) + "\n"
        + table(
            ["Metric", "Count"],
            [
                ["Active Chats", f"<code>{chats}</code>"],
                ["Saved Users", f"<code>{users}</code>"],
                ["Filters / Notes", f"<code>{filters_cnt}</code> / <code>{notes_cnt}</code>"],
                ["Blocklists", f"<code>{bl_cnt}</code>"],
                ["Federations / Bans", f"<code>{feds_cnt}</code> / <code>{fbans_cnt}</code>"],
            ],
        ) + "\n"
        + pullquote(f"Bot Uptime: {uptime}")
    )
    await send_menu(message, text, [[b("✖️ Close", cb="close", style="danger", icon="close")]])


@Client.on_message(filters.command("cleanservice") & ~filters.private & can_change_info_filter)
async def cmd_cleanservice(client: Client, message: Message):
    args = (message.text or "").split(None, 1)
    cur = (await get_chat_settings(message.chat.id)).get("clean_service", False)
    if len(args) < 2:
        return await message.reply(
            f"🧹 Clean Service Messages: <b>{'ON ✅' if cur else 'OFF ❌'}</b>\n"
            "Use <code>/cleanservice on</code> or <code>/cleanservice off</code>"
        )
    val = args[1].strip().lower() in ("on", "yes", "true", "enable")
    await set_chat_setting(message.chat.id, "clean_service", val)
    await message.reply(f"🧹 Clean Service Messages: <b>{'ON ✅' if val else 'OFF ❌'}</b>")


@Client.on_message(filters.service & ~filters.private, group=-2)
async def clean_service_watcher(client: Client, message: Message):
    try:
        st = await get_chat_settings(message.chat.id)
        if not st.get("clean_service", False):
            return
        if any((
            message.new_chat_members,
            message.left_chat_member,
            message.new_chat_title,
            message.new_chat_photo,
            message.delete_chat_photo,
            message.pinned_message,
        )):
            await message.delete()
    except Exception:
        pass


@Client.on_message(filters.command("setlog") & ~filters.private & can_change_info_filter)
async def cmd_setlog(client: Client, message: Message):
    args = (message.text or "").split(None, 1)
    if len(args) < 2:
        cur = (await get_chat_settings(message.chat.id)).get("log_channel")
        return await message.reply(
            f"📋 Group Log Channel: <code>{cur or 'Not set'}</code>\n"
            "Usage: <code>/setlog -1001234567890</code> (bot ko us channel/group mein admin banayein)"
        )
    raw = args[1].strip()
    if not raw.lstrip("-").isdigit():
        return await message.reply("❌ Valid numeric chat/channel ID dein (e.g. <code>-1001234567890</code>).")
    log_id = int(raw)
    try:
        me = client.me or await client.get_me()
        m = await client.get_chat_member(log_id, me.id)
        if not is_admin_status(m.status):
            return await message.reply("❌ Bot us log channel/group mein admin hona chahiye.")
        await client.send_message(log_id, f"✅ Log channel linked to <b>{escape(message.chat.title or str(message.chat.id))}</b> (<code>{message.chat.id}</code>).")
    except Exception as e:
        return await message.reply(f"❌ Log channel access nahi ho paaya: <code>{escape(str(e))}</code>")
    await set_chat_setting(message.chat.id, "log_channel", log_id)
    await message.reply(f"✅ Group moderation logs ab <code>{log_id}</code> par jayenge.")


@Client.on_message(filters.command("unsetlog") & ~filters.private & can_change_info_filter)
async def cmd_unsetlog(client: Client, message: Message):
    await set_chat_setting(message.chat.id, "log_channel", 0)
    await message.reply("✅ Group log channel unlink kar diya gaya.")
