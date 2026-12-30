# ╔══════════════════════════════════════════╗
# ║      Miss Cherry - NightMode Module      ║
# ╚══════════════════════════════════════════╝
#
#   /nightmode on [23:00] [07:00]   auto-lock chat at night, restore in morning
#   /nightmode off                  disable nightmode
#   /nightmode tz <Zone>            e.g. Asia/Kolkata, UTC
#   /nightmode                      show current status

import asyncio
import datetime
import re
from zoneinfo import ZoneInfo

from pyrogram import Client, filters
from pyrogram.types import ChatPermissions, Message

from core.database import get_active_nightmodes, get_nightmode, set_nightmode
from core.filters import can_change_info_filter
from core.logger import logger

_TIME_RX = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
_scheduler_task = None


def _in_window(now_min: int, start_min: int, end_min: int) -> bool:
    if start_min == end_min:
        return False
    if start_min < end_min:
        return start_min <= now_min < end_min
    return now_min >= start_min or now_min < end_min


def _to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


async def _apply_night_state(client: Client, doc: dict, lock: bool):
    chat_id = doc["_id"]
    try:
        if lock:
            chat = await client.get_chat(chat_id)
            p = chat.permissions
            saved = {
                "can_send_messages": getattr(p, "can_send_messages", True),
                "can_send_other_messages": getattr(p, "can_send_other_messages", True),
                "can_add_web_page_previews": getattr(p, "can_add_web_page_previews", True),
                "can_send_polls": getattr(p, "can_send_polls", True),
            } if p else {}
            await client.set_chat_permissions(chat_id, ChatPermissions())
            await set_nightmode(chat_id, {"locked": True, "saved_perms": saved})
            await client.send_message(
                chat_id,
                f"🌙 <b>Night Mode Active</b> ({doc.get('start')} – {doc.get('end')})\n"
                "Group chat subah tak lock kar di gayi hai. Good night! ✨"
            )
        else:
            saved = doc.get("saved_perms") or {}
            perms = ChatPermissions(
                can_send_messages=saved.get("can_send_messages", True),
                can_send_other_messages=saved.get("can_send_other_messages", True),
                can_add_web_page_previews=saved.get("can_add_web_page_previews", True),
                can_send_polls=saved.get("can_send_polls", True),
            )
            await client.set_chat_permissions(chat_id, perms)
            await set_nightmode(chat_id, {"locked": False})
            await client.send_message(
                chat_id,
                "☀️ <b>Good Morning!</b> Night Mode khatam — group chat ab open hai!"
            )
    except Exception as e:
        logger.debug(f"[NightMode] toggle failed for {chat_id} (lock={lock}): {e!r}")
        await set_nightmode(chat_id, {"locked": lock})


async def _nightmode_loop(client: Client):
    while True:
        try:
            docs = await get_active_nightmodes()
            for doc in docs:
                tz_name = doc.get("tz", "Asia/Kolkata")
                try:
                    tz = ZoneInfo(tz_name)
                except Exception:
                    tz = ZoneInfo("UTC")
                now = datetime.datetime.now(tz)
                now_min = now.hour * 60 + now.minute
                should_lock = _in_window(
                    now_min,
                    _to_min(doc.get("start", "23:00")),
                    _to_min(doc.get("end", "07:00")),
                )
                is_locked = bool(doc.get("locked", False))
                if should_lock and not is_locked:
                    await _apply_night_state(client, doc, True)
                elif not should_lock and is_locked:
                    await _apply_night_state(client, doc, False)
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning(f"[NightMode] loop error: {e!r}")
        await asyncio.sleep(60)


def start_nightmode_scheduler(client: Client):
    global _scheduler_task
    if _scheduler_task is None or _scheduler_task.done():
        _scheduler_task = asyncio.create_task(_nightmode_loop(client))


def stop_nightmode_scheduler():
    global _scheduler_task
    if _scheduler_task and not _scheduler_task.done():
        _scheduler_task.cancel()
        _scheduler_task = None


@Client.on_message(filters.command("nightmode") & ~filters.private & can_change_info_filter)
async def cmd_nightmode(client: Client, message: Message):
    start_nightmode_scheduler(client)
    chat_id = message.chat.id
    args = (message.text or "").split()[1:]
    doc = await get_nightmode(chat_id)

    if not args:
        return await message.reply(
            f"🌙 <b>Night Mode:</b> {'ON ✅' if doc.get('enabled') else 'OFF ❌'}\n"
            f"• <b>Window:</b> <code>{doc.get('start', '23:00')}</code> – <code>{doc.get('end', '07:00')}</code>\n"
            f"• <b>Timezone:</b> <code>{doc.get('tz', 'Asia/Kolkata')}</code>\n\n"
            "Usage: <code>/nightmode on 23:00 07:00</code> | <code>/nightmode off</code> | <code>/nightmode tz Asia/Kolkata</code>"
        )

    sub = args[0].lower()
    if sub in ("off", "no", "disable"):
        await set_nightmode(chat_id, {"enabled": False, "locked": False})
        return await message.reply("✅ Night Mode <b>OFF</b>.")

    if sub == "tz":
        if len(args) < 2:
            return await message.reply("Usage: <code>/nightmode tz Asia/Kolkata</code>")
        try:
            ZoneInfo(args[1])
        except Exception:
            return await message.reply("❌ Invalid timezone. Example: <code>Asia/Kolkata</code> or <code>UTC</code>.")
        await set_nightmode(chat_id, {"tz": args[1]})
        return await message.reply(f"✅ Night Mode timezone set to <code>{args[1]}</code>.")

    if sub in ("on", "yes", "enable"):
        start = args[1] if len(args) > 1 else doc.get("start", "23:00")
        end = args[2] if len(args) > 2 else doc.get("end", "07:00")
        if not (_TIME_RX.match(start) and _TIME_RX.match(end)):
            return await message.reply("❌ Time format galat hai. Example: <code>/nightmode on 23:00 07:00</code>")
        await set_nightmode(chat_id, {
            "enabled": True,
            "start": start,
            "end": end,
            "tz": doc.get("tz", "Asia/Kolkata"),
        })
        return await message.reply(
            f"🌙 Night Mode <b>ON</b> (<code>{start}</code> – <code>{end}</code>, TZ: <code>{doc.get('tz', 'Asia/Kolkata')}</code>)."
        )

    await message.reply("Usage: <code>/nightmode on [23:00] [07:00]</code> | <code>/nightmode off</code> | <code>/nightmode tz Zone</code>")
