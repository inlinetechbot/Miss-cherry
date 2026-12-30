# ╔══════════════════════════════════════════╗
# ║       Miss Cherry - Config               ║
# ╚══════════════════════════════════════════╝

import os
from dotenv import load_dotenv

load_dotenv(".env")


class Config:
    # ── Secrets (loaded from .env / environment) ──
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    API_ID: int = int(os.getenv("API_ID", 0) or 0)
    API_HASH: str = os.getenv("API_HASH", "")
    OWNER_ID: list = [
        int(x) for x in os.getenv("OWNER_ID", "").replace(",", " ").split() if x.lstrip("-").isdigit()
    ]
    LOG_GROUP_ID: int = int(os.getenv("LOG_GROUP_ID", 0) or 0)
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")

    # ── Non-Secret Settings (configured here) ──
    DATABASE_NAME: str = "MissCherryDB"

    # AI Provider settings
    DEEPSEEK_BASE_URL: str = "https://bansos.gratis/v1"
    BANSOS_MODEL: str = "deepseek-v4.1-flash-1017"
    GROQ_MODEL: str = "llama-3.3-70b-versatile"
    OPENROUTER_MODEL: str = "deepseek/deepseek-chat"
    API_MODE: str = "fallback"      # "fallback" | "round_robin"
    CHATBOT_STREAM: bool = True

    # Bot Info & UI
    BOT_NAME: str = "Miss Cherry 🍒"
    START_IMG: str = "https://files.catbox.moe/8ft1s9.png"
    RICH_BUTTONS: bool = True
    BUTTON_ICONS: dict = {}         # populated by utils/icons.py

    # Links & Handles
    SUPPORT_LINK: str = "https://t.me/alfabots_support"
    UPDATE_LINK: str = "https://t.me/Alfabots_update"
    SOURCE_LINK: str = "https://github.com/inlinetechbot/Miss-cherry"
    DOCS_URL: str = "https://precious-sunflower-cfe571.netlify.app/"
    OWNER_USERNAME: str = "@ll_cherruu"
    DEVELOPER_USERNAME: str = "@uffsexyboi"


cfg = Config()
