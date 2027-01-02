# ╔══════════════════════════════════════════╗
# ║   Miss Cherry - Rich Message UI Engine   ║
# ║   Telegram Bot API 10.1–10.5 (Kurigram)  ║
# ╚══════════════════════════════════════════╝
#
# Supports Bot API 10.x Rich Message blocks inside InputRichMessage(html=...):
#   • Section Headings : <h1>..<h6>   (RichBlockSectionHeading)
#   • Pullquotes       : <aside>      (RichBlockPullQuotation, optional <cite>)
#   • Blockquotes      : <blockquote> & <blockquote expandable>
#   • Details/Accordion: <details><summary>...</summary>...</details> (RichBlockDetails)
#   • Tables           : <table><thead>/<tbody><tr><th>/<td> (RichBlockTable)
#   • Lists            : <ul> / <ol>  (RichBlockList)
#   • Dividers         : <hr/>        (RichBlockDivider)
#   • Rich Buttons     : <tg-button-row><tg-button ...> (style + disabled + tg-emoji)
#
# Classic fallback automatically downgrades rich-only tags (<h1>, <aside>,
# <details>, <table>, <ul>, <hr/>) into valid classic Telegram HTML.

import html as _html
import re
from urllib.parse import urlparse

from pyrogram import Client
from pyrogram.types import InlineKeyboardMarkup

from core.config import cfg
from core.logger import logger
from utils.buttons import btn

try:
    from pyrogram.types import InputRichMessage
except Exception:                      # Pyrogram / Pyrofork / old Kurigram
    InputRichMessage = None

RICH_AVAILABLE = InputRichMessage is not None and hasattr(Client, "send_rich_message")

_BAD_URLS = {"https://t.me", "https://github.com", "https:", "https://", "http://"}


def rich_enabled() -> bool:
    return RICH_AVAILABLE and cfg.RICH_BUTTONS


# ── Rich UI Block Helpers ──────────────────────────────────────────────────
def heading(text: str, level: int = 3) -> str:
    lvl = max(1, min(6, int(level)))
    return f"<h{lvl}>{text}</h{lvl}>"


def pullquote(text: str, cite: str = "") -> str:
    cite_html = f"<cite>{cite}</cite>" if cite else ""
    return f"<aside>{text}{cite_html}</aside>"


def blocknote(text: str, expandable: bool = False) -> str:
    tag = "<blockquote expandable>" if expandable else "<blockquote>"
    return f"{tag}{text}</blockquote>"


def details(summary: str, body: str) -> str:
    return f"<details><summary>{summary}</summary>{body}</details>"


def divider() -> str:
    return "<hr/>"


def bullet_list(items: list, ordered: bool = False) -> str:
    tag = "ol" if ordered else "ul"
    lis = "".join(f"<li>{it}</li>" for it in items if str(it).strip())
    return f"<{tag}>{lis}</{tag}>" if lis else ""


def table(headers: list, rows: list) -> str:
    head = ""
    if headers:
        ths = "".join(f"<th>{h}</th>" for h in headers)
        head = f"<thead><tr>{ths}</tr></thead>"
    trs = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in r) + "</tr>"
        for r in rows
    )
    return f"<table>{head}<tbody>{trs}</tbody></table>"


# ── button spec ────────────────────────────────────────────────────────────
def b(text: str, *, cb: str = None, url: str = None, style: str = None,
      icon: str = None, disabled: bool = False) -> dict:
    """style: 'primary' (blue) | 'success' (green) | 'danger' (red) | None."""
    return {
        "text": text,
        "cb": cb,
        "url": url,
        "style": style,
        "icon": icon,
        "disabled": bool(disabled),
    }


def _valid(bt: dict) -> bool:
    if bt.get("cb"):
        return 1 <= len(bt["cb"].encode()) <= 64
    url = (bt.get("url") or "").strip()
    if not url or url.rstrip("/") in _BAD_URLS:
        return False
    p = urlparse(url)
    return p.scheme in ("http", "https", "tg") and bool(p.netloc or p.scheme == "tg")


def clean_rows(rows) -> list:
    """Drop buttons with empty/placeholder links (Telegram rejects the WHOLE
    keyboard on one bad URL) and drop empty rows."""
    out = []
    for row in rows or []:
        row = [bt for bt in row if _valid(bt)][:8]       # max 8 per row
        if row:
            out.append(row)
    return out


# ── renderers ──────────────────────────────────────────────────────────────
def _label(bt: dict) -> str:
    """With a custom-emoji icon the leading emoji of the text is redundant."""
    text = bt["text"]
    if bt.get("icon") and cfg.BUTTON_ICONS.get(bt["icon"]):
        text = re.sub(r"^[^\w]+", "", text) or text
    return text


def to_inline(rows):
    """Classic fallback keyboard (InlineKeyboardMarkup) or None."""
    rows = clean_rows(rows)
    if not rows:
        return None
    kb = []
    for row in rows:
        kb.append([
            btn(_label(bt), style=bt.get("style"), icon=bt.get("icon"),
                **({"callback_data": bt["cb"]} if bt.get("cb") else {"url": bt["url"]}))
            for bt in row
        ])
    return InlineKeyboardMarkup(kb)


def _button_html(bt: dict) -> str:
    label = _html.escape(_label(bt), quote=False)
    icon_id = cfg.BUTTON_ICONS.get(bt.get("icon")) if bt.get("icon") else None
    if icon_id and str(icon_id).isdigit():
        label = f'<tg-emoji emoji-id="{icon_id}">⭐</tg-emoji> {label}'
    attrs = ""
    if bt.get("style") in ("primary", "success", "danger"):
        attrs += f' style="{bt["style"]}"'
    if bt.get("disabled"):
        attrs += ' disabled="true"'
    if bt.get("cb"):
        attrs = f' type="callback_data"{attrs} data="{_html.escape(bt["cb"], quote=True)}"'
    else:
        attrs = f' type="url"{attrs} url="{_html.escape(bt["url"].strip(), quote=True)}"'
    return f"<tg-button{attrs}>{label}</tg-button>"


def rows_to_rich(rows) -> str:
    return "".join(
        "<tg-button-row>" + "".join(_button_html(bt) for bt in row) + "</tg-button-row>"
        for row in clean_rows(rows)
    )


def _close_quote(lines: list, expandable: bool) -> str:
    """Rich <blockquote>: normal quotes hold paragraphs, expandable ones hold
    inline content only, so their lines are joined with <br>."""
    if expandable:
        return "<blockquote expandable>" + "<br>".join(lines) + "</blockquote>"
    return "<blockquote>" + "".join(f"<p>{ln}</p>" for ln in lines) + "</blockquote>"


_PASSTHROUGH_BLOCK_RX = re.compile(
    r"^(?:<h[1-6]>.*</h[1-6]>|<aside>.*</aside>|<details>.*</details>|"
    r"<table>.*</table>|<ul>.*</ul>|<ol>.*</ol>|<hr\s*/?>|<pre>.*</pre>)$",
    re.I | re.S,
)
_MULTI_START_RX = re.compile(r"^<(aside|details|table|ul|ol|pre)\b[^>]*>", re.I)


def text_to_rich(text: str) -> str:
    """Convert Telegram/Rich HTML text into block-valid Rich Message HTML.
    Supports headings (h1-h6), pullquotes (<aside>), blocknotes (<blockquote> /
    <blockquote expandable>), <details>, <table>, <ul>/<ol>, <hr/>, <pre>, and paragraphs."""
    out = []
    quote = None
    expandable = False
    block_buf = None
    block_tag = ""

    for raw in (text or "").split("\n"):
        line = raw.strip()

        if block_buf is not None:
            block_buf.append(line)
            if f"</{block_tag}>" in line.lower():
                out.append("\n".join(x for x in block_buf if x))
                block_buf = None
                block_tag = ""
            continue

        if quote is not None:
            if "</blockquote>" in line:
                head, _, tail = line.partition("</blockquote>")
                if head.strip():
                    quote.append(head.strip())
                out.append(_close_quote(quote, expandable))
                quote = None
                if tail.strip():
                    out.append(f"<p>{tail.strip()}</p>")
            elif line:
                quote.append(line)
            continue

        if not line:
            continue

        if _PASSTHROUGH_BLOCK_RX.match(line):
            out.append(line)
            continue

        bm = _MULTI_START_RX.match(line)
        if bm:
            tag = bm.group(1).lower()
            if f"</{tag}>" in line.lower():
                out.append(line)
            else:
                block_tag = tag
                block_buf = [line]
            continue

        m = re.match(r"<blockquote([^>]*)>(.*)$", line) if line.startswith("<blockquote") else None
        if m:
            if "</blockquote>" in m.group(2):
                out.append(line)
            else:
                expandable = "expandable" in m.group(1)
                quote = [m.group(2).strip()] if m.group(2).strip() else []
            continue

        out.append(f"<p>{line}</p>")

    if block_buf is not None:
        out.append("\n".join(x for x in block_buf if x) + f"</{block_tag}>")
    if quote is not None:
        out.append(_close_quote(quote, expandable))
    return "".join(out)


def to_classic_html(text: str) -> str:
    """Downgrade Bot API 10.x Rich-only HTML blocks into valid classic Telegram HTML."""
    t = text or ""
    t = re.sub(r"<h[1-6]>(.*?)</h[1-6]>", r"<b>\1</b>", t, flags=re.I | re.S)
    t = re.sub(r"<hr\s*/?>", "────────────", t, flags=re.I)

    def _aside_repl(m):
        inner = re.sub(r"<cite>(.*?)</cite>", r"\n<i>— \1</i>", m.group(1), flags=re.I | re.S)
        return f"<blockquote>{inner.strip()}</blockquote>"

    t = re.sub(r"<aside>(.*?)</aside>", _aside_repl, t, flags=re.I | re.S)

    def _details_repl(m):
        inner = m.group(1)
        sm = re.search(r"<summary>(.*?)</summary>(.*)", inner, flags=re.I | re.S)
        if sm:
            return f"<blockquote expandable><b>{sm.group(1).strip()}</b>\n{sm.group(2).strip()}</blockquote>"
        return f"<blockquote expandable>{inner.strip()}</blockquote>"

    t = re.sub(r"<details>(.*?)</details>", _details_repl, t, flags=re.I | re.S)

    def _table_repl(m):
        rows_out = []
        for tr in re.findall(r"<tr>(.*?)</tr>", m.group(1), flags=re.I | re.S):
            cells = re.findall(r"<t[hd]>(.*?)</t[hd]>", tr, flags=re.I | re.S)
            if cells:
                rows_out.append(" • ".join(c.strip() for c in cells))
        return "<blockquote>" + "\n".join(rows_out) + "</blockquote>" if rows_out else ""

    t = re.sub(r"<table>(.*?)</table>", _table_repl, t, flags=re.I | re.S)

    def _list_repl(m):
        ordered = m.group(1).lower() == "ol"
        items = re.findall(r"<li>(.*?)</li>", m.group(2), flags=re.I | re.S)
        lines = [
            f"{i}. {it.strip()}" if ordered else f"• {it.strip()}"
            for i, it in enumerate(items, 1)
        ]
        return "\n".join(lines)

    t = re.sub(r"<(ul|ol)>(.*?)</\1>", _list_repl, t, flags=re.I | re.S)
    return t


def is_url(value) -> bool:
    """Rich Message media must be a public http(s) URL (file_ids don't work)."""
    return bool(value) and str(value).strip().lower().startswith(("http://", "https://"))


def build_html(text: str, rows, photo=None) -> str:
    head = f'<img src="{_html.escape(str(photo).strip(), quote=True)}"/>' if is_url(photo) else ""
    return head + text_to_rich(text) + rows_to_rich(rows)


# ── send / edit with automatic fallback ────────────────────────────────────
async def send_menu(message, text: str, rows=None, photo=None, **kwargs):
    """Reply with a Rich Message (headings/pullquotes/tables/buttons inside) or classic fallback."""
    if rich_enabled():
        for candidate in (text, to_classic_html(text)):
            try:
                rm = InputRichMessage(html=build_html(candidate, rows, photo))
                if hasattr(message, "reply_rich"):
                    return await message.reply_rich(rich_message=rm)
                return await message._client.send_rich_message(message.chat.id, rich_message=rm)
            except Exception as e:
                logger.warning(f"Rich send failed ({'full' if candidate is text else 'compat'}), trying next: {e!r}")
    classic = to_classic_html(text)
    if photo:
        return await message.reply_photo(photo=photo, caption=classic, reply_markup=to_inline(rows))
    return await message.reply_text(classic, reply_markup=to_inline(rows), **kwargs)


async def edit_menu(query, text: str, rows=None, photo=None):
    """Edit the message under a callback query (old classic photo messages stay classic)."""
    msg = query.message
    classic = to_classic_html(text)
    try:
        if msg.photo:                                    # START_IMG caption menu
            return await msg.edit_caption(caption=classic, reply_markup=to_inline(rows))

        if rich_enabled():
            for candidate in (text, classic):
                rm = InputRichMessage(html=build_html(candidate, rows, photo))
                try:
                    try:
                        return await query.edit_message_text(rich_message=rm)
                    except TypeError:
                        return await query.edit_message_text("", rich_message=rm)
                except Exception as e:
                    if "MESSAGE_NOT_MODIFIED" in str(e).upper():
                        return None
                    logger.warning(f"Rich edit failed ({'full' if candidate is text else 'compat'}): {e!r}")

        return await msg.edit_text(classic, reply_markup=to_inline(rows))
    except Exception as e:
        if "MESSAGE_NOT_MODIFIED" in str(e).upper():
            return None
        logger.warning(f"edit_menu failed: {e!r}")
        return None


def paginate(items: list, page: int, per_page: int = 12):
    """Return (slice_items, safe_page, total_pages)."""
    total = max(1, (len(items) + per_page - 1) // per_page)
    page = max(1, min(page, total))
    start = (page - 1) * per_page
    return items[start:start + per_page], page, total


def page_nav_row(prefix: str, page: int, total: int, extra_close: bool = True) -> list:
    """Build a pagination button row for Rich/Inline menus."""
    row = []
    if total > 1:
        if page > 1:
            row.append(b("◀️ Prev", cb=f"{prefix}:{page - 1}", style="primary"))
        row.append(b(f"📄 {page}/{total}", cb="noop"))
        if page < total:
            row.append(b("Next ▶️", cb=f"{prefix}:{page + 1}", style="primary"))
    if extra_close:
        row.append(b("✖️ Close", cb="close", style="danger", icon="close"))
    return [row] if row else []


async def send_ephemeral_menu(client: Client, chat_id: int, user_id: int,
                              text: str, rows=None, **kwargs):
    """Try Bot API 10.2 ephemeral delivery when Kurigram exposes it; fall back cleanly."""
    ephemeral_kw = {}
    try:
        from pyrogram.types import EphemeralMessageParameters
        ephemeral_kw["ephemeral_message_parameters"] = EphemeralMessageParameters(user_id=user_id)
    except Exception:
        ephemeral_kw = {}

    classic = to_classic_html(text)
    if rich_enabled():
        for candidate in (text, classic):
            try:
                rm = InputRichMessage(html=build_html(candidate, rows))
                return await client.send_rich_message(chat_id, rich_message=rm, **ephemeral_kw, **kwargs)
            except TypeError:
                try:
                    rm = InputRichMessage(html=build_html(candidate, rows))
                    return await client.send_rich_message(chat_id, rich_message=rm, **kwargs)
                except Exception as e:
                    logger.warning(f"Rich ephemeral send failed: {e!r}")
            except Exception as e:
                logger.warning(f"Rich ephemeral send failed: {e!r}")

    markup = to_inline(rows)
    if ephemeral_kw:
        try:
            return await client.send_message(chat_id, classic, reply_markup=markup, **ephemeral_kw, **kwargs)
        except TypeError:
            pass
    return await client.send_message(chat_id, classic, reply_markup=markup, **kwargs)
