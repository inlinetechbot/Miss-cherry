# ╔══════════════════════════════════════════╗
# ║      Miss Cherry - Warnings Module       ║
# ╚══════════════════════════════════════════╝

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message
from core.filters import can_change_info_filter, can_restrict_filter, get_user_rights
from core.compat import is_admin_status
from core.config import cfg
from core.translator import _
from core.database import (
    add_warn, get_warns, remove_last_warn,
    reset_warns, reset_all_warns,
    set_chat_setting, get_warn_settings, get_sudos
)
from utils.helpers import get_target_user, mention
from utils.chat_helpers import apply_action, do_ban, do_unmute
from utils.rich import b, edit_menu, send_menu
from utils.time_parser import parse_time


async def apply_warn_action(client, message, user, count: int, settings: dict, reason: str = "—"):
    limit = settings.get("limit", 3)
    mode  = settings.get("mode", "ban")
    wtime = settings.get("time")

    text = await _(message.chat.id, "warning.warned",
                   name=mention(user), count=count,
                   limit=limit, reason=reason or "—")

    action_done = False
    if count >= limit:
        text += "\n" + await _(message.chat.id, "warning.limit_reached", action=mode)
        try:
            await apply_action(client, message.chat.id, user.id, mode, wtime)
            action_done = True
        except Exception as e:
            text += f"\n❌ {e}"
        await reset_warns(message.chat.id, user.id)

    if action_done:
        rows = [[b("🔊 Unmute", cb=f"modact:unmute:{user.id}", style="success")]] if "mute" in mode else []
    else:
        rows = [[
            b("✅ Remove Warn", cb=f"modact:rmwarn:{user.id}", style="success"),
            b("🔨 Ban", cb=f"modact:ban:{user.id}", style="danger"),
        ]]
    await send_menu(message, text, rows)


@Client.on_callback_query(filters.regex(r"^modact:(rmwarn|ban|unmute):(\d+)$"))
async def cb_mod_action(client: Client, query: CallbackQuery):
    _, act, uid_s = query.data.split(":")
    uid = int(uid_s)
    chat_id = query.message.chat.id
    _is_adm, rights = await get_user_rights(client, chat_id, query.from_user.id)
    if "can_restrict_members" not in rights:
        return await query.answer("❌ Aapke paas Restrict Members right nahi hai.", show_alert=True)
    try:
        if act == "rmwarn":
            await remove_last_warn(chat_id, uid)
            await edit_menu(query, f"✅ Last warning removed by {mention(query.from_user)}.")
        elif act == "ban":
            await do_ban(client, chat_id, uid)
            await edit_menu(query, f"🔨 User banned by {mention(query.from_user)}.")
        elif act == "unmute":
            await do_unmute(client, chat_id, uid)
            await edit_menu(query, f"🔊 User unmuted by {mention(query.from_user)}.")
    except Exception as e:
        return await query.answer(f"❌ {str(e)[:120]}", show_alert=True)
    await query.answer("Done ✅")


@Client.on_message(filters.command(["warn", "dwarn", "swarn"]) & ~filters.private & can_restrict_filter)
async def cmd_warn(client: Client, message: Message):
    user, reason = await get_target_user(client, message)
    if not user:
        return await message.reply(await _(message.chat.id, "general.no_user"))
    if user.id in cfg.OWNER_ID or user.id in await get_sudos():
        return await message.reply(await _(message.chat.id, "warning.cant_warn_admin"))
    try:
        m = await client.get_chat_member(message.chat.id, user.id)
        if is_admin_status(m.status):
            return await message.reply(await _(message.chat.id, "warning.cant_warn_admin"))
    except Exception:
        pass
    cmd = message.command[0]
    if cmd == "dwarn" and message.reply_to_message:
        await message.reply_to_message.delete()
    if cmd == "swarn":
        await message.delete()
    settings = await get_warn_settings(message.chat.id)
    count = await add_warn(message.chat.id, user.id, reason or "No reason")
    await apply_warn_action(client, message, user, count, settings, reason or "No reason")


@Client.on_message(filters.command("warns") & ~filters.private)
async def cmd_warns(client: Client, message: Message):
    user, reason = await get_target_user(client, message)
    if not user:
        user = message.from_user
    warns = await get_warns(message.chat.id, user.id)
    settings = await get_warn_settings(message.chat.id)
    if not warns:
        return await message.reply(await _(message.chat.id, "warning.no_warns", name=mention(user)))
    lines = [f"{i+1}. {w}" for i, w in enumerate(warns)]
    await message.reply(await _(message.chat.id, "warning.warns_list",
                                name=mention(user), count=len(warns),
                                limit=settings["limit"], list="\n".join(lines)))


@Client.on_message(filters.command("rmwarn") & ~filters.private & can_restrict_filter)
async def cmd_rmwarn(client: Client, message: Message):
    user, reason = await get_target_user(client, message)
    if not user:
        return await message.reply(await _(message.chat.id, "general.no_user"))
    await remove_last_warn(message.chat.id, user.id)
    await message.reply(await _(message.chat.id, "warning.removed", name=mention(user)))


@Client.on_message(filters.command("resetwarn") & ~filters.private & can_restrict_filter)
async def cmd_resetwarn(client: Client, message: Message):
    user, reason = await get_target_user(client, message)
    if not user:
        return await message.reply(await _(message.chat.id, "general.no_user"))
    await reset_warns(message.chat.id, user.id)
    await message.reply(await _(message.chat.id, "warning.reset", name=mention(user)))


@Client.on_message(filters.command("resetallwarns") & ~filters.private & can_restrict_filter)
async def cmd_resetallwarns(client: Client, message: Message):
    await reset_all_warns(message.chat.id)
    await message.reply(await _(message.chat.id, "warning.reset_all"))


@Client.on_message(filters.command("warnings") & ~filters.private)
async def cmd_warn_settings(client: Client, message: Message):
    s = await get_warn_settings(message.chat.id)
    await message.reply(await _(message.chat.id, "warning.settings",
                                limit=s["limit"], mode=s["mode"],
                                time=s["time"] or "Never"))


@Client.on_message(filters.command("warnmode") & ~filters.private & can_change_info_filter)
async def cmd_warnmode(client: Client, message: Message):
    valid = ("ban", "mute", "kick", "tban", "tmute")
    args = message.text.split(None, 1)
    if len(args) < 2:
        s = await get_warn_settings(message.chat.id)
        return await message.reply(f"Current: <b>{s['mode']}</b>")
    if args[1].lower() not in valid:
        return await message.reply(f"Options: <code>{'</code> | <code>'.join(valid)}</code>")
    await set_chat_setting(message.chat.id, "warn_mode", args[1].lower())
    await message.reply(await _(message.chat.id, "warning.mode_set", mode=args[1].lower()))


@Client.on_message(filters.command("warnlimit") & ~filters.private & can_change_info_filter)
async def cmd_warnlimit(client: Client, message: Message):
    args = message.text.split(None, 1)
    if len(args) < 2:
        s = await get_warn_settings(message.chat.id)
        return await message.reply(f"Current limit: <b>{s['limit']}</b>")
    if not args[1].isdigit():
        return await message.reply("❌ Provide a valid number.")
    await set_chat_setting(message.chat.id, "warn_limit", int(args[1]))
    await message.reply(await _(message.chat.id, "warning.limit_set", limit=args[1]))


@Client.on_message(filters.command("warntime") & ~filters.private & can_change_info_filter)
async def cmd_warntime(client: Client, message: Message):
    args = message.text.split(None, 1)
    if len(args) < 2:
        s = await get_warn_settings(message.chat.id)
        return await message.reply(f"Current expiry: <b>{s['time'] or 'Never'}</b>")
    val = args[1].lower()
    if val in ("off", "no"):
        await set_chat_setting(message.chat.id, "warn_time", None)
        return await message.reply(await _(message.chat.id, "warning.time_off"))
    if not parse_time(val):
        return await message.reply("❌ Invalid time. Example: <code>4w</code> <code>3d</code> <code>1h</code>")
    await set_chat_setting(message.chat.id, "warn_time", val)
    await message.reply(await _(message.chat.id, "warning.time_set", time=val))
