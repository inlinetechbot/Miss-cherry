# Miss Cherry 🍒 — Smart AI & Group Moderator Bot

[![License: MIT](https://img.shields.io/badge/License-MIT-red.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](runtime.txt)
[![Kurigram](https://img.shields.io/badge/Kurigram-2.2.26+-blueviolet.svg)](requirements.txt)
[![Telegram Bot API](https://img.shields.io/badge/Bot%20API-10.x%20Ready-2CA5E0.svg)](https://core.telegram.org/bots/api)

**Miss Cherry 🍒** is an asynchronous, modular Telegram group management and Hinglish AI chatbot built with **Kurigram (Pyrogram 2.x fork)** and **MongoDB (Motor)**. It combines full-featured group moderation, interactive **Rich Message** menus (Bot API 10.1–10.5), multi-language support (6 locales), federation ban sync, scheduled night mode, and an emotion-aware AI companion.

---

## ✨ Highlights & Modern Bot API Support

- **Rich Message UI (Bot API 10.1 – 10.3+)**: Menus, settings panels, welcome cards, and action alerts render buttons inside messages (`<tg-button-row>`), supporting `primary` (blue), `success` (green), `danger` (red) styles, custom emoji icons, and `disabled="true"` permission states — with automatic fallback to classic `InlineKeyboardMarkup`.
- **Interactive `/settings` Dashboard**: Toggle and configure Welcome, Captcha, Antiflood, Antiraid, BioScan, AbuseScan, Locks, Chatbot, CleanService, Sticker Replies, Reports, and Language from one button-driven panel.
- **Ephemeral Delivery Ready (Bot API 10.2)**: Optional per-user ephemeral captcha delivery (`/captchaephemeral on`) with automatic classic fallback.
- **Live AI Streaming (Bot API 9.3 – 10.4)**: Private-chat `send_message_draft` streaming via SSE (`stream_llm`) when supported by the client runtime, falling back smoothly to natural multi-bubble typing replies.
- **Startup Settings Sync (Bot API 10.5)**: Optional `set_my_settings()` check on boot without breaking older Kurigram builds.
- **Zero-Crash Permission Guarding**: Right-specific admin checks (`can_change_info`, `can_delete_messages`, `can_restrict_members`, `can_pin_messages`, `can_invite_users`, `can_promote_members`) plus `/anonadmin` support and live admin-cache invalidation.

---

## 📁 Project Structure

```text
Miss-cherry-main/
├── main.py                     # Async entrypoint, HTTP health server, startup/shutdown hooks
├── requirements.txt            # Python dependencies (kurigram, motor, aiohttp, etc.)
├── runtime.txt                 # Python 3.12.7
├── Dockerfile                  # Container image definition
├── render.yml                  # Render.com worker blueprint
├── LICENSE                     # MIT License
├── .env.example                # Environment variables template
│
├── core/
│   ├── config.py               # Environment config loader
│   ├── database.py             # Async MongoDB (Motor) + OrderedDict LRU TTL cache
│   ├── compat.py               # Kurigram enum & admin cache helpers
│   ├── filters.py              # Owner, sudo, per-right & anonymous-admin filters
│   ├── translator.py           # JSON i18n engine
│   ├── apiprovider.py          # Multi-key / multi-provider LLM client (call_llm + stream_llm)
│   ├── chatmind.py             # Mood detection, group context, long-term user memory, safety rules
│   ├── exceptions.py           # Custom exception classes
│   └── logger.py               # File + console logger
│
├── utils/
│   ├── rich.py                 # Rich Message builder, disabled buttons, pagination, ephemeral helper
│   ├── buttons.py              # Classic coloured/custom-emoji inline keyboard builder
│   ├── keyboard.py             # /start, /help, /info, /lang menu layouts
│   ├── icons.py                # Custom premium emoji IDs for buttons
│   ├── helpers.py              # mention(), get_target_user()
│   ├── chat_helpers.py         # do_ban(), do_mute(), do_kick(), apply_action()
│   ├── log_reporter.py         # Global LOG_GROUP_ID + per-group /setlog reporter
│   ├── string_helpers.py       # Placeholder & blocklist wildcard-to-regex helpers
│   └── time_parser.py          # Human duration parser ("3h", "2d", "30m")
│
├── locales/                    # Multi-language strings (en, hi, bh, ta, ar, ru)
├── chatbot/                    # Persona rules, owner profiles & Hinglish dataset
└── modules/
    ├── start.py                # /start, /help [module], language & info menus
    ├── settings.py             # Interactive /settings dashboard
    ├── admin.py                # /promote (interactive), /demote, /adminlist, /admincache, /anonadmin
    ├── bans.py                 # /ban, /dban, /sban, /tban, /unban, /mute, /tmute, /kick, /kickme
    ├── warnings.py             # /warn, /dwarn, /swarn, /warns, /warnmode, /warnlimit, action cards
    ├── antiflood.py            # /setflood, /setfloodtimer, /floodmode, /clearflood (burst delete)
    ├── antiraid.py             # /antiraid, /raidtime, /raidactiontime, /autoantiraid
    ├── approval.py             # /approve, /unapprove, /approved, /unapproveall
    ├── blocklist.py            # Wildcard blocklists (?, *, **) + paginated /blocklist
    ├── filters_module.py       # Text & media auto-replies + paginated /filters
    ├── locks.py                # /lock, /unlock, /locks, /locktypes (16 lock types + bot-join guard)
    ├── notes.py                # /save, /get, #note, /notes, /clear, /privatenotes
    ├── greetings.py            # Rich photo/video /welcome, /goodbye, /cleanwelcome, /sdefaultmsg
    ├── captcha.py              # Button / Math / Emoji captcha + auto-kick timer + ephemeral mode
    ├── security.py             # /bioscan, /biofree, /abusescan + unmute action buttons
    ├── federation.py           # /newfed, /joinfed, /fban, /funban, /fbanlist + auto-ban on join
    ├── nightmode.py            # /nightmode scheduled group lock/unlock with timezone support
    ├── info.py                 # /id, /info, /chatinfo, /stats, /cleanservice, /setlog, /unsetlog
    ├── misc.py                 # /rules, /pin, /permapin, /purge, /del, /report, /setlang, /getlink
    ├── linked_channel.py       # /antichannelpin, /cleanlinked
    ├── joinrequest.py          # Join request welcome DM + owner Accept/Reject buttons
    ├── chatbot.py              # AI chatbot + /mymemory, /forgetme, /dmchat, /llmstatus
    ├── strrply.py              # Emoji-matched sticker replies + /stickerreply + premium emoji hook
    ├── broadcast.py            # /broadcast [all|groups|users] & /stopbroadcast
    ├── sudo_module.py          # /addsudo, /rmsudo, /sudolist
    ├── owner_chat.py           # Natural-language owner greeting & quick admin promote
    ├── owner_remote.py         # DM remote moderation (/list, /ban, /mute, /promote, etc.)
    ├── tracker.py              # Active chat/user tracker + admin cache sync
    └── error_reporter.py       # Deduplicated traceback alerts to LOG_GROUP_ID / owner DM
```

---

## 🛠️ Command Reference

<details>
<summary><b>⚙️ Settings, Admin & Moderation</b></summary>

| Module | Commands |
|---|---|
| **Settings** | `/settings` (interactive Rich dashboard) |
| **Admin** | `/promote`, `/demote`, `/adminlist`, `/admincache`, `/anonadmin on\|off`, `/adminerror on\|off` |
| **Bans** | `/ban`, `/dban`, `/sban`, `/tban <time>`, `/unban`, `/mute`, `/dmute`, `/smute`, `/tmute <time>`, `/unmute`, `/kick`, `/dkick`, `/skick`, `/kickme` |
| **Warnings** | `/warn`, `/dwarn`, `/swarn`, `/warns`, `/rmwarn`, `/resetwarn`, `/resetallwarns`, `/warnings`, `/warnmode`, `/warnlimit`, `/warntime` |
| **Approval** | `/approval`, `/approve`, `/unapprove`, `/approved`, `/unapproveall` |
| **Purge & Pin** | `/purge [N]`, `/spurge [N]`, `/del`, `/purgefrom`, `/purgeto`, `/pin [loud]`, `/permapin`, `/unpin`, `/unpinall`, `/pinned` |

</details>

<details>
<summary><b>🛡️ Protection, Locks & Federation</b></summary>

| Module | Commands |
|---|---|
| **Locks** | `/lock <type...>`, `/unlock <type...>`, `/locks`, `/locktypes` (`url`, `invite`, `forward`, `sticker`, `gif`, `photo`, `video`, `voice`, `video_note`, `document`, `audio`, `poll`, `bots`, `inline`, `channel`, `rtl`, `all`) |
| **Captcha** | `/vcaptcha on\|off`, `/captchamode button\|math\|emoji`, `/captchakick <time\|off>`, `/captchaephemeral on\|off`, `/verify` |
| **Security** | `/bioscan on\|off`, `/biofree`, `/biounfree`, `/abusescan on\|off` |
| **Antiflood** | `/flood`, `/setflood <N\|off>`, `/setfloodtimer <N> <time>`, `/floodmode <mode>`, `/clearflood <yes\|no>` |
| **Antiraid** | `/antiraid <time\|off>`, `/raidtime <time>`, `/raidactiontime <time>`, `/autoantiraid <N\|off>` |
| **Blocklist** | `/addblocklist`, `/rmblocklist`, `/unblocklistall`, `/blocklist`, `/blocklistmode`, `/blocklistdelete`, `/setblocklistreason` |
| **Federation** | `/newfed <name>`, `/delfed`, `/joinfed <id>`, `/leavefed`, `/fedinfo`, `/fban`, `/funban`, `/fbanlist` |
| **Night Mode** | `/nightmode on [start] [end]`, `/nightmode off`, `/nightmode tz <Zone>` |

</details>

<details>
<summary><b>👋 Greetings, Notes, Filters & Info</b></summary>

| Module | Commands |
|---|---|
| **Greetings** | `/welcome on\|off`, `/swelcome`, `/resetwelcome`, `/testwelcome`, `/goodbye on\|off`, `/setgoodbye`, `/resetgoodbye`, `/cleanwelcome on\|off`, `/sdefaultmsg`, `/resetdefaultmsg` |
| **Notes** | `/save <name>`, `/get <name>`, `#name`, `/notes`, `/clear <name>`, `/clearall`, `/privatenotes on\|off` |
| **Filters** | `/filter <trigger> <reply>`, `/filters`, `/stop <trigger>`, `/stopall` |
| **Rules & Reports** | `/rules`, `/setrules`, `/resetrules`, `/privaterules on\|off`, `/report`, `@admin`, `/reports on\|off` |
| **Info & Logs** | `/id`, `/info`, `/whois`, `/chatinfo`, `/cleanservice on\|off`, `/setlog <id>`, `/unsetlog`, `/setlang <lang>` |
| **Linked Channel** | `/antichannelpin on\|off`, `/cleanlinked on\|off` |

</details>

<details>
<summary><b>🤖 AI Chatbot, Stickers & Owner Tools</b></summary>

| Module | Commands |
|---|---|
| **Chatbot** | `/chatbot on\|off`, `/chatbot roast\|flirt\|memory on\|off`, `/mymemory`, `/forgetme`, `/dmchat on\|off`, `/llmstatus [reset]` |
| **Stickers** | `/stickerreply on\|off`, `/strreload` |
| **Owner & Sudo** | `/addsudo`, `/rmsudo`, `/sudolist`, `/broadcast [all\|groups\|users]`, `/stopbroadcast`, `/getlink`, `/stats`, `/testerror`, DM remote `/list`, `/ban`, `/mute`, `/promote` |

</details>

---

## ⚙️ Installation & Setup

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/inlinetechbot/Miss-cherry.git
cd Miss-cherry
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

> **Note:** `kurigram>=2.2.26` installs under the `pyrogram` import namespace. Do not install `pyrogram` or `pyrofork` alongside it in the same environment.

### 2. Configure Environment
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```

Required variables:
- `BOT_TOKEN` — From [@BotFather](https://t.me/BotFather)
- `API_ID` & `API_HASH` — From [my.telegram.org](https://my.telegram.org)
- `DATABASE_URL` — MongoDB connection URI (e.g., MongoDB Atlas)
- `OWNER_ID` — Comma- or space-separated Telegram user IDs

Optional AI & UI variables:
- `DEEPSEEK_API_KEY`, `BANSOS_API_KEYS`, `GROQ_API_KEYS`, `OPENROUTER_API_KEYS` (comma-separated keys supported for automatic fallback/rotation)
- `API_MODE` (`fallback` or `round_robin`), `CHATBOT_STREAM` (`on` / `off`)
- `RICH_BUTTONS` (`on` / `off`), `BUTTON_ICONS` (JSON map of custom emoji IDs)
- `LOG_GROUP_ID`, `START_IMG`, `SUPPORT_LINK`, `UPDATE_LINK`, `DOCS_URL`

### 3. Run Locally
```bash
python3 main.py
```

### 4. Deploy with Docker or Render
**Docker:**
```bash
docker build -t miss-cherry .
docker run -d --env-file .env -p 8080:8080 miss-cherry
```

**Render:**
Use the included [`render.yml`](render.yml) blueprint and configure the secret environment variables in the Render dashboard.

---

## 🌐 Localization (i18n)

Translation files live in [`locales/`](locales/):
`en` (English), `hi` (Hindi), `bh` (Bhojpuri), `ta` (Tamil), `ar` (Arabic), `ru` (Russian).

Admins can switch a group's language via `/setlang <code>` or from `/settings`.

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
