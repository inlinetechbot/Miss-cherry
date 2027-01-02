# ╔══════════════════════════════════════════╗
# ║   Miss Cherry - Interactive /settings    ║
# ║   Rich Message Dashboard + Bot API 10.3  ║
# ╚══════════════════════════════════════════╝

from html import escape

from pyrogram import Client, filters
from pyrogram.types import CallbackQuery, Message

from core import chatmind
from core.compat import is_admin_status
from core.database import (
    get_antiraid, get_chat_settings, get_chatbot, get_flood,
    get_greeting, get_language, get_locks, set_antiraid,
    set_chat_setting, set_chatbot, set_flood, set_greeting, set_language,
)
from core.filters import can_change_info_filter, get_user_rights
from modules.locks import LOCK_TYPES
from utils.rich import (
    b, blocknote, details, divider, edit_menu, heading, pullquote, send_menu, table,
)


async def _bot_rights(client: Client, chat_id: int) -> tuple:
    """Returns (can_delete, can_restrict)."""
    try:
        me = client.me or await client.get_me()
        m = await client.get_chat_member(chat_id, me.id)
        priv = getattr(m, "privileges", None)
        if not is_admin_status(m.status) or not priv:
            return False, False
        return bool(getattr(priv, "can_delete_messages", False)), bool(getattr(priv, "can_restrict_members", False))
    except Exception:
        return False, False


async def _require_admin(client: Client, query: CallbackQuery) -> bool:
    _is_adm, rights = await get_user_rights(client, query.message.chat.id, query.from_user.id)
    if "can_change_info" not in rights:
        await query.answer("❌ Sirf 'Change Group Info' right wale admin settings badal sakte hain.", show_alert=True)
        return False
    return True


def _pill(val: bool) -> str:
    return "✅" if val else "❌"


def _style(val: bool) -> str:
    return "success" if val else "danger"


async def _main_view(client: Client, chat_id: int, title: str):
    st = await get_chat_settings(chat_id)
    greet = await get_greeting(chat_id)
    flood = await get_flood(chat_id)
    raid = await get_antiraid(chat_id)
    bot_on = await get_chatbot(chat_id)
    locks = await get_locks(chat_id)
    lang = (await get_language(chat_id)).upper()
    can_del, can_res = await _bot_rights(client, chat_id)

    welcome_on = bool(greet.get("welcome_enabled", True))
    captcha_on = bool(st.get("captcha", False))
    flood_on = bool(flood.get("limit") or flood.get("timer_count"))
    raid_on = bool(raid.get("enabled", False))
    bio_on = bool(st.get("bioscan", False))
    abuse_on = bool(st.get("abusescan", False))
    clean_svc = bool(st.get("clean_service", False))
    sticker_on = bool(st.get("sticker_reply", True))
    reports_on = bool(greet.get("reports_enabled", True))
    locks_cnt = sum(1 for t in LOCK_TYPES if locks.get(t))

    perm_note = ""
    if not can_del or not can_res:
        missing = []
        if not can_del:
            missing.append("Delete Messages")
        if not can_res:
            missing.append("Restrict Members")
        perm_note = "\n" + blocknote(
            f"<b>Missing Bot Rights:</b> {', '.join(missing)}\nGrant these permissions to unlock disabled toggles.",
            expandable=True,
        )

    text = (
        heading(f"⚙️ Group Settings — {escape(title or 'Group')}", level=2) + "\n"
        + pullquote("Tap any button below to toggle or configure a module.") + "\n"
        + divider()
        + perm_note
    )

    rows = [
        [
            b(f"{_pill(welcome_on)} Welcome", cb="cfg:tog:welcome", style=_style(welcome_on)),
            b(f"{_pill(captcha_on)} Captcha", cb="cfg:page:captcha", style=_style(captcha_on)),
        ],
        [
            b(f"{_pill(flood_on)} Antiflood", cb="cfg:tog:flood", style=_style(flood_on)),
            b(f"{_pill(raid_on)} Antiraid", cb="cfg:tog:raid", style=_style(raid_on), disabled=not can_res),
        ],
        [
            b(f"{_pill(bio_on)} BioScan", cb="cfg:tog:bio", style=_style(bio_on), disabled=not can_del),
            b(f"{_pill(abuse_on)} AbuseScan", cb="cfg:tog:abuse", style=_style(abuse_on), disabled=not can_del),
        ],
        [
            b(f"{_pill(bot_on)} Chatbot", cb="cfg:page:chatbot", style=_style(bot_on)),
            b(f"🔒 Locks ({locks_cnt})", cb="cfg:page:locks", style="primary"),
        ],
        [
            b(f"{_pill(clean_svc)} CleanService", cb="cfg:tog:svc", style=_style(clean_svc), disabled=not can_del),
            b(f"{_pill(sticker_on)} Stickers", cb="cfg:tog:sticker", style=_style(sticker_on)),
        ],
        [
            b(f"{_pill(reports_on)} Reports", cb="cfg:tog:reports", style=_style(reports_on)),
            b(f"🌐 Lang: {lang}", cb="cfg:page:lang", style="primary"),
        ],
        [b("✖️ Close", cb="close", style="danger", icon="close")],
    ]
    return text, rows


async def _chatbot_view(chat_id: int):
    on = await get_chatbot(chat_id)
    flags = await chatmind.get_flags(chat_id)
    text = (
        heading("🤖 Chatbot Settings", level=3) + "\n"
        + pullquote("Human-like AI chat with memory & group style learning.") + "\n"
        + table(
            ["Feature", "State"],
            [
                ["Chatbot", "ON ✅" if on else "OFF ❌"],
                ["Roast Mode", "ON ✅" if flags["roast"] else "OFF ❌"],
                ["Flirty Mode", "ON ✅" if flags["flirt"] else "OFF ❌"],
                ["Memory", "ON ✅" if flags["memory"] else "OFF ❌"],
                ["Style Learning", "ON ✅" if flags["style"] else "OFF ❌"],
            ],
        )
    )
    rows = [
        [b(f"{_pill(on)} Chatbot", cb="cfg:bot:main", style=_style(on))],
        [
            b(f"{_pill(flags['roast'])} Roast", cb="cfg:bot:roast", style=_style(flags["roast"])),
            b(f"{_pill(flags['flirt'])} Flirt", cb="cfg:bot:flirt", style=_style(flags["flirt"])),
        ],
        [
            b(f"{_pill(flags['memory'])} Memory", cb="cfg:bot:memory", style=_style(flags["memory"])),
            b(f"{_pill(flags['style'])} Style", cb="cfg:bot:style", style=_style(flags["style"])),
        ],
        [b("◀️ Back", cb="cfg:main", style="primary", icon="back"), b("✖️ Close", cb="close", style="danger", icon="close")],
    ]
    return text, rows


async def _captcha_view(client: Client, chat_id: int):
    st = await get_chat_settings(chat_id)
    on = bool(st.get("captcha", False))
    mode = st.get("captcha_mode", "button")
    kick_secs = int(st.get("captcha_kick", 0) or 0)
    eph = bool(st.get("captcha_ephemeral", False))
    can_del, _ = await _bot_rights(client, chat_id)

    text = (
        heading("🔐 Captcha Settings", level=3) + "\n"
        + table(
            ["Option", "Value"],
            [
                ["Status", "ON ✅" if on else "OFF ❌"],
                ["Mode", f"<code>{mode}</code>"],
                ["Timeout Auto-Kick", f"<code>{f'{kick_secs}s' if kick_secs else 'OFF'}</code>"],
                ["Ephemeral Delivery", "ON ✅" if eph else "OFF ❌"],
            ],
        ) + "\n"
        + details("How Captcha Modes Work", "• <b>Button</b>: Video/text Yes-No tap\n• <b>Math</b>: Quick arithmetic quiz\n• <b>Emoji</b>: Match the target emoji")
    )
    rows = [
        [b(f"{_pill(on)} Captcha", cb="cfg:cap:tog", style=_style(on), disabled=not can_del)],
        [
            b(f"{'● ' if mode == 'button' else ''}Button", cb="cfg:cap:mode:button", style="success" if mode == "button" else "primary"),
            b(f"{'● ' if mode == 'math' else ''}Math", cb="cfg:cap:mode:math", style="success" if mode == "math" else "primary"),
            b(f"{'● ' if mode == 'emoji' else ''}Emoji", cb="cfg:cap:mode:emoji", style="success" if mode == "emoji" else "primary"),
        ],
        [
            b(f"{_pill(bool(kick_secs))} 2m Kick", cb="cfg:cap:kick", style=_style(bool(kick_secs))),
            b(f"{_pill(eph)} Ephemeral", cb="cfg:cap:eph", style=_style(eph)),
        ],
        [b("◀️ Back", cb="cfg:main", style="primary", icon="back"), b("✖️ Close", cb="close", style="danger", icon="close")],
    ]
    return text, rows


async def _locks_view(chat_id: int):
    locks = await get_locks(chat_id)
    active = [t for t in LOCK_TYPES if locks.get(t)]
    lines = ", ".join(f"<code>{t}</code>" for t in active) if active else "None"
    text = (
        heading("🔒 Group Locks", level=3) + "\n"
        + blocknote(f"<b>Active ({len(active)}):</b> {lines}", expandable=len(active) > 6) + "\n"
        + pullquote("Use /lock <type> or quick-toggle common locks below.")
    )
    quick = ("url", "invite", "forward", "sticker", "gif", "bots", "channel", "rtl")
    rows = []
    for i in range(0, len(quick), 2):
        rows.append([
            b(f"{_pill(bool(locks.get(t)))} {t.title()}", cb=f"cfg:lock:{t}", style=_style(bool(locks.get(t))))
            for t in quick[i:i + 2]
        ])
    rows.append([b("◀️ Back", cb="cfg:main", style="primary", icon="back"), b("✖️ Close", cb="close", style="danger", icon="close")])
    return text, rows


async def _lang_view(chat_id: int):
    cur = (await get_language(chat_id)).lower()
    langs = [("🇬🇧 English", "en"), ("🇮🇳 हिन्दी", "hi"), ("🇮🇳 Bhojpuri", "bh"),
             ("🇮🇳 தமிழ்", "ta"), ("🇸🇦 العربية", "ar"), ("🇷🇺 Русский", "ru")]
    rows = [
        [b(f"{'● ' if cur == c else ''}{n}", cb=f"cfg:lang:{c}", style="success" if cur == c else "primary")
         for n, c in langs[i:i + 2]]
        for i in range(0, len(langs), 2)
    ]
    rows.append([b("◀️ Back", cb="cfg:main", style="primary", icon="back"), b("✖️ Close", cb="close", style="danger", icon="close")])
    return f"🌐 <b>Group Language:</b> <code>{cur.upper()}</code>\n\nChoose a language:", rows


@Client.on_message(filters.command("settings") & ~filters.private & can_change_info_filter)
async def cmd_settings(client: Client, message: Message):
    text, rows = await _main_view(client, message.chat.id, message.chat.title)
    await send_menu(message, text, rows)


@Client.on_callback_query(filters.regex(r"^cfg:"))
async def cb_settings(client: Client, query: CallbackQuery):
    if not await _require_admin(client, query):
        return
    chat_id = query.message.chat.id
    title = query.message.chat.title or "Group"
    parts = query.data.split(":")
    action = parts[1]

    if action == "main":
        text, rows = await _main_view(client, chat_id, title)
        await edit_menu(query, text, rows)
        return await query.answer()

    if action == "page":
        sub = parts[2]
        if sub == "chatbot":
            text, rows = await _chatbot_view(chat_id)
        elif sub == "captcha":
            text, rows = await _captcha_view(client, chat_id)
        elif sub == "locks":
            text, rows = await _locks_view(chat_id)
        elif sub == "lang":
            text, rows = await _lang_view(chat_id)
        else:
            return await query.answer()
        await edit_menu(query, text, rows)
        return await query.answer()

    if action == "tog":
        what = parts[2]
        can_del, can_res = await _bot_rights(client, chat_id)
        if what == "welcome":
            cur = bool((await get_greeting(chat_id)).get("welcome_enabled", True))
            await set_greeting(chat_id, "welcome_enabled", not cur)
        elif what == "flood":
            cur = await get_flood(chat_id)
            if cur.get("limit") or cur.get("timer_count"):
                await set_flood(chat_id, 0)
            else:
                await set_flood(chat_id, 5)
        elif what == "raid":
            if not can_res:
                return await query.answer("❌ Bot ko Restrict Members right dein.", show_alert=True)
            cur = bool((await get_antiraid(chat_id)).get("enabled", False))
            await set_antiraid(chat_id, not cur)
        elif what in ("bio", "abuse"):
            if not can_del:
                return await query.answer("❌ Bot ko Delete Messages right dein.", show_alert=True)
            key = "bioscan" if what == "bio" else "abusescan"
            cur = bool((await get_chat_settings(chat_id)).get(key, False))
            await set_chat_setting(chat_id, key, not cur)
        elif what == "svc":
            if not can_del:
                return await query.answer("❌ Bot ko Delete Messages right dein.", show_alert=True)
            cur = bool((await get_chat_settings(chat_id)).get("clean_service", False))
            await set_chat_setting(chat_id, "clean_service", not cur)
        elif what == "sticker":
            cur = bool((await get_chat_settings(chat_id)).get("sticker_reply", True))
            await set_chat_setting(chat_id, "sticker_reply", not cur)
        elif what == "reports":
            cur = bool((await get_greeting(chat_id)).get("reports_enabled", True))
            await set_greeting(chat_id, "reports_enabled", not cur)
        text, rows = await _main_view(client, chat_id, title)
        await edit_menu(query, text, rows)
        return await query.answer("Updated ✅")

    if action == "bot":
        sub = parts[2]
        if sub == "main":
            await set_chatbot(chat_id, not await get_chatbot(chat_id))
        elif sub in ("roast", "flirt", "memory", "style"):
            flags = await chatmind.get_flags(chat_id)
            await chatmind.set_flag(chat_id, sub, not flags[sub])
        text, rows = await _chatbot_view(chat_id)
        await edit_menu(query, text, rows)
        return await query.answer("Updated ✅")

    if action == "cap":
        sub = parts[2]
        if sub == "tog":
            can_del, _ = await _bot_rights(client, chat_id)
            if not can_del:
                return await query.answer("❌ Bot ko Delete Messages right dein.", show_alert=True)
            cur = bool((await get_chat_settings(chat_id)).get("captcha", False))
            await set_chat_setting(chat_id, "captcha", not cur)
        elif sub == "mode":
            await set_chat_setting(chat_id, "captcha_mode", parts[3])
        elif sub == "kick":
            cur = int((await get_chat_settings(chat_id)).get("captcha_kick", 0) or 0)
            await set_chat_setting(chat_id, "captcha_kick", 0 if cur else 120)
        elif sub == "eph":
            cur = bool((await get_chat_settings(chat_id)).get("captcha_ephemeral", False))
            await set_chat_setting(chat_id, "captcha_ephemeral", not cur)
        text, rows = await _captcha_view(client, chat_id)
        await edit_menu(query, text, rows)
        return await query.answer("Updated ✅")

    if action == "lock":
        ltype = parts[2]
        if ltype in LOCK_TYPES:
            from core.database import set_lock
            cur = bool((await get_locks(chat_id)).get(ltype, False))
            await set_lock(chat_id, ltype, not cur)
        text, rows = await _locks_view(chat_id)
        await edit_menu(query, text, rows)
        return await query.answer("Updated ✅")

    if action == "lang":
        await set_language(chat_id, parts[2])
        text, rows = await _lang_view(chat_id)
        await edit_menu(query, text, rows)
        return await query.answer("Language updated ✅")


@Client.on_callback_query(filters.regex("^noop$"))
async def cb_noop(client: Client, query: CallbackQuery):
    await query.answer()
