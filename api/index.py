import os
import json
import requests

TOKEN = os.environ.get("BOT_TOKEN")
API = f"https://api.telegram.org/bot{TOKEN}"

# ========== اعداداتك جاهزة - لا تعدل شي ==========
ADMIN_IDS = [5529009159]
LOG_CHAT_ID = "@SmartAI_Ar"
# ================================================

SETTINGS = {
    "bots": "https://t.me/SmartAI_Ar",
    "blog": "",
    "channels": "https://t.me/SmartAI_Ar",
    "channel": "@T5llT",
}

USERS = {}
LANGS = {}
TOTAL_USERS = 0
TOTAL_BLOCKED = 0

TEXTS = {
    "ar": {
        "start": "👋 اهلاً {name}\n\n✨ انا <b>Snookita</b> مساعدك الذكي للتحميل.\n\n📥 ارسل اي رابط وسأجهزه لك فوراً.\n\n🎬 TikTok • Instagram • YouTube • Facebook • X\n\n👇 اختر من القائمة:",
        "help": "📖 <b>كيف تستخدم Snookita؟</b>\n\n1️⃣ انسخ رابط الفيديو\n2️⃣ ارسله هنا\n3️⃣ انتظر ثواني وبيوصلك\n\n💡 يدعم التحميل بدون علامة مائية\n👥 يعمل داخل القروبات ايضاً",
        "profile": "👤 <b>ملفك في Snookita</b>\n\n🆔 الايدي: {id}\n👤 الاسم: {name}\n🌐 اللغة: {lang}\n⭐ الباقة: {plan}\n📥 تحميلاتك: {count}",
        "premium": "⭐ <b>Snookita Premium</b>\n\n✅ بدون اعلانات\n✅ سرعة اعلى\n✅ جودة كاملة\n✅ اولوية في التحميل\n\nللاشتراك تواصل مع الادارة.",
        "lang_ask": "🌐 اختر لغتك / Choose your language:",
        "must_join": "🔒 <b>للمتابعة، اشترك في قناتنا اولاً</b>\n\nاشترك وبعدين اضغط زر <b>تحققت ✅</b>",
        "joined_ok": "✅ تم التحقق، اهلاً فيك! الحين ارسل الرابط.",
        "send_link": "📎 ارسل رابط الفيديو للتحميل",
        "downloading": "⏳ جاري تجهيز الفيديو لك...",
        "broadcast_ok": "✅ تم ارسال الاذاعة لـ {n} مستخدم",
        "not_admin": "⛔ هذا الامر للادارة فقط"
    },
    "en": {
        "start": "👋 Welcome {name}\n\n✨ I'm <b>Snookita</b>, your smart downloader.\n\n📥 Send any link and I'll get it for you.\n\n🎬 TikTok • Instagram • YouTube • Facebook • X\n\n👇 Choose from menu:",
        "help": "📖 <b>How to use Snookita?</b>\n\n1️⃣ Copy video link\n2️⃣ Send it here\n3️⃣ Wait few seconds\n\n💡 No watermark\n👥 Works in groups too",
        "profile": "👤 <b>Your Snookita Profile</b>\n\n🆔 ID: {id}\n👤 Name: {name}\n🌐 Language: {lang}\n⭐ Plan: {plan}\n📥 Downloads: {count}",
        "premium": "⭐ <b>Snookita Premium</b>\n\n✅ No ads\n✅ Faster speed\n✅ Full quality\n✅ Priority download\n\nContact support to subscribe.",
        "lang_ask": "🌐 Choose your language / اختر لغتك:",
        "must_join": "🔒 <b>Please join our channel first</b>\n\nJoin then tap <b>Verified ✅</b>",
        "joined_ok": "✅ Verified! Now send the link.",
        "send_link": "📎 Send video link to download",
        "downloading": "⏳ Preparing your video...",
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
        requests.post(f"{API}/sendMessage", json=data)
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
        r = requests.get(f"{API}/getChatMember", params={"chat_id": ch, "user_id": user_id}).json()
        return r.get("result", {}).get("status") in ["member", "administrator", "creator"]
    except:
        return True

def join_keyboard():
    ch = SETTINGS["channel"].replace("@", "")
    return {"inline_keyboard": [[{"text": "📢 اشترك في القناة", "url": f"https://t.me/{ch}"}], [{"text": "✅ تحققت", "callback_data": "check_join"}]]}

def handler(request):
    global TOTAL_USERS, TOTAL_BLOCKED
    if request.method == "GET":
        return "Bot is running!", 200
    try:
        update = request.get_json(force=True)
    except:
        return "ok", 200

    if "my_chat_member" in update:
        ev = update["my_chat_member"]
        user = ev.get("from", {})
        status = ev.get("new_chat_member", {}).get("status")
        name = user.get("first_name", "")
        username = "@" + user.get("username", "") if user.get("username") else "بدون يوزر"
        uid = user.get("id")
        lang_code = user.get("language_code", "ar")
        if status == "member":
            TOTAL_USERS += 1
            send_log(f"🎉 <b>مستخدم جديد في Snookita</b>\n\n👤 الاسم: {name}\n🔗 المعرف: {username}\n🆔 الايدي: <code>{uid}</code>\n🌐 اللغة: {lang_code}\n\n📊 اجمالي المستخدمين: {TOTAL_USERS}")
        elif status in ["kicked", "left"]:
            TOTAL_BLOCKED += 1
            send_log(f"🚫 <b>مستخدم غادر Snookita</b>\n\n👤 الاسم: {name}\n🔗 المعرف: {username}\n🆔 الايدي: <code>{uid}</code>\n🌐 اللغة: {lang_code}\n\n📊 اجمالي المغادرين: {TOTAL_BLOCKED}")
        return "ok", 200

    if "callback_query" in update:
        q = update["callback_query"]
        user = q["from"]
        uid = user["id"]
        lang = get_lang(user)
        t = TEXTS[lang]
        data = q.get("data")
        requests.post(f"{API}/answerCallbackQuery", json={"callback_query_id": q["id"]})
        if data == "check_join":
            if check_join(uid):
                send(uid, t["joined_ok"])
            else:
                send(uid, t["must_join"], join_keyboard())
            return "ok", 200
        if data == "profile":
            send(uid, t["profile"].format(id=uid, name=user.get("first_name", ""), lang=lang, plan="مجاني" if lang == "ar" else "Free", count=USERS.get(uid, 0)))
        elif data == "premium":
            send(uid, t["premium"])
        elif data == "help":
            send(uid, t["help"])
        elif data == "lang":
            send(uid, t["lang_ask"], {"inline_keyboard": [[{"text": "🇸🇦 عربي", "callback_data": "set_ar"}, {"text": "🇺🇸 English", "callback_data": "set_en"}]]})
        elif data == "set_ar":
            LANGS[uid] = "ar"; send(uid, TEXTS["ar"]["start"].format(name=user.get("first_name", "")), main_menu("ar"))
        elif data == "set_en":
            LANGS[uid] = "en"; send(uid, TEXTS["en"]["start"].format(name=user.get("first_name", "")), main_menu("en"))
        elif data == "dl":
            send(uid, t["send_link"])
        return "ok", 200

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
                send(chat_id, f"✅ تم تحديث زر بوتاتنا:\n{SETTINGS['bots']}"); return "ok", 200
            if text.startswith("/set_blog "):
                SETTINGS["blog"] = text.replace("/set_blog ", "").strip()
                send(chat_id, f"✅ تم تحديث زر المدونة:\n{SETTINGS['blog']}"); return "ok", 200
            if text.startswith("/set_channels "):
                SETTINGS["channels"] = text.replace("/set_channels ", "").strip()
                send(chat_id, f"✅ تم تحديث زر قنواتنا:\n{SETTINGS['channels']}"); return "ok", 200
            if text.startswith("/set_channel "):
                SETTINGS["channel"] = text.replace("/set_channel ", "").strip()
                send(chat_id, f"✅ تم تحديث الاشتراك الاجباري:\n{SETTINGS['channel']}"); return "ok", 200
            if text == "/del_bots":
                SETTINGS["bots"] = ""; send(chat_id, "🗑️ تم حذف زر بوتاتنا"); return "ok", 200
            if text == "/del_blog":
                SETTINGS["blog"] = ""; send(chat_id, "🗑️ تم حذف زر المدونة"); return "ok", 200
            if text == "/del_channels":
                SETTINGS["channels"] = ""; send(chat_id, "🗑️ تم حذف زر قنواتنا"); return "ok", 200
            if text == "/del_channel":
                SETTINGS["channel"] = ""; send(chat_id, "🗑️ تم حذف الاشتراك الاجباري"); return "ok", 200
            if text == "/settings":
                send(chat_id, f"⚙️ <b>اعدادات Snookita</b>\n\n🤖 بوتاتنا: {SETTINGS['bots'] or 'غير مضاف'}\n📝 المدونة: {SETTINGS['blog'] or 'غير مضاف'}\n📢 قنواتنا: {SETTINGS['channels'] or 'غير مضاف'}\n🔒 اشتراك اجباري: {SETTINGS['channel'] or 'معطل'}"); return "ok", 200
            if text.startswith("/broadcast "):
                btext = text.replace("/broadcast ", "").strip()
                n = 0
                for target in list(USERS.keys()):
                    try:
                        send(target, f"📢 <b>اعلان من Snookita</b>\n\n{btext}"); n += 1
                    except:
                        pass
                send(chat_id, t["broadcast_ok"].format(n=n)); return "ok", 200

        if text.startswith("/broadcast"):
            send(chat_id, t["not_admin"]); return "ok", 200
        if text == "/start":
            send(chat_id, t["start"].format(name=user.get("first_name", "")), main_menu(lang)); return "ok", 200
        if text == "/help":
            send(chat_id, t["help"]); return "ok", 200
        if text == "/profile":
            send(chat_id, t["profile"].format(id=uid, name=user.get("first_name", ""), lang=lang, plan="مجاني" if lang == "ar" else "Free", count=USERS.get(uid, 0))); return "ok", 200
        if text == "/premium":
            send(chat_id, t["premium"]); return "ok", 200
        if text == "/lang":
            send(chat_id, t["lang_ask"], {"inline_keyboard": [[{"text": "🇸🇦 عربي", "callback_data": "set_ar"}, {"text": "🇺🇸 English", "callback_data": "set_en"}]]}); return "ok", 200
        if "http" in text:
            if not check_join(uid):
                send(chat_id, t["must_join"], join_keyboard()); return "ok", 200
            USERS[uid] = USERS.get(uid, 0) + 1
            send(chat_id, t["downloading"])
            return "ok", 200
        if text and not text.startswith("/"):
            send(chat_id, t["send_link"]); return "ok", 200
    return "ok", 200

def app(environ, start_response):
    import json as _json
    class Req:
        method = environ["REQUEST_METHOD"]
        def get_json(self, force=False):
            length = int(environ.get("CONTENT_LENGTH", 0) or 0)
            body = environ["wsgi.input"].read(length) if length else b"{}"
            return _json.loads(body or b"{}")
    body, code = handler(Req())
    start_response(f"{code} OK", [("Content-Type", "text/plain")])
    return [body.encode()]
