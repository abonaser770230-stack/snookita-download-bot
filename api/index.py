import json
import os
import requests
from http.server import BaseHTTPRequestHandler

TOKEN = os.environ.get("BOT_TOKEN")
API = f"https://api.telegram.org/bot{TOKEN}"

ADMIN_IDS = [5529009159]
LOG_CHAT_ID = "@SmartAI_Ar"

SETTINGS = {
    "bots": "https://t.me/SmartAI_Ar",
    "blog": "",
    "channels": "https://t.me/SmartAI_Ar",
    "channel": "@T5llT",
}

USERS = {}
LANGS = {}
PENDING = {}
TOTAL_USERS = 0
TOTAL_BLOCKED = 0

# ===== اصلاح العناوين - عشان < > & ما تكسر الرسالة =====
def clean(s):
    if not s:
        return "Snookita"
    return str(s).replace("&", "").replace("<", "").replace(">", "").replace('"', "").replace("'", "")[:90]

TEXTS = {
    "ar": {
        "start": "👋 اهلاً {name}\n\n✨ انا <b>Snookita</b> مساعدك الذكي للتحميل.\n\n📥 ارسل اي رابط وسأجهزه لك فوراً.\n\n🎬 فيديو • 🎵 موسيقى • 🖼️ صور\nمن جميع المواقع\nTikTok • Instagram • YouTube • Facebook • X\n\n👇 اختر من القائمة:",
        "help": "📖 <b>كيف تستخدم Snookita؟</b>\n\n1️⃣ انسخ رابط المنشور\n2️⃣ ارسله هنا\n3️⃣ اختر فيديو او موسيقى او صور\n4️⃣ بيوصلك كامل\n\n💡 الصور تجي كلها مرة وحدة كألبوم\n👥 يعمل داخل القروبات ايضاً",
        "profile": "👤 <b>ملفك في Snookita</b>\n\n🆔 الايدي: {id}\n👤 الاسم: {name}\n🌐 اللغة: {lang}\n⭐ الباقة: {plan}\n📥 تحميلاتك: {count}",
        "premium": "⭐ <b>Snookita Premium</b>\n\n✅ بدون اعلانات\n✅ سرعة اعلى\n✅ جودة كاملة\n✅ اولوية في التحميل\n\nللاشتراك تواصل مع الادارة.",
        "lang_ask": "🌐 اختر لغتك / Choose your language:",
        "must_join": "🔒 <b>للمتابعة، اشترك في قناتنا اولاً</b>\n\nاشترك وبعدين اضغط زر <b>تحققت ✅</b>",
        "joined_ok": "✅ تم التحقق، اهلاً فيك! الحين ارسل الرابط.",
        "send_link": "📎 ارسل رابط الفيديو او الموسيقى او الصور",
        "downloading": "⏳ جاري تجهيز الملف لك، انتظر ثواني...",
        "choose": "🎯 <b>وش تبغى تحمل؟</b>\n\nاختر نوع التحميل:",
        "fail": "❌ <b>ما قدرت احمل هذا الرابط</b>\n\nتأكد ان الرابط صحيح وان المنشور مو خاص او محذوف",
        "broadcast_ok": "✅ تم ارسال الاذاعة لـ {n} مستخدم",
        "not_admin": "⛔ هذا الامر للادارة فقط"
    },
    "en": {
        "start": "👋 Welcome {name}\n\n✨ I'm <b>Snookita</b>, your smart downloader.\n\n📥 Send any link and I'll get it for you.\n\n🎬 Video • 🎵 Music • 🖼️ Photos\nFrom all sites\nTikTok • Instagram • YouTube • Facebook • X\n\n👇 Choose from menu:",
        "help": "📖 <b>How to use Snookita?</b>\n\n1️⃣ Copy post link\n2️⃣ Send it here\n3️⃣ Choose video / music / photos\n4️⃣ Done!\n\n💡 Photos come all together as album\n👥 Works in groups too",
        "profile": "👤 <b>Your Snookita Profile</b>\n\n🆔 ID: {id}\n👤 Name: {name}\n🌐 Language: {lang}\n⭐ Plan: {plan}\n📥 Downloads: {count}",
        "premium": "⭐ <b>Snookita Premium</b>\n\n✅ No ads\n✅ Faster speed\n✅ Full quality\n✅ Priority download\n\nContact support to subscribe.",
        "lang_ask": "🌐 Choose your language / اختر لغتك:",
        "must_join": "🔒 <b>Please join our channel first</b>\n\nJoin then tap <b>Verified ✅</b>",
        "joined_ok": "✅ Verified! Now send the link.",
        "send_link": "📎 Send video / music / photos link",
        "downloading": "⏳ Preparing your file, wait few seconds...",
        "choose": "🎯 <b>What do you want?</b>\n\nChoose download type:",
        "fail": "❌ <b>Could not download this link</b>\n\nMake sure link is correct and not private",
        "broadcast_ok": "✅ Broadcast sent to {n} users",
        "not_admin": "⛔ Admins only"
    }
}

def get_lang(user):
    uid = user.get("id")
    if uid in LANGS:
        return LANGS[uid]
    code = user.get("language_code", "ar")
    return "en" if code and code.startswith("en") else "ar"

def send(chat_id, text, reply_markup=None):
    data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        data["reply_markup"] = json.dumps(reply_markup)
    try:
        requests.post(f"{API}/sendMessage", json=data, timeout=20)
    except:
        pass

def send_log(text):
    if LOG_CHAT_ID:
        send(LOG_CHAT_ID, text)

def main_menu(lang):
    buttons = [
        [{"text": "📥 تحميل / Download" if lang == "ar" else "📥 Download", "callback_data": "dl"}],
        [{"text": "👤 ملفي" if lang == "ar" else "👤 My Profile", "callback_data": "profile"},
         {"text": "⭐ بريميوم" if lang == "ar" else "⭐ Premium", "callback_data": "premium"}],
    ]
    extra = []
    if SETTINGS["bots"]:
        extra.append({"text": "🤖 بوتاتنا", "url": SETTINGS["bots"]})
    if SETTINGS["blog"]:
        extra.append({"text": "📝 المدونة", "url": SETTINGS["blog"]})
    if SETTINGS["channels"]:
        extra.append({"text": "📢 قنواتنا", "url": SETTINGS["channels"]})
    for i in range(0, len(extra), 2):
        buttons.append(extra[i:i+2])
    buttons.append([{"text": "🌐 اللغة" if lang == "ar" else "🌐 Language", "callback_data": "lang"},
                    {"text": "📖 المساعدة" if lang == "ar" else "📖 Help", "callback_data": "help"}])
    return {"inline_keyboard": buttons}

def check_join(user_id):
    ch = SETTINGS["channel"]
    if not ch:
        return True
    try:
        r = requests.get(f"{API}/getChatMember", params={"chat_id": ch, "user_id": user_id}, timeout=10).json()
        return r.get("result", {}).get("status") in ["member", "administrator", "creator"]
    except:
        return True

def join_keyboard():
    ch = SETTINGS["channel"].replace("@", "")
    return {"inline_keyboard": [[{"text": "📢 اشترك في القناة", "url": f"https://t.me/{ch}"}], [{"text": "✅ تحققت", "callback_data": "check_join"}]]}

def choose_keyboard(lang):
    if lang == "ar":
        return {"inline_keyboard": [
            [{"text": "🎬 فيديو", "callback_data": "get_video"}, {"text": "🎵 موسيقى", "callback_data": "get_audio"}],
            [{"text": "🖼️ صور - الالبوم كامل", "callback_data": "get_images"}]
        ]}
    return {"inline_keyboard": [
        [{"text": "🎬 Video", "callback_data": "get_video"}, {"text": "🎵 Music", "callback_data": "get_audio"}],
        [{"text": "🖼️ Photos - Full Album", "callback_data": "get_images"}]
    ]}

def extract_gallery(url):
    try:
        import yt_dlp
        opts = {"quiet": True, "no_warnings": True, "noplaylist": False, "extract_flat": False}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            images = []
            title = clean(info.get("title", "Snookita"))
            if "entries" in info and info["entries"]:
                for e in info["entries"]:
                    if not e:
                        continue
                    img = e.get("thumbnail") or e.get("url")
                    if img and img not in images:
                        images.append(img)
            if not images:
                thumbs = info.get("thumbnails", []) or []
                for th in thumbs:
                    u = th.get("url")
                    if u and u not in images:
                        images.append(u)
                if not images and info.get("thumbnail"):
                    images.append(info.get("thumbnail"))
                if info.get("ext") in ["jpg", "jpeg", "png", "webp"] and info.get("url"):
                    images = [info.get("url")]
            return {"images": images[:10], "title": title, "count": len(images)}
    except Exception as e:
        print("GALLERY ERROR:", e)
    return {"images": [], "title": "Snookita", "count": 0}

def extract_media(url, mode):
    try:
        import yt_dlp
        if mode == "audio":
            opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "bestaudio/best", "extract_flat": False}
        else:
            opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "mp4/best/bestvideo+bestaudio", "extract_flat": False}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = clean(info.get("title", "Snookita"))
            if "entries" in info and info["entries"]:
                info = info["entries"][0]
                title = clean(info.get("title", title))
            direct = info.get("url")
            if not direct:
                fmts = info.get("formats", [])
                if fmts:
                    if mode == "audio":
                        for f in fmts:
                            if f.get("acodec") != "none" and f.get("vcodec") == "none":
                                direct = f.get("url"); break
                    if not direct:
                        for f in reversed(fmts):
                            if f.get("ext") == "mp4" and f.get("url"):
                                direct = f.get("url"); break
                    if not direct and fmts:
                        direct = fmts[-1].get("url")
            return {"url": direct, "title": title}
    except Exception as e:
        print("EXTRACT ERROR:", e)
        return None
    return None

def send_album(chat_id, images, title):
    for i in range(0, len(images), 10):
        batch = images[i:i+10]
        media = []
        for idx, img in enumerate(batch):
            item = {"type": "photo", "media": img}
            if idx == 0 and i == 0:
                item["caption"] = f"🖼️ <b>{title}</b>\n\n📸 عدد الصور: {len(images)}\n✅ بواسطة Snookita"
                item["parse_mode"] = "HTML"
            media.append(item)
        try:
            r = requests.post(f"{API}/sendMediaGroup", json={"chat_id": chat_id, "media": media}, timeout=40)
            if r.status_code != 200:
                for img in batch:
                    requests.post(f"{API}/sendDocument", json={"chat_id": chat_id, "document": img, "caption": f"🖼️ {title}"}, timeout=40)
        except Exception as e:
            print("ALBUM ERROR:", e)

def do_download(chat_id, url, mode, lang):
    t = TEXTS[lang]
    send(chat_id, t["downloading"])
    if mode == "images":
        g = extract_gallery(url)
        if not g["images"]:
            send(chat_id, t["fail"]); return
        send_album(chat_id, g["images"], g["title"])
        return
    data = extract_media(url, mode)
    if not data or not data.get("url"):
        send(chat_id, t["fail"]); return
    title = clean(data["title"])
    try:
        if mode == "audio":
            r = requests.post(f"{API}/sendAudio", json={"chat_id": chat_id, "audio": data["url"], "title": title, "caption": f"🎵 <b>{title}</b>\n\n✅ بواسطة Snookita", "parse_mode": "HTML"}, timeout=40)
            if r.status_code != 200:
                requests.post(f"{API}/sendDocument", json={"chat_id": chat_id, "document": data["url"], "caption": f"🎵 <b>{title}</b>\n\n✅ بواسطة Snookita", "parse_mode": "HTML"}, timeout=40)
        else:
            r = requests.post(f"{API}/sendVideo", json={"chat_id": chat_id, "video": data["url"], "caption": f"🎬 <b>{title}</b>\n\n✅ بواسطة Snookita", "parse_mode": "HTML"}, timeout=40)
            if r.status_code != 200:
                requests.post(f"{API}/sendDocument", json={"chat_id": chat_id, "document": data["url"], "caption": f"🎬 <b>{title}</b>\n\n✅ بواسطة Snookita", "parse_mode": "HTML"}, timeout=40)
    except Exception as e:
        print("SEND ERROR:", e)
        send(chat_id, t["fail"])

def process_update(update):
    global TOTAL_USERS, TOTAL_BLOCKED
    if "my_chat_member" in update:
        ev = update["my_chat_member"]
        user = ev.get("from", {})
        status = ev.get("new_chat_member", {}).get("status")
        name = clean(user.get("first_name", ""))
        username = "@" + user.get("username", "") if user.get("username") else "بدون يوزر"
        uid = user.get("id")
        lang_code = user.get("language_code", "ar")
        if status == "member":
            TOTAL_USERS += 1
            send_log(f"🎉 <b>مستخدم جديد في Snookita</b>\n\n👤 الاسم: {name}\n🔗 المعرف: {username}\n🆔 الايدي: <code>{uid}</code>\n🌐 اللغة: {lang_code}\n\n📊 اجمالي المستخدمين: {TOTAL_USERS}")
        elif status in ["kicked", "left"]:
            TOTAL_BLOCKED += 1
            send_log(f"🚫 <b>مستخدم غادر Snookita</b>\n\n👤 الاسم: {name}\n🔗 المعرف: {username}\n🆔 الايدي: <code>{uid}</code>\n🌐 اللغة: {lang_code}\n\n📊 اجمالي المغادرين: {TOTAL_BLOCKED}")
        return

    if "callback_query" in update:
        q = update["callback_query"]
        user = q["from"]
        uid = user["id"]
        lang = get_lang(user)
        t = TEXTS[lang]
        data = q.get("data")
        try:
            requests.post(f"{API}/answerCallbackQuery", json={"callback_query_id": q["id"]}, timeout=10)
        except:
            pass
        if data == "check_join":
            if check_join(uid):
                send(uid, t["joined_ok"])
            else:
                send(uid, t["must_join"], join_keyboard())
            return
        if data == "get_video":
            url = PENDING.get(uid)
            if url:
                USERS[uid] = USERS.get(uid, 0) + 1
                do_download(uid, url, "video", lang)
            else:
                send(uid, t["send_link"])
            return
        if data == "get_audio":
            url = PENDING.get(uid)
            if url:
                USERS[uid] = USERS.get(uid, 0) + 1
                do_download(uid, url, "audio", lang)
            else:
                send(uid, t["send_link"])
            return
        if data == "get_images":
            url = PENDING.get(uid)
            if url:
                USERS[uid] = USERS.get(uid, 0) + 1
                do_download(uid, url, "images", lang)
            else:
                send(uid, t["send_link"])
            return
        if data == "profile":
            send(uid, t["profile"].format(id=uid, name=clean(user.get("first_name", "")), lang=lang, plan="مجاني" if lang == "ar" else "Free", count=USERS.get(uid, 0)))
        elif data == "premium":
            send(uid, t["premium"])
        elif data == "help":
            send(uid, t["help"])
        elif data == "lang":
            send(uid, t["lang_ask"], {"inline_keyboard": [[{"text": "🇸🇦 عربي", "callback_data": "set_ar"}, {"text": "🇺🇸 English", "callback_data": "set_en"}]]})
        elif data == "set_ar":
            LANGS[uid] = "ar"; send(uid, TEXTS["ar"]["start"].format(name=clean(user.get("first_name", ""))), main_menu("ar"))
        elif data == "set_en":
            LANGS[uid] = "en"; send(uid, TEXTS["en"]["start"].format(name=clean(user.get("first_name", ""))), main_menu("en"))
        elif data == "dl":
            send(uid, t["send_link"])
        return

    if "message" in update:
        msg = update["message"]
        user = msg.get("from", {})
        uid = user.get("id")
        chat_id = msg["chat"]["id"]
        text = msg.get("text", "")
        lang = get_lang(user)
        t = TEXTS[lang]
        if uid not in USERS:
            USERS[uid] = 0

        if uid in ADMIN_IDS:
            if text.startswith("/set_bots "):
                SETTINGS["bots"] = text.replace("/set_bots ", "").strip()
                send(chat_id, f"✅ تم تحديث زر بوتاتنا:\n{SETTINGS['bots']}"); return
            if text.startswith("/set_blog "):
                SETTINGS["blog"] = text.replace("/set_blog ", "").strip()
                send(chat_id, f"✅ تم تحديث زر المدونة:\n{SETTINGS['blog']}"); return
            if text.startswith("/set_channels "):
                SETTINGS["channels"] = text.replace("/set_channels ", "").strip()
                send(chat_id, f"✅ تم تحديث زر قنواتنا:\n{SETTINGS['channels']}"); return
            if text.startswith("/set_channel "):
                SETTINGS["channel"] = text.replace("/set_channel ", "").strip()
                send(chat_id, f"✅ تم تحديث الاشتراك الاجباري:\n{SETTINGS['channel']}"); return
            if text == "/del_bots":
                SETTINGS["bots"] = ""; send(chat_id, "🗑️ تم حذف زر بوتاتنا"); return
            if text == "/del_blog":
                SETTINGS["blog"] = ""; send(chat_id, "🗑️ تم حذف زر المدونة"); return
            if text == "/del_channels":
                SETTINGS["channels"] = ""; send(chat_id, "🗑️ تم حذف زر قنواتنا"); return
            if text == "/del_channel":
                SETTINGS["channel"] = ""; send(chat_id, "🗑️ تم حذف الاشتراك الاجباري"); return
            if text == "/settings":
                send(chat_id, f"⚙️ <b>اعدادات Snookita</b>\n\n🤖 بوتاتنا: {SETTINGS['bots'] or 'غير مضاف'}\n📝 المدونة: {SETTINGS['blog'] or 'غير مضاف'}\n📢 قنواتنا: {SETTINGS['channels'] or 'غير مضاف'}\n🔒 اشتراك اجباري: {SETTINGS['channel'] or 'معطل'}"); return
            if text.startswith("/broadcast "):
                btext = text.replace("/broadcast ", "").strip()
                n = 0
                for target in list(USERS.keys()):
                    try:
                        send(target, f"📢 <b>اعلان من Snookita</b>\n\n{btext}"); n += 1
                    except:
                        pass
                send(chat_id, t["broadcast_ok"].format(n=n)); return

        if text.startswith("/broadcast"):
            send(chat_id, t["not_admin"]); return
        if text == "/start":
            send(chat_id, t["start"].format(name=clean(user.get("first_name", ""))), main_menu(lang)); return
        if text == "/help":
            send(chat_id, t["help"]); return
        if text == "/profile":
            send(chat_id, t["profile"].format(id=uid, name=clean(user.get("first_name", "")), lang=lang, plan="مجاني" if lang == "ar" else "Free", count=USERS.get(uid, 0))); return
        if text == "/premium":
            send(chat_id, t["premium"]); return
        if text == "/lang":
            send(chat_id, t["lang_ask"], {"inline_keyboard": [[{"text": "🇸🇦 عربي", "callback_data": "set_ar"}, {"text": "🇺🇸 English", "callback_data": "set_en"}]]}); return
        if "http" in text:
            if not check_join(uid):
                send(chat_id, t["must_join"], join_keyboard()); return
            for word in text.split():
                if word.startswith("http"):
                    PENDING[uid] = word
                    break
            else:
                PENDING[uid] = text
            send(chat_id, t["choose"], choose_keyboard(lang))
            return
        if text and not text.startswith("/"):
            send(chat_id, t["send_link"]); return

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Bot is running!")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        try:
            update = json.loads(body)
            process_update(update)
        except Exception as e:
            print(e)
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, format, *args):
        return
