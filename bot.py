"""Snookita download bot.

- Long polling (no public webhook => nothing to spoof).
- SQLite storage (persistent when a volume is mounted at /data).
- Only BOT_TOKEN is required. Everything else has a sensible default.
"""
import asyncio
import base64
import html
import logging
import os
import re
import secrets
import sqlite3
import tempfile
import threading
import time
from datetime import date
from urllib.parse import urlparse

import yt_dlp
from telegram import BotCommand
from telegram import InlineKeyboardButton as B
from telegram import InlineKeyboardMarkup as M
from telegram import InputMediaPhoto, Update
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError
from telegram.ext import (Application, CallbackQueryHandler, ChatMemberHandler,
                          CommandHandler, ContextTypes, MessageHandler, filters)

# ═════════════════════════ configuration ═════════════════════════
TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise SystemExit("BOT_TOKEN is missing")

_admins = os.environ.get("ADMIN_IDS", "5529009159")
ADMIN_IDS = {int(x) for x in _admins.replace(" ", "").split(",") if x.isdigit()}
OWNER = os.environ.get("OWNER_USERNAME", "@Shph711")
MAX_BYTES = int(os.environ.get("MAX_MB", "49")) * 1024 * 1024  # Telegram bot upload cap ~50MB
CONCURRENT = int(os.environ.get("MAX_CONCURRENT", "2"))
DAILY_LIMIT = int(os.environ.get("DAILY_LIMIT", "30"))
MAX_DURATION = int(os.environ.get("MAX_DURATION_SEC", "3600"))
PROXY_URL = os.environ.get("PROXY_URL", "").strip()

ALLOWED_HOSTS = (
    "youtube.com", "youtu.be", "tiktok.com", "instagram.com", "facebook.com", "fb.watch",
    "twitter.com", "x.com", "snapchat.com", "pinterest.com", "pin.it", "threads.net",
    "threads.com", "soundcloud.com",
)

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx logs URLs that contain the bot token
logging.getLogger("httpcore").setLevel(logging.WARNING)
log = logging.getLogger("snookita")
HTML = ParseMode.HTML

# ═════════════════════════ database ═════════════════════════
SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, username TEXT, lang TEXT,
  downloads INTEGER DEFAULT 0, blocked INTEGER DEFAULT 0, banned INTEGER DEFAULT 0, joined TEXT);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS forced(chat TEXT PRIMARY KEY, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS links(code TEXT PRIMARY KEY, url TEXT, ts INTEGER);
CREATE TABLE IF NOT EXISTS usage(uid INTEGER, day TEXT, n INTEGER, PRIMARY KEY(uid, day));
"""


class DB:
    def __init__(self, path):
        folder = os.path.dirname(os.path.abspath(path))
        os.makedirs(folder, exist_ok=True)
        self.c = sqlite3.connect(path, check_same_thread=False)
        self.c.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.c.executescript(SCHEMA)
            self.c.commit()

    def run(self, sql, args=()):
        with self.lock:
            self.c.execute(sql, args)
            self.c.commit()

    def one(self, sql, args=()):
        with self.lock:
            return self.c.execute(sql, args).fetchone()

    def all(self, sql, args=()):
        with self.lock:
            return self.c.execute(sql, args).fetchall()

    def get(self, k, default=""):
        r = self.one("SELECT v FROM settings WHERE k=?", (k,))
        return r["v"] if r else default

    def set(self, k, v):
        self.run("INSERT OR REPLACE INTO settings(k,v) VALUES(?,?)", (k, v))

    def add_link(self, url):
        code = secrets.token_urlsafe(8)
        self.run("DELETE FROM links WHERE ts<?", (int(time.time()) - 86400,))
        self.run("INSERT INTO links(code,url,ts) VALUES(?,?,?)", (code, url, int(time.time())))
        return code

    def link(self, code):
        r = self.one("SELECT url FROM links WHERE code=?", (code,))
        return r["url"] if r else None

    def used_today(self, uid):
        r = self.one("SELECT n FROM usage WHERE uid=? AND day=?", (uid, str(date.today())))
        return r["n"] if r else 0

    def add_use(self, uid):
        self.run("INSERT INTO usage(uid,day,n) VALUES(?,?,1) ON CONFLICT(uid,day) DO UPDATE SET n=n+1",
                 (uid, str(date.today())))
        self.run("UPDATE users SET downloads=downloads+1 WHERE id=?", (uid,))


def open_db():
    wanted = os.environ.get("DB_PATH") or ("/data/bot.db" if os.path.isdir("/data") else "bot.db")
    try:
        return DB(wanted), wanted
    except (OSError, sqlite3.Error) as e:
        log.warning("cannot use %s (%s), falling back to ./bot.db", wanted, e)
        return DB("bot.db"), "bot.db"


db, DB_PATH = open_db()
COOKIES_PATH = os.environ.get("COOKIES_PATH") or os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "cookies.txt")
for _k in ("force", "notify_join", "notify_block"):
    if not db.get(_k):
        db.set(_k, "1")

# ═════════════════════════ texts ═════════════════════════
TEXTS = {
    "ar": {
        "welcome": (
            "✨ <b>أهلاً {name}!</b> 👋\n\n"
            "أنا <b>Snookita</b> 🤖 مساعدك الذكي للتحميل.\n\n"
            "📥 <b>أرسل رابطاً</b> وسأجهزه لك فوراً\n"
            "🎵 <b>أو اكتب اسم أغنية</b> وسأبحث عنها\n\n"
            "🌐 <b>المنصات المدعومة:</b>\n"
            "▫️ TikTok • Instagram • YouTube\n"
            "▫️ X • Facebook • Snapchat\n"
            "▫️ Pinterest • Threads • SoundCloud\n\n"
            "⚡ سريع  •  🔒 آمن  •  🎁 {limit} تحميل يومياً"),
        "help": (
            "📖 <b>دليل الاستخدام</b>\n\n"
            "1️⃣ أرسل <b>رابط</b> الفيديو أو المنشور\n"
            "2️⃣ اختر الصيغة: 🎬 فيديو • 🎵 صوت • 🎤 بصمة • 🖼️ صور\n"
            "3️⃣ انتظر ثواني وسيصلك الملف ✅\n\n"
            "🔎 <b>للبحث عن أغنية:</b> اكتب اسمها فقط وسأعرض لك النتائج.\n\n"
            "⚠️ <b>ملاحظات:</b>\n"
            "▫️ الحد الأقصى للملف 50MB\n"
            "▫️ لا يمكن تحميل المحتوى الخاص أو المحمي\n"
            "▫️ احترم حقوق صاحب المحتوى 🙏"),
        "must_join": "🔒 <b>الاشتراك مطلوب</b>\n\nاشترك في القنوات التالية ثم اضغط <b>تحقق</b> ✅",
        "still_missing": "❗ لم يتم التحقق من اشتراكك بعد.\nتأكد من الاشتراك في كل القنوات ثم أعد المحاولة 👇",
        "subscribe": "📢 اشترك",
        "verify": "✅ تحقق من الاشتراك",
        "joined_ok": "🎉 <b>تم التحقق بنجاح!</b>\nيمكنك الآن استخدام البوت.",
        "searching": "🔎 جاري البحث عن: <b>{q}</b> ...",
        "results": "🎶 <b>نتائج البحث:</b> {q}\n\n✨ وجدت {n} نتيجة، اختر ما تريد 👇",
        "no_results": "😕 <b>لم أجد نتائج.</b>\nجرّب كتابة الاسم بشكل مختلف.",
        "choose": "🎯 <b>اختر الصيغة المطلوبة:</b>\n\n🎬 فيديو MP4 (حتى 720p)\n🎵 ملف صوتي M4A\n🎤 بصمة صوتية",
        "choose_img": "\n🖼️ صور (ألبوم)",
        "video": "🎬 فيديو", "audio": "🎵 ملف صوتي", "voice": "🎤 بصمة صوتية", "images": "🖼️ صور",
        "st_download": "⬇️ <b>جاري التحميل...</b>\n▰▰▱▱▱ 40%",
        "st_upload": "📤 <b>جاري الرفع إلى تيليجرام...</b>\n▰▰▰▰▱ 80%",
        "fail": "❌ <b>تعذر التحميل</b>\n\nقد يكون الملف أكبر من 50MB أو غير مدعوم. جرّب رابطاً آخر 🔁",
        "err_login": "🔐 <b>هذا المحتوى يتطلب تسجيل دخول</b> أو أنه خاص.\nجرّب رابطاً عاماً 🌍",
        "err_big": "📦 <b>الملف كبير جداً</b>\nالحد الأقصى 50MB. جرّب صيغة الصوت 🎵 فهي أخف.",
        "err_unavail": "🚫 <b>المحتوى غير متاح</b>\nربما حُذف أو غير متاح في منطقتنا.",
        "busy": "⏳ لديك تحميل قيد التنفيذ، انتظر حتى ينتهي ثم أعد المحاولة.",
        "limit": "🚫 <b>وصلت للحد اليومي</b> ({n} تحميل)\nيتجدد غداً 🌙",
        "expired": "⌛ <b>انتهت صلاحية هذا الزر</b>\nأرسل الرابط من جديد 🔁",
        "unsupported": "❌ <b>هذا الموقع غير مدعوم</b>\n\nالمنصات المتاحة: TikTok • Instagram • YouTube • X • Facebook • Snapchat • Pinterest • Threads • SoundCloud",
        "send_link": "📎 <b>أرسل الآن</b> رابطاً 🔗 أو اسم أغنية 🎵",
        "profile": (
            "👤 <b>ملفك الشخصي</b>\n\n"
            "🆔 الايدي: <code>{id}</code>\n"
            "📛 الاسم: {name}\n"
            "🌐 اللغة: {lang}\n"
            "📥 إجمالي التحميلات: <b>{count}</b>\n"
            "📊 اليوم: <b>{used}/{limit}</b>"),
        "money": "💎 <b>الدعم والاشتراكات</b>\n\nللاستفسار أو الاشتراك تواصل مع المالك:\n👤 {owner}",
        "back": "🔙 رجوع",
        "lang_ask": "🌐 <b>اختر لغتك</b>\nChoose your language 👇",
        "b_dl": "📥 تحميل", "b_profile": "👤 ملفي", "b_money": "💎 الدعم",
        "b_lang": "🌐 اللغة", "b_help": "📖 المساعدة",
        "by": "تم بواسطة",
    },
    "en": {
        "welcome": (
            "✨ <b>Welcome {name}!</b> 👋\n\n"
            "I'm <b>Snookita</b> 🤖 your smart downloader.\n\n"
            "📥 <b>Send a link</b> and I'll get it ready\n"
            "🎵 <b>Or type a song name</b> and I'll search\n\n"
            "🌐 <b>Supported platforms:</b>\n"
            "▫️ TikTok • Instagram • YouTube\n"
            "▫️ X • Facebook • Snapchat\n"
            "▫️ Pinterest • Threads • SoundCloud\n\n"
            "⚡ Fast  •  🔒 Safe  •  🎁 {limit} downloads/day"),
        "help": (
            "📖 <b>How to use</b>\n\n"
            "1️⃣ Send a video or post <b>link</b>\n"
            "2️⃣ Pick a format: 🎬 Video • 🎵 Audio • 🎤 Voice • 🖼️ Photos\n"
            "3️⃣ Wait a few seconds and get your file ✅\n\n"
            "🔎 <b>To find a song:</b> just type its name.\n\n"
            "⚠️ <b>Notes:</b>\n"
            "▫️ Max file size is 50MB\n"
            "▫️ Private or protected content can't be downloaded\n"
            "▫️ Please respect creators' rights 🙏"),
        "must_join": "🔒 <b>Subscription required</b>\n\nJoin the channels below then tap <b>Verify</b> ✅",
        "still_missing": "❗ Your subscription is not verified yet.\nMake sure you joined all channels and try again 👇",
        "subscribe": "📢 Join",
        "verify": "✅ Verify subscription",
        "joined_ok": "🎉 <b>Verified successfully!</b>\nYou can now use the bot.",
        "searching": "🔎 Searching for: <b>{q}</b> ...",
        "results": "🎶 <b>Search results:</b> {q}\n\n✨ Found {n} results, pick one 👇",
        "no_results": "😕 <b>No results found.</b>\nTry a different spelling.",
        "choose": "🎯 <b>Choose a format:</b>\n\n🎬 MP4 video (up to 720p)\n🎵 M4A audio file\n🎤 Voice note",
        "choose_img": "\n🖼️ Photos (album)",
        "video": "🎬 Video", "audio": "🎵 Audio file", "voice": "🎤 Voice note", "images": "🖼️ Photos",
        "st_download": "⬇️ <b>Downloading...</b>\n▰▰▱▱▱ 40%",
        "st_upload": "📤 <b>Uploading to Telegram...</b>\n▰▰▰▰▱ 80%",
        "fail": "❌ <b>Download failed</b>\n\nThe file may be over 50MB or unsupported. Try another link 🔁",
        "err_login": "🔐 <b>This content needs login</b> or is private.\nTry a public link 🌍",
        "err_big": "📦 <b>File is too large</b>\nMax is 50MB. Try the audio option 🎵, it's lighter.",
        "err_unavail": "🚫 <b>Content unavailable</b>\nIt may be deleted or region-locked.",
        "busy": "⏳ You already have a download running. Please wait for it to finish.",
        "limit": "🚫 <b>Daily limit reached</b> ({n} downloads)\nResets tomorrow 🌙",
        "expired": "⌛ <b>This button expired</b>\nSend the link again 🔁",
        "unsupported": "❌ <b>This site is not supported</b>\n\nAvailable: TikTok • Instagram • YouTube • X • Facebook • Snapchat • Pinterest • Threads • SoundCloud",
        "send_link": "📎 <b>Send me</b> a link 🔗 or a song name 🎵",
        "profile": (
            "👤 <b>Your profile</b>\n\n"
            "🆔 ID: <code>{id}</code>\n"
            "📛 Name: {name}\n"
            "🌐 Language: {lang}\n"
            "📥 Total downloads: <b>{count}</b>\n"
            "📊 Today: <b>{used}/{limit}</b>"),
        "money": "💎 <b>Support & subscriptions</b>\n\nFor questions or subscriptions contact the owner:\n👤 {owner}",
        "back": "🔙 Back",
        "lang_ask": "🌐 <b>Choose your language</b>\nاختر لغتك 👇",
        "b_dl": "📥 Download", "b_profile": "👤 Profile", "b_money": "💎 Support",
        "b_lang": "🌐 Language", "b_help": "📖 Help",
        "by": "via",
    },
}


def t(lang, key, **kw):
    txt = TEXTS.get(lang, TEXTS["ar"]).get(key, key)
    try:
        return txt.format(**kw)
    except (KeyError, IndexError):
        return txt


def esc(s):
    return html.escape(str(s or ""), quote=False)


# ═════════════════════════ helpers ═════════════════════════
URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
SUB_RE = re.compile(r"^@[A-Za-z][A-Za-z0-9_]{4,31}$")
LAST = {}
ACTIVE = set()
BG = set()
SEM = asyncio.Semaphore(CONCURRENT)


def allowed_url(url):
    """Allowlist only: blocks internal addresses, raw IPs and odd schemes (SSRF protection)."""
    try:
        p = urlparse(url)
    except ValueError:
        return False
    if p.scheme not in ("http", "https") or p.username or p.password:
        return False
    host = (p.hostname or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in ALLOWED_HOSTS)


def lang_of(user, row=None):
    if row and row["lang"]:
        return row["lang"]
    return "en" if (user.language_code or "").lower().startswith("en") else "ar"


def main_kb(l):
    return M([
        [B(t(l, "b_dl"), callback_data="m:dl")],
        [B(t(l, "b_profile"), callback_data="m:profile"), B(t(l, "b_money"), callback_data="m:money")],
        [B(t(l, "b_lang"), callback_data="m:lang"), B(t(l, "b_help"), callback_data="m:help")],
    ])


def back_kb(l):
    return M([[B(t(l, "back"), callback_data="m:back")]])


def fmt_kb(l, code, images=False):
    rows = [[B(t(l, "video"), callback_data=f"dl:video:{code}"), B(t(l, "audio"), callback_data=f"dl:audio:{code}")],
            [B(t(l, "voice"), callback_data=f"dl:voice:{code}")]]
    if images:
        rows[1].append(B(t(l, "images"), callback_data=f"dl:images:{code}"))
    return M(rows)


def gate_kb(l, chats):
    rows = [[B(f"{t(l, 'subscribe')} {c}", url=f"https://t.me/{c.lstrip('@')}")] for c in chats]
    rows.append([B(t(l, "verify"), callback_data="chk")])
    return M(rows)


def spawn(coro):
    task = asyncio.create_task(coro)
    BG.add(task)
    task.add_done_callback(BG.discard)


async def show(q, bot, uid, text, kb=None):
    """Edit the menu message in place (clean UI); fall back to a new message."""
    try:
        await q.edit_message_text(text, parse_mode=HTML, reply_markup=kb)
    except BadRequest as e:
        if "not modified" in str(e).lower():
            return
        await bot.send_message(uid, text, parse_mode=HTML, reply_markup=kb)
    except TelegramError:
        await bot.send_message(uid, text, parse_mode=HTML, reply_markup=kb)


async def safe_edit(msg, text):
    try:
        await msg.edit_text(text, parse_mode=HTML)
    except TelegramError:
        pass


async def missing_subs(bot, uid):
    """Fail-closed: if membership cannot be verified, the user counts as not subscribed."""
    if db.get("force") != "1" or uid in ADMIN_IDS:
        return []
    miss = []
    for r in db.all("SELECT chat FROM forced WHERE active=1"):
        try:
            m = await bot.get_chat_member(r["chat"], uid)
            if m.status in ("left", "kicked") or not getattr(m, "is_member", True):
                miss.append(r["chat"])
        except TelegramError as e:
            log.warning("membership check failed for %s: %s", r["chat"], e)
            miss.append(r["chat"])
    return miss


async def notify_admins(bot, text):
    for aid in ADMIN_IDS:
        try:
            await bot.send_message(aid, text, parse_mode=HTML)
        except TelegramError:
            pass


def upsert(user):
    row = db.one("SELECT id FROM users WHERE id=?", (user.id,))
    uname = f"@{user.username}" if user.username else ""
    if row:
        db.run("UPDATE users SET name=?, username=?, blocked=0 WHERE id=?", (user.first_name or "", uname, user.id))
        return False
    db.run("INSERT INTO users(id,name,username,lang,joined) VALUES(?,?,?,?,?)",
           (user.id, user.first_name or "", uname, None, str(date.today())))
    return True


async def ensure(update, ctx, gate=True):
    """Common guard: ban check, rate limit, forced subscription. Returns the user's language or None."""
    u = update.effective_user
    if not u or u.is_bot:
        return None
    is_new = upsert(u)
    row = db.one("SELECT * FROM users WHERE id=?", (u.id,))
    if row["banned"]:
        return None
    now = time.monotonic()
    if now - LAST.get(u.id, 0) < 0.7:
        return None
    if len(LAST) > 10000:
        LAST.clear()
    LAST[u.id] = now
    l = lang_of(u, row)
    if is_new and db.get("notify_join") == "1":
        total = db.one("SELECT COUNT(*) c FROM users WHERE blocked=0")["c"]
        tag = esc("@" + u.username) if u.username else "—"
        spawn(notify_admins(ctx.bot, f"👾 <b>مستخدم جديد / New user</b>\n\n👤 {esc(u.first_name)}\n🔗 {tag}\n🆔 <code>{u.id}</code>\n👥 {total}"))
    if gate:
        miss = await missing_subs(ctx.bot, u.id)
        if miss:
            await ctx.bot.send_message(u.id, t(l, "must_join"), parse_mode=HTML, reply_markup=gate_kb(l, miss))
            return None
    return l


# ═════════════════════════ cookies / proxy / yt-dlp ═════════════════════════
def ydl_opts(**extra):
    o = {"quiet": True, "no_warnings": True, "socket_timeout": 20, "retries": 2}
    if PROXY_URL:
        o["proxy"] = PROXY_URL
    if os.path.isfile(COOKIES_PATH):
        o["cookiefile"] = COOKIES_PATH
    o.update(extra)
    return o


def write_cookies(data: bytes):
    os.makedirs(os.path.dirname(COOKIES_PATH), exist_ok=True)
    fd = os.open(COOKIES_PATH, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def cookie_lines(text):
    return sum(1 for ln in text.splitlines() if ln and not ln.startswith("#") and len(ln.split("\t")) >= 7)


def load_cookies_from_env():
    b64 = os.environ.get("COOKIES_B64", "").strip()
    if b64 and not os.path.isfile(COOKIES_PATH):
        try:
            write_cookies(base64.b64decode(b64))
            log.info("cookies loaded from COOKIES_B64")
        except Exception as e:  # noqa: BLE001
            log.warning("bad COOKIES_B64: %s", e)


def search_yt(query, limit=10):
    with yt_dlp.YoutubeDL(ydl_opts(extract_flat=True)) as y:
        info = y.extract_info(f"ytsearch{limit}:{query}", download=False)
    out = []
    for e in (info.get("entries") or []):
        if e and e.get("id"):
            out.append((e.get("title") or "?", int(e.get("duration") or 0), f"https://www.youtube.com/watch?v={e['id']}"))
    return out


def fetch(url, kind, tmp):
    opts = ydl_opts(noplaylist=True, restrictfilenames=True, max_filesize=MAX_BYTES,
                    match_filter=yt_dlp.utils.match_filter_func(f"!is_live & duration <?{MAX_DURATION}"),
                    outtmpl=os.path.join(tmp, "%(id)s.%(ext)s"))
    if kind == "video":
        opts["format"] = "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]/bv*[height<=720]+ba/b"
        opts["merge_output_format"] = "mp4"
    else:
        opts["format"] = "bestaudio/best"
        codec = "opus" if kind == "voice" else "m4a"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": codec, "preferredquality": "128"}]
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
    if info and info.get("entries"):
        info = next((e for e in info["entries"] if e), info)
    files = [os.path.join(tmp, f) for f in os.listdir(tmp) if not f.endswith((".part", ".ytdl"))]
    if not files:
        raise RuntimeError("no file produced")
    return max(files, key=os.path.getsize), (info or {})


):
    with yt_dlp.YoutubeDL(ydl_opts(noplaylist=False)) as y:
        info = y.extract_info(url, download=False)
    imgs = []
    for e in (info.get("entries") or [info]):
        if not e:
            continue
        cands = [e.get("thumbnail")] + [x.get("url") for x in (e.get("thumbnails") or [])]
        if e.get("ext") in ("jpg", "jpeg", "png", "webp"):
            cands.insert(0, e.get("url"))
        for u in cands:
            if u and u.startswith("https://") and u not in imgs:
                imgs.append(u)
                break
    return imgs[:10], info.get("title") or "Snookita"


def classify(err):
    low = str(err).lower()
    if any(k in low for k in ("sign in", "log in", "login", "private", "cookies", "not a bot", "members-only")):
        return "err_login"
    if any(k in low for k in ("larger than", "too large", "max-filesize")):
        return "err_big"
    if any(k in low for k in ("unavailable", "removed", "not available", "deleted", "does not exist", "404")):
        return "err_unavail"
    return "fail"


# ═════════════════════════ download flow ═════════════════════════
def make_caption(kind, info, path, bot_name, l):
    icon = {"video": "🎬", "audio": "🎵", "voice": "🎤"}[kind]
    title = esc((info.get("title") or "Snookita")[:150])
    parts = []
    if info.get("uploader"):
        parts.append(f"👤 {esc(str(info['uploader'])[:30])}")
    d = int(info.get("duration") or 0)
    if d:
        parts.append(f"⏱ {d // 60}:{d % 60:02d}")
    parts.append(f"💾 {os.path.getsize(path) / 1048576:.1f}MB")
    return f"{icon} <b>{title}</b>\n\n{'  •  '.join(parts)}\n\n✅ {t(l, 'by')} @{bot_name}"


async def upload(bot, uid, path, title, kind, caption):
    action = {"video": "upload_video", "audio": "upload_voice", "voice": "upload_voice"}[kind]
    try:
        await bot.send_chat_action(uid, action)
    except TelegramError:
        pass
    kw = {"read_timeout": 180, "write_timeout": 180, "connect_timeout": 30}
    with open(path, "rb") as f:
        if kind == "video":
            try:
                await bot.send_video(uid, f, caption=caption, parse_mode=HTML, supports_streaming=True, **kw)
            except BadRequest:
                f.seek(0)
                await bot.send_document(uid, f, caption=caption, parse_mode=HTML, **kw)
        elif kind == "voice":
            await bot.send_voice(uid, f, caption=caption, parse_mode=HTML, **kw)
        else:
            await bot.send_audio(uid, f, title=title[:100], caption=caption, parse_mode=HTML, **kw)


ALERT_AT = 0.0


async def maybe_alert(bot, err):
    """Warn admins (max once/hour) when the server IP is blocked or cookies are needed."""
    global ALERT_AT
    low = err.lower()
    if any(k in low for k in ("sign in to confirm", "not a bot", "429", "cookies")) and time.time() - ALERT_AT > 3600:
        ALERT_AT = time.time()
        await notify_admins(bot, "⚠️ <b>التحميل محجوب مؤقتاً</b> (فحص بوت أو حد طلبات).\n"
                                 "📎 أرسل ملف cookies.txt جديداً للبوت، و/أو ضع PROXY_URL.")


async def run_download(ctx, uid, code, kind, l):
    url = db.link(code)
    if not url or not allowed_url(url):
        await ctx.bot.send_message(uid, t(l, "expired"), parse_mode=HTML)
        return
    if uid in ACTIVE:
        await ctx.bot.send_message(uid, t(l, "busy"))
        return
    if uid not in ADMIN_IDS and db.used_today(uid) >= DAILY_LIMIT:
        await ctx.bot.send_message(uid, t(l, "limit", n=DAILY_LIMIT), parse_mode=HTML)
        return
    ACTIVE.add(uid)
    status = await ctx.bot.send_message(uid, t(l, "st_download"), parse_mode=HTML)
    try:
        async with SEM:
            if kind == "images":
                imgs, title = await asyncio.to_thread(gallery, url)
                if not imgs:
                    raise RuntimeError("no images")
                await safe_edit(status, t(l, "st_upload"))
                cap = f"🖼️ <b>{esc(title[:200])}</b>\n\n✅ {t(l, 'by')} @{ctx.bot.username}"
                media = [InputMediaPhoto(u, caption=cap if i == 0 else None, parse_mode=HTML if i == 0 else None)
                         for i, u in enumerate(imgs)]
                await ctx.bot.send_media_group(uid, media, read_timeout=60, write_timeout=60)
            else:
                with tempfile.TemporaryDirectory() as tmp:
                    path, info = await asyncio.to_thread(fetch, url, kind, tmp)
                    if os.path.getsize(path) > MAX_BYTES:
                        raise RuntimeError("file too large")
                    await safe_edit(status, t(l, "st_upload"))
                    cap = make_caption(kind, info, path, ctx.bot.username, l)
                    await upload(ctx.bot, uid, path, info.get("title") or "Snookita", kind, cap)
        db.add_use(uid)
    except Exception as e:  # noqa: BLE001 - friendly message to user, details to log
        log.warning("download failed (%s): %s", kind, e)
        spawn(maybe_alert(ctx.bot, str(e)))
        await ctx.bot.send_message(uid, t(l, classify(e)), parse_mode=HTML)
    finally:
        ACTIVE.discard(uid)
        try:
            await status.delete()
        except TelegramError:
            pass


# ═════════════════════════ user handlers ═════════════════════════
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    l = await ensure(update, ctx, gate=False)
    if not l:
        return
    u = update.effective_user
    if u.id in ADMIN_IDS:
        await send_admin_panel(ctx.bot, u.id)
        return
    miss = await missing_subs(ctx.bot, u.id)
    if miss:
        await update.message.reply_text(t(l, "must_join"), parse_mode=HTML, reply_markup=gate_kb(l, miss))
        return
    await update.message.reply_text(t(l, "welcome", name=esc(u.first_name or ""), limit=DAILY_LIMIT),
                                    parse_mode=HTML, reply_markup=main_kb(l))


async def cmd_help(update, ctx):
    l = await ensure(update, ctx)
    if l:
        await update.message.reply_text(t(l, "help"), parse_mode=HTML)


def profile_text(u, l):
    row = db.one("SELECT downloads FROM users WHERE id=?", (u.id,))
    return t(l, "profile", id=u.id, name=esc(u.first_name), lang="العربية 🇸🇦" if l == "ar" else "English 🇺🇸",
             count=row["downloads"] if row else 0, used=db.used_today(u.id), limit=DAILY_LIMIT)


async def cmd_profile(update, ctx):
    l = await ensure(update, ctx)
    if l:
        await update.message.reply_text(profile_text(update.effective_user, l), parse_mode=HTML)


async def on_text(update, ctx):
    l = await ensure(update, ctx)
    if not l:
        return
    text = (update.message.text or "").strip()
    m = URL_RE.search(text)
    if m:
        url = m.group(0)
        if not allowed_url(url):
            await update.message.reply_text(t(l, "unsupported"), parse_mode=HTML)
            return
        code = db.add_link(url)
        await update.message.reply_text(t(l, "choose") + t(l, "choose_img"), parse_mode=HTML,
                                        reply_markup=fmt_kb(l, code, images=True))
        return
    q = text[:100]
    if len(q) < 2:
        return
    wait = await update.message.reply_text(t(l, "searching", q=esc(q)), parse_mode=HTML)
    try:
        async with SEM:
            results = await asyncio.to_thread(search_yt, q)
    except Exception as e:  # noqa: BLE001
        log.warning("search failed: %s", e)
        spawn(maybe_alert(ctx.bot, str(e)))
        results = []
    try:
        await wait.delete()
    except TelegramError:
        pass
    if not results:
        await update.message.reply_text(t(l, "no_results"), parse_mode=HTML)
        return
    rows = []
    for title, dur, url in results:
        code = db.add_link(url)
        rows.append([B(f"🎵 {title[:40]} • ⏱{dur // 60}:{dur % 60:02d}", callback_data=f"pick:{code}")])
    await update.message.reply_text(t(l, "results", q=esc(q), n=len(results)), parse_mode=HTML, reply_markup=M(rows))


async def on_callback(update, ctx):
    q = update.callback_query
    try:
        await q.answer()
    except TelegramError:
        pass
    data = q.data or ""
    uid = q.from_user.id
    name = esc(q.from_user.first_name)

    if data.startswith("adm:"):
        await admin_callback(update, ctx, data)
        return

    if data.startswith("lang:"):
        new = "en" if data.endswith("en") else "ar"
        upsert(q.from_user)
        db.run("UPDATE users SET lang=? WHERE id=?", (new, uid))
        await show(q, ctx.bot, uid, t(new, "welcome", name=name, limit=DAILY_LIMIT), main_kb(new))
        return

    l = await ensure(update, ctx, gate=(data != "chk"))
    if not l:
        return

    if data == "chk":
        miss = await missing_subs(ctx.bot, uid)
        if miss:
            await show(q, ctx.bot, uid, t(l, "still_missing"), gate_kb(l, miss))
        else:
            await show(q, ctx.bot, uid, t(l, "joined_ok") + "\n\n" + t(l, "welcome", name=name, limit=DAILY_LIMIT), main_kb(l))
    elif data == "m:back":
        await show(q, ctx.bot, uid, t(l, "welcome", name=name, limit=DAILY_LIMIT), main_kb(l))
    elif data == "m:dl":
        await ctx.bot.send_message(uid, t(l, "send_link"), parse_mode=HTML)
    elif data == "m:help":
        await show(q, ctx.bot, uid, t(l, "help"), back_kb(l))
    elif data == "m:profile":
        await show(q, ctx.bot, uid, profile_text(q.from_user, l), back_kb(l))
    elif data == "m:money":
        await show(q, ctx.bot, uid, t(l, "money", owner=esc(OWNER or "-")), back_kb(l))
    elif data == "m:lang":
        await show(q, ctx.bot, uid, t(l, "lang_ask"), M([
            [B("🇸🇦 العربية", callback_data="lang:ar"), B("🇺🇸 English", callback_data="lang:en")],
            [B(t(l, "back"), callback_data="m:back")]]))
    elif data.startswith("pick:"):
        code = data[5:]
        if not db.link(code):
            await ctx.bot.send_message(uid, t(l, "expired"), parse_mode=HTML)
            return
        await ctx.bot.send_message(uid, t(l, "choose"), parse_mode=HTML, reply_markup=fmt_kb(l, code))
    elif data.startswith("dl:"):
        parts = data.split(":")
        if len(parts) == 3 and parts[1] in ("video", "audio", "voice", "images"):
            await run_download(ctx, uid, parts[2], parts[1], l)


async def on_my_member(update, ctx):
    ev = update.my_chat_member
    if not ev or ev.chat.type != "private":
        return
    u = ev.from_user
    status = ev.new_chat_member.status
    upsert(u)
    if status == "kicked":
        db.run("UPDATE users SET blocked=1 WHERE id=?", (u.id,))
        if db.get("notify_block") == "1":
            n = db.one("SELECT COUNT(*) c FROM users WHERE blocked=1")["c"]
            await notify_admins(ctx.bot, f"🚫 <b>مستخدم حظر البوت</b>\n\n👤 {esc(u.first_name)}\n🆔 <code>{u.id}</code>\n📊 إجمالي المحظورين: {n}")
    elif status == "member":
        db.run("UPDATE users SET blocked=0 WHERE id=?", (u.id,))


# ═════════════════════════ admin ═════════════════════════
def is_admin(update):
    u = update.effective_user
    return bool(u) and u.id in ADMIN_IDS and update.effective_chat.type == "private"


def panel():
    def c(sql, *a):
        return db.one(sql, a)["c"]
    total = c("SELECT COUNT(*) c FROM users")
    blocked = c("SELECT COUNT(*) c FROM users WHERE blocked=1")
    banned = c("SELECT COUNT(*) c FROM users WHERE banned=1")
    new = c("SELECT COUNT(*) c FROM users WHERE joined=?", str(date.today()))
    dls = c("SELECT COALESCE(SUM(downloads),0) c FROM users")
    ok = lambda k: "✅" if db.get(k) == "1" else "❌"  # noqa: E731
    ck = "✅" if os.path.isfile(COOKIES_PATH) else "❌"
    px = "✅" if PROXY_URL else "❌"
    text = (f"🤖 <b>لوحة التحكم</b>\n\n"
            f"👥 المستخدمون: <b>{total}</b>\n🆕 جدد اليوم: <b>{new}</b>\n"
            f"🚫 حظروا البوت: {blocked}\n⛔ محظورون: {banned}\n📥 التحميلات: <b>{dls}</b>\n\n"
            f"🍪 الكوكيز: {ck}   🌍 البروكسي: {px}\n\n"
            "📋 <b>الأوامر:</b>\n"
            "/addsub @قناة — إضافة اشتراك إجباري\n/delsub @قناة — حذف اشتراك\n/subs — عرض الاشتراكات\n"
            "/ban id — حظر\n/unban id — فك الحظر\n"
            "/cookies — حالة الكوكيز\n/delcookies — حذفها\n"
            "/broadcast — إذاعة (بالرد على رسالة)\n\n"
            "📎 لتحديث الكوكيز: أرسل ملف cookies.txt للبوت.")
    kb = M([[B(f"🔒 الاشتراك الإجباري {ok('force')}", callback_data="adm:force")],
            [B(f"🔔 إشعار الدخول {ok('notify_join')}", callback_data="adm:notify_join"),
             B(f"🚫 إشعار الحظر {ok('notify_block')}", callback_data="adm:notify_block")],
            [B("🔄 تحديث", callback_data="adm:refresh")]])
    return text, kb


async def send_admin_panel(bot, uid):
    text, kb = panel()
    await bot.send_message(uid, text, parse_mode=HTML, reply_markup=kb)


async def admin_callback(update, ctx, data):
    q = update.callback_query
    if q.from_user.id not in ADMIN_IDS:
        return
    key = data[4:]
    if key in ("force", "notify_join", "notify_block"):
        db.set(key, "0" if db.get(key) == "1" else "1")
    text, kb = panel()
    try:
        await q.edit_message_text(text, parse_mode=HTML, reply_markup=kb)
    except BadRequest:
        pass


async def cmd_addsub(update, ctx):
    if not is_admin(update):
        return
    arg = ctx.args[0] if ctx.args else ""
    if not SUB_RE.match(arg):
        await update.message.reply_text("📌 الاستخدام: /addsub @اسم_القناة\n(قنوات أو مجموعات عامة فقط)")
        return
    if db.one("SELECT COUNT(*) c FROM forced")["c"] >= 10:
        await update.message.reply_text("⚠️ الحد الأقصى 10 اشتراكات.")
        return
    try:
        me = await ctx.bot.get_chat_member(arg, ctx.bot.id)
    except TelegramError:
        await update.message.reply_text("❌ لا يستطيع البوت الوصول لهذه القناة.\nأضفه مشرفاً فيها أولاً ثم أعد المحاولة.")
        return
    if me.status not in ("administrator", "creator"):
        await update.message.reply_text("❌ يجب أن يكون البوت مشرفاً في القناة ليتحقق من الأعضاء.")
        return
    db.run("INSERT OR REPLACE INTO forced(chat,active) VALUES(?,1)", (arg,))
    await update.message.reply_text(f"✅ تمت إضافة {arg} للاشتراك الإجباري.")


async def cmd_delsub(update, ctx):
    if not is_admin(update):
        return
    arg = ctx.args[0] if ctx.args else ""
    db.run("DELETE FROM forced WHERE chat=?", (arg,))
    await update.message.reply_text(f"🗑️ تم حذف {arg}")


async def cmd_subs(update, ctx):
    if not is_admin(update):
        return
    rows = db.all("SELECT chat FROM forced")
    await update.message.reply_text("🔒 الاشتراكات الإجبارية:\n" + "\n".join(r["chat"] for r in rows) if rows else "لا توجد اشتراكات إجبارية.")


async def cmd_ban(update, ctx, value=1):
    if not is_admin(update):
        return
    if not ctx.args or not ctx.args[0].isdigit():
        await update.message.reply_text("📌 الاستخدام: /ban 123456  أو  /unban 123456")
        return
    uid = int(ctx.args[0])
    if uid in ADMIN_IDS:
        await update.message.reply_text("⚠️ لا يمكن حظر أدمن.")
        return
    db.run("UPDATE users SET banned=? WHERE id=?", (value, uid))
    await update.message.reply_text("✅ تم.")


async def cmd_unban(update, ctx):
    await cmd_ban(update, ctx, 0)


async def on_document(update, ctx):
    """Admin sends cookies.txt (Netscape format) -> saved privately, message deleted."""
    if not is_admin(update):
        return
    d = update.message.document
    if not d or (d.file_size or 0) > 2_000_000 or not (d.file_name or "").lower().endswith((".txt", ".cookies")):
        return
    data = bytes(await (await d.get_file()).download_as_bytearray())
    n = cookie_lines(data.decode("utf-8", "ignore"))
    if n == 0:
        await update.message.reply_text("❌ الملف ليس بصيغة cookies.txt (Netscape) صحيحة.")
        return
    write_cookies(data)
    try:
        await update.message.delete()
    except TelegramError:
        pass
    await ctx.bot.send_message(update.effective_user.id, f"✅ تم حفظ الكوكيز ({n} سجل).\n🧹 حُذف الملف من المحادثة حفاظاً على أمان حسابك.")


async def cmd_cookies(update, ctx):
    if not is_admin(update):
        return
    px = "مفعّل ✅" if PROXY_URL else "غير مفعّل ❌"
    if os.path.isfile(COOKIES_PATH):
        age = int((time.time() - os.path.getmtime(COOKIES_PATH)) / 86400)
        await update.message.reply_text(f"🍪 الكوكيز: موجودة (آخر تحديث قبل {age} يوم)\n🌍 البروكسي: {px}")
    else:
        await update.message.reply_text(f"🍪 الكوكيز: غير موجودة\n🌍 البروكسي: {px}\n\n📎 أرسل ملف cookies.txt للبوت لتفعيلها.")


async def cmd_delcookies(update, ctx):
    if not is_admin(update):
        return
    try:
        os.remove(COOKIES_PATH)
    except FileNotFoundError:
        pass
    await update.message.reply_text("🗑️ تم حذف الكوكيز.")


async def do_broadcast(bot, admin_id, from_chat, msg_id, ids):
    ok = fail = 0
    for uid in ids:
        for _ in range(2):
            try:
                await bot.copy_message(uid, from_chat, msg_id)
                ok += 1
                break
            except RetryAfter as e:
                await asyncio.sleep(e.retry_after + 1)
            except Forbidden:
                db.run("UPDATE users SET blocked=1 WHERE id=?", (uid,))
                fail += 1
                break
            except TelegramError:
                fail += 1
                break
        await asyncio.sleep(0.05)
    await bot.send_message(admin_id, f"📣 <b>انتهت الإذاعة</b>\n\n✅ وصلت: {ok}\n❌ فشلت: {fail}", parse_mode=HTML)


async def cmd_broadcast(update, ctx):
    if not is_admin(update):
        return
    src = update.message.reply_to_message
    if not src:
        await update.message.reply_text("📌 ارسل الرسالة التي تريد إذاعتها، ثم ردّ عليها بالأمر /broadcast")
        return
    ids = [r["id"] for r in db.all("SELECT id FROM users WHERE blocked=0 AND banned=0")]
    await update.message.reply_text(f"🚀 جاري الإرسال إلى {len(ids)} مستخدم...")
    spawn(do_broadcast(ctx.bot, update.effective_user.id, src.chat_id, src.message_id, ids))


async def on_error(update, ctx):
    log.error("unhandled error", exc_info=ctx.error)


async def post_init(app):
    try:
        await app.bot.set_my_commands([
            BotCommand("start", "🚀 البداية / Start"),
            BotCommand("help", "📖 المساعدة / Help"),
            BotCommand("profile", "👤 ملفي / Profile"),
        ])
    except TelegramError as e:
        log.warning("set_my_commands failed: %s", e)


# ═════════════════════════ main ═════════════════════════
def main():
    app = Application.builder().token(TOKEN).concurrent_updates(True).post_init(post_init).build()
    private = filters.ChatType.PRIVATE
    for name, fn in [("start", cmd_start), ("help", cmd_help), ("profile", cmd_profile),
                     ("addsub", cmd_addsub), ("delsub", cmd_delsub), ("subs", cmd_subs),
                     ("ban", cmd_ban), ("unban", cmd_unban), ("cookies", cmd_cookies),
                     ("delcookies", cmd_delcookies), ("broadcast", cmd_broadcast)]:
        app.add_handler(CommandHandler(name, fn, filters=private))
    app.add_handler(MessageHandler(private & filters.Document.ALL, on_document))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(ChatMemberHandler(on_my_member, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(MessageHandler(private & filters.TEXT & ~filters.COMMAND, on_text))
    app.add_error_handler(on_error)
    load_cookies_from_env()
    log.info("Snookita started | db=%s | proxy=%s | cookies=%s", DB_PATH, bool(PROXY_URL), os.path.isfile(COOKIES_PATH))
    app.run_polling(allowed_updates=["message", "callback_query", "my_chat_member"], drop_pending_updates=True)


if __name__ == "__main__":
    main()
