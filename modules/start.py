# ╔══════════════════════════════════════════╗
# ║      Miss Cherry - Start Module          ║
# ╚══════════════════════════════════════════╝

import re
from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery
from core.config import cfg
from core.compat import enum_name
from core.translator import _
from core.database import set_language, get_language, save_chat, save_user
from utils.helpers import mention
from utils.keyboard import (
    start_kb, start_rows, help_rows, info_rows, lang_rows, back_close_rows
)
from utils.rich import send_menu, edit_menu
from core.logger import logger
from utils.log_reporter import log_bot_started


# ══════════════════════════════════════════════
#  /start
# ══════════════════════════════════════════════

def _photo(query):
    """START_IMG is used in private chat menus only (same as before)."""
    return cfg.START_IMG if enum_name(query.message.chat.type) == "private" else None


HELP_TITLE = (
    "<h2>📚 Miss Cherry Help Menu</h2>\n"
    "<aside>Choose any module below to view commands and usage.<cite>Miss Cherry 🍒 · Bot API 10.x UI</cite></aside>\n"
    "<hr/>"
)


@Client.on_message(filters.command("start") & filters.private)
async def start_private(client: Client, message: Message):
    user = message.from_user
    await save_user(user.id, user.username)
    text = await _(0, "start.welcome", name=mention(user))
    # START_IMG is shown inside the Rich Message (needs an http/https URL)
    await send_menu(message, text, start_rows(), photo=cfg.START_IMG or None)


@Client.on_message(filters.command("start") & ~filters.private)
async def start_group(client: Client, message: Message):
    try:
        user = message.from_user
        await save_chat(message.chat.id, message.chat.title)
        if user:
            await save_user(user.id, user.username)
        await log_bot_started(client, message)
        text = await _(message.chat.id, "start.group_welcome",
                       name=mention(user) if user else "")
        await send_menu(message, text, start_rows())
    except Exception as e:
        logger.error(f"start_group failed: {e!r}")


# ══════════════════════════════════════════════
#  /help
# ══════════════════════════════════════════════

@Client.on_message(filters.command("help"))
async def help_cmd(client: Client, message: Message):
    args = (message.text or "").split(None, 1)
    if len(args) > 1:
        mod = args[1].strip().lower()
        from modules.security import HELP_TEXTS as SEC_HELP
        text = HELP_TEXTS.get(mod) or SEC_HELP.get(mod)
        if text:
            return await send_menu(message, text, back_close_rows("help_menu"))
    await send_menu(message, HELP_TITLE, help_rows())


# ══════════════════════════════════════════════
#  CALLBACKS
# ══════════════════════════════════════════════

@Client.on_callback_query(filters.regex("^start_menu$"))
async def cb_start(client: Client, query: CallbackQuery):
    text = await _(0, "start.welcome", name=mention(query.from_user))
    await edit_menu(query, text, start_rows(), photo=_photo(query))


@Client.on_callback_query(filters.regex("^help_menu$"))
async def cb_help(client: Client, query: CallbackQuery):
    await edit_menu(query, HELP_TITLE, help_rows(), photo=_photo(query))


@Client.on_callback_query(filters.regex("^info_menu$"))
async def cb_info(client: Client, query: CallbackQuery):
    text = await _(query.message.chat.id, "info.title")
    await edit_menu(query, text, info_rows(), photo=_photo(query))


@Client.on_callback_query(filters.regex("^lang_menu$"))
async def cb_lang_menu(client: Client, query: CallbackQuery):
    chat_id = query.message.chat.id
    lang = (await get_language(chat_id)).upper()
    text = await _(chat_id, "language.current", lang=lang)
    await edit_menu(query, text, lang_rows(), photo=_photo(query))


@Client.on_callback_query(filters.regex(r"^setlang_(\w+)$"))
async def cb_setlang(client: Client, query: CallbackQuery):
    lang = query.data.split("_", 1)[1]
    chat_id = query.message.chat.id

    # In groups only admins holding "Change Group Info" may change the language.
    if query.message.chat.type.name not in ("PRIVATE", "BOT"):
        from core.filters import get_user_rights
        _is_admin, rights = await get_user_rights(client, chat_id, query.from_user.id)
        if "can_change_info" not in rights:
            return await query.answer(
                "❌ Sirf 'Change Group Info' right wale admin language badal sakte hain.",
                show_alert=True,
            )
    await set_language(chat_id, lang)
    text = await _(chat_id, "language.set", lang=lang.upper())
    await query.answer(re.sub(r"<[^>]+>", "", text), show_alert=False)
    new_text = await _(chat_id, "language.current", lang=lang.upper())
    await edit_menu(query, new_text, lang_rows(), photo=_photo(query))


@Client.on_callback_query(filters.regex("^close$"))
async def cb_close(client: Client, query: CallbackQuery):
    try:
        await query.message.delete()
    except Exception:
        await query.answer()


# ── Help module callbacks (Bot API 10.x Headings + Pullquotes + Expandable Blocknotes) ──
HELP_TEXTS = {
    "admin": """<h3>👮 Admin</h3>
<aside>Manage group admins, permissions &amp; anonymous admin behavior.</aside>
<blockquote expandable>• <code>/promote</code> — Promote a user (interactive rights)
• <code>/demote</code> — Demote a user
• <code>/adminlist</code> — Paginated list of all admins
• <code>/admincache</code> — Refresh admin cache
• <code>/anonadmin</code> &lt;on/off&gt; — Allow anonymous admins
• <code>/adminerror</code> &lt;on/off&gt; — Show error to normal users</blockquote>""",

    "antiflood": """<h3>🌊 Antiflood</h3>
<aside>Stop users from flooding the chat and auto-clean spam bursts.</aside>
<blockquote expandable>• <code>/flood</code> — View current settings
• <code>/setflood</code> &lt;number/off&gt; — Set message limit
• <code>/setfloodtimer</code> &lt;count&gt; &lt;time&gt; — Set timed flood
• <code>/floodmode</code> &lt;ban/mute/kick/tban/tmute&gt; — Set action
• <code>/clearflood</code> &lt;yes/no&gt; — Delete flood burst messages</blockquote>""",

    "antiraid": """<h3>🛡 AntiRaid</h3>
<aside>Protect your group from sudden join raids automatically.</aside>
<blockquote expandable>• <code>/antiraid</code> &lt;time/off&gt; — Toggle antiraid
• <code>/raidtime</code> &lt;time&gt; — Set raid duration
• <code>/raidactiontime</code> &lt;time&gt; — Set ban duration
• <code>/autoantiraid</code> &lt;number/off&gt; — Auto trigger</blockquote>""",

    "approval": """<h3>✅ Approval</h3>
<aside>Trust selected members so locks, antiflood &amp; scans skip them.</aside>
<blockquote expandable>• <code>/approval</code> — Check approval status
• <code>/approve</code> — Approve a user
• <code>/unapprove</code> — Unapprove a user
• <code>/approved</code> — List approved users
• <code>/unapproveall</code> — Remove all approvals</blockquote>""",

    "bans": """<h3>🔨 Bans &amp; Mutes</h3>
<aside>Ban, temp-ban, mute, temp-mute, and kick rule breakers.</aside>
<blockquote expandable>• <code>/ban</code> <code>/dban</code> <code>/sban</code> — Ban user
• <code>/tban</code> &lt;time&gt; — Temp ban
• <code>/unban</code> — Unban user
• <code>/mute</code> <code>/dmute</code> <code>/smute</code> — Mute user
• <code>/tmute</code> &lt;time&gt; — Temp mute
• <code>/unmute</code> — Unmute user
• <code>/kick</code> <code>/dkick</code> <code>/skick</code> — Kick user
• <code>/kickme</code> — Kick yourself</blockquote>""",

    "blocklist": """<h3>🚫 Blocklist</h3>
<aside>Block specific words &amp; wildcard patterns (<code>?</code> <code>*</code> <code>**</code>).</aside>
<blockquote expandable>• <code>/addblocklist</code> &lt;trigger&gt; — Add trigger
• <code>/rmblocklist</code> &lt;trigger&gt; — Remove trigger
• <code>/unblocklistall</code> — Clear all (creator only)
• <code>/blocklist</code> — Paginated list of triggers
• <code>/blocklistmode</code> &lt;mode&gt; — Set action
• <code>/blocklistdelete</code> &lt;yes/no&gt; — Delete messages
• <code>/setblocklistreason</code> &lt;reason&gt; — Set reason</blockquote>""",

    "filters": """<h3>🔍 Filters</h3>
<aside>Auto-reply to trigger words with text, media or stickers.</aside>
<blockquote expandable>• <code>/filter</code> &lt;trigger&gt; &lt;reply&gt; — Add filter
• <code>/filters</code> — Paginated list of filters
• <code>/stop</code> &lt;trigger&gt; — Remove filter
• <code>/stopall</code> — Remove all filters</blockquote>""",

    "greetings": """<h3>👋 Greetings</h3>
<aside>Rich welcome &amp; goodbye cards with photo/video &amp; coloured buttons.</aside>
<blockquote expandable>• <code>/welcome</code> &lt;yes/no&gt; — Toggle welcome
• <code>/goodbye</code> &lt;yes/no&gt; — Toggle goodbye
• <code>/setwelcome</code> &lt;text&gt; — Set welcome message
• <code>/resetwelcome</code> — Reset welcome
• <code>/setgoodbye</code> &lt;text&gt; — Set goodbye message
• <code>/resetgoodbye</code> — Reset goodbye
• <code>/cleanwelcome</code> &lt;yes/no&gt; — Auto-delete old welcomes

<b>Fillings:</b> <code>{mention}</code> <code>{first}</code> <code>{username}</code> <code>{chatname}</code> <code>{id}</code></blockquote>""",

    "language": """<h3>🌐 Language</h3>
<aside>Switch bot reply language for your group (6 locales supported).</aside>
<blockquote>🇬🇧 EN • 🇮🇳 HI • 🇮🇳 BH • 🇮🇳 TA • 🇸🇦 AR • 🇷🇺 RU</blockquote>
<blockquote expandable>• <code>/setlang</code> &lt;lang&gt; — Set language</blockquote>""",

    "pin": """<h3>📌 Pin</h3>
<aside>Pin, unpin, and protect linked channel posts.</aside>
<blockquote expandable>• <code>/pinned</code> — Get pinned message
• <code>/pin</code> — Pin replied message
• <code>/permapin</code> &lt;text&gt; — Pin custom message
• <code>/unpin</code> — Unpin message
• <code>/unpinall</code> — Unpin all
• <code>/antichannelpin</code> &lt;yes/no&gt; — Stop auto-pin
• <code>/cleanlinked</code> &lt;yes/no&gt; — Delete linked channel messages</blockquote>""",

    "purge": """<h3>🗑 Purge</h3>
<aside>Fast-delete multiple messages at once.</aside>
<blockquote expandable>• <code>/purge</code> — Delete from reply to now
• <code>/purge &lt;X&gt;</code> — Delete X messages (max 1000)
• <code>/spurge</code> — Silent purge
• <code>/del</code> — Delete replied message
• <code>/purgefrom</code> — Mark start point
• <code>/purgeto</code> — Delete from start to here</blockquote>""",

    "report": """<h3>🚨 Report</h3>
<aside>Let group members alert admins about spam or rule-breakers.</aside>
<blockquote expandable>• <code>/report</code> (reply) or <code>@admin</code> — Report message
• <code>/reports</code> &lt;yes/no&gt; — Enable/disable reports (admin)</blockquote>""",

    "rules": """<h3>📜 Rules</h3>
<aside>Set and share clear group rules (public or in private DM).</aside>
<blockquote expandable>• <code>/rules</code> — View rules
• <code>/setrules</code> &lt;text&gt; — Set rules (admin)
• <code>/resetrules</code> — Reset rules (admin)
• <code>/privaterules</code> &lt;yes/no&gt; — Send rules in PM (admin)</blockquote>""",

    "warning": """<h3>⚠️ Warnings</h3>
<aside>Keep members in check with auto-expiring warnings &amp; quick action cards.</aside>
<blockquote expandable>• <code>/warn</code> &lt;reason&gt; — Warn a user
• <code>/dwarn</code> — Warn + delete message
• <code>/swarn</code> — Silent warn
• <code>/warns</code> — View user's warnings
• <code>/rmwarn</code> — Remove last warning
• <code>/resetwarn</code> — Reset user warnings
• <code>/resetallwarns</code> — Reset all warnings
• <code>/warnmode</code> &lt;mode&gt; — Set warn action
• <code>/warnlimit</code> &lt;number&gt; — Set warn limit
• <code>/warntime</code> &lt;time&gt; — Set warn expiry</blockquote>""",

    "sudo": """<h3>🔑 Sudo</h3>
<aside>Grant trusted users owner-level access across the bot.</aside>
<blockquote expandable>• <code>/addsudo</code> — Add sudo user
• <code>/rmsudo</code> — Remove sudo user
• <code>/sudolist</code> — List all sudo users</blockquote>""",

    "chatbot": """<h3>🤖 Chatbot (AI + Style Learning)</h3>
<aside>Human-like Hinglish AI companion with memory &amp; group style learning.</aside>
<blockquote expandable>• <code>/chatbot on</code> | <code>off</code> — Enable / Disable
• <code>/chatbot roast|flirt|memory|style on|off</code> — Modes
• <code>/mymemory</code> | <code>/forgetme</code> — User memory &amp; style
• <code>/dmchat on|off</code> — Public DM chat (owner)

<b>Smart Logic:</b>
• Direct message → Miss Cherry replies 🍒
• Reply to another user → Miss Cherry stays silent 🤫
• Learns group vibe &amp; remembers your name/facts! 🧠</blockquote>""",

    "settings": """<h3>⚙️ Settings &amp; Stickers</h3>
<aside>Interactive Rich control panel for group admins.</aside>
<blockquote expandable>• <code>/settings</code> — Open interactive Rich settings panel
• <code>/stickerreply on|off</code> — Toggle sticker replies in this group</blockquote>""",

    "locks": """<h3>🔒 Locks</h3>
<aside>Block unwanted links, media, forwards, bots &amp; spam automatically.</aside>
<blockquote expandable>• <code>/lock &lt;type ...&gt;</code> — Lock types (or <code>all</code>)
• <code>/unlock &lt;type ...&gt;</code> — Unlock types
• <code>/locks</code> — View active locks
• <code>/locktypes</code> — List all 16 lock types</blockquote>""",

    "notes": """<h3>📝 Notes</h3>
<aside>Save reusable text, media &amp; coloured button notes.</aside>
<blockquote expandable>• <code>/save &lt;name&gt; &lt;text&gt;</code> — Save note (supports media &amp; <code>Button:</code>)
• <code>/get &lt;name&gt;</code> or <code>#name</code> — Fetch note
• <code>/notes</code> — Paginated list of notes
• <code>/clear &lt;name&gt;</code> | <code>/clearall</code> — Delete notes
• <code>/privatenotes on|off</code> — Send notes in DM</blockquote>""",

    "federation": """<h3>🌐 Federation</h3>
<aside>Sync bans automatically across multiple connected groups.</aside>
<blockquote expandable>• <code>/newfed &lt;name&gt;</code> | <code>/delfed</code> — Create / delete fed
• <code>/joinfed &lt;id&gt;</code> | <code>/leavefed</code> | <code>/fedinfo</code>
• <code>/fban &lt;user&gt; [reason]</code> | <code>/funban &lt;user&gt;</code>
• <code>/fbanlist</code> — Paginated fed-banned users</blockquote>""",

    "nightmode": """<h3>🌙 Night Mode</h3>
<aside>Auto-lock group chat at night &amp; restore permissions in the morning.</aside>
<blockquote expandable>• <code>/nightmode on 23:00 07:00</code> — Enable schedule
• <code>/nightmode off</code> — Disable
• <code>/nightmode tz Asia/Kolkata</code> — Set timezone
• <code>/nightmode</code> — Current status</blockquote>""",

    "info": """<h3>🪪 Info, Logs &amp; Service Cleaner</h3>
<aside>Inspect user/chat cards, clean service messages &amp; link custom log channels.</aside>
<blockquote expandable>• <code>/id</code> — Chat / User / Reply / Topic ID
• <code>/info</code> (or <code>/whois</code>) — User info &amp; group status card
• <code>/chatinfo</code> — Group summary &amp; active modules
• <code>/cleanservice on|off</code> — Auto-delete join/leave/pin service msgs
• <code>/setlog &lt;chat_id&gt;</code> | <code>/unsetlog</code> — Custom group log channel
• <code>/stats</code> — Bot-wide stats (sudo/owner)</blockquote>""",
}


@Client.on_callback_query(filters.regex(r"^help_(?!menu$)(\w+)$"))
async def cb_help_module(client: Client, query: CallbackQuery):
    module = query.data.replace("help_", "", 1)
    text = HELP_TEXTS.get(module, "❌ Module not found.")
    await edit_menu(query, text, back_close_rows("help_menu"), photo=_photo(query))
