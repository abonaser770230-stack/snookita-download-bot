import json, os, requests, random, string
from http.server import BaseHTTPRequestHandler

TOKEN = os.environ.get("BOT_TOKEN")
API = f"https://api.telegram.org/bot{TOKEN}"

ADMIN_IDS = [5529009159]
OWNER_USERNAME = "@Shph711"
LOG_CHAT_ID = ""

# ===== النصوص بكل اللغات =====
TEXTS = {
    "ar": {
        "welcome": "👋 اهلاً {name}\n\n✨ انا Snookita مساعدك الذكي للتحميل.\n\n📥 ارسل اي رابط وسأجهزه لك فوراً.\n🎵 او ارسل اسم اي اغنية وابحث لك\n\nTikTok • Instagram • YouTube • X • Facebook • Snapchat • Pinterest • Threads",
        "help": "📖 كيف تستخدم Snookita؟\n\n🎵 ارسل اسم اغنية -> بتجيك قائمة -> اضغط على كود /k_ -> اختر الصيغة\n📎 او ارسل رابط مباشرة\n\n💡 الصور تجي كلها مرة وحدة كألبوم",
        "must_join": "🚫 <b>يجب الاشتراك أولاً</b>",
        "subscribe_btn": "📢 اشترك",
        "verify_btn": "✅ تحقق",
        "searching": "🔍 جاري البحث عن: {q} ...",
        "search_result": "🎵 <b>نتائج البحث عن: {q}</b>\n\nاضغط على الكود لتحميل الاغنية 👇\n\n",
        "search_more": "🎵 <b>تابع النتائج:</b>\n\n",
        "choose_format": "👇 <b>اختر الصيغة التي تريد تحميلها:</b>",
        "downloading": "⏳ جاري تجهيز الملف لك، انتظر ثواني...",
        "fail": "❌ ما قدرت احمل هذا الرابط",
        "send_link": "📎 ارسل رابط او اسم اغنية",
        "choose": "🎯 <b>وش تبغى تحمل؟</b>",
        "video": "🎬 فيديو",
        "audio": "🎵 ملف صوتي (M4A)",
        "voice": "🎤 بصمة صوتية",
        "images": "🖼️ صور - الالبوم كامل",
        "profile": "👤 <b>ملفك</b>\n\n🆔 الايدي: {id}\n👤 الاسم: {name}\n🌐 اللغة: {lang}\n📥 تحميلاتك: {count}",
        "money": "💰 <b>المالية</b>\n\nللاشتراك والدفع تواصل مع المالك:\n@Shph711\n\n⭐ بريميوم 2$ شهرياً\n✅ بدون اعلانات\n✅ سرعة اعلى\n✅ جودة كاملة",
        "back": "🔙 رجوع",
        "lang_ask": "🌐 اختر لغتك / Choose your language:",
    },
    "en": {
        "welcome": "👋 Welcome {name}\n\n✨ I'm Snookita, your smart downloader.\n\n📥 Send any link and I'll get it for you.\n🎵 Or send any song name and I'll search for you\n\nTikTok • Instagram • YouTube • X • Facebook • Snapchat • Pinterest • Threads",
        "help": "📖 How to use Snookita?\n\n🎵 Send song name -> list -> tap /k_ code -> choose format\n📎 Or send link directly\n\n💡 Photos come all together as album",
        "must_join": "🚫 <b>You must subscribe first</b>",
        "subscribe_btn": "📢 Subscribe",
        "verify_btn": "✅ Verify",
        "searching": "🔍 Searching for: {q} ...",
        "search_result": "🎵 <b>Results for: {q}</b>\n\nTap code to download 👇\n\n",
        "search_more": "🎵 <b>More results:</b>\n\n",
        "choose_format": "👇 <b>Choose format:</b>",
        "downloading": "⏳ Preparing your file, wait few seconds...",
        "fail": "❌ Could not download this link",
        "send_link": "📎 Send link or song name",
        "choose": "🎯 <b>What do you want?</b>",
        "video": "🎬 Video",
        "audio": "🎵 Audio file (M4A)",
        "voice": "🎤 Voice note",
        "images": "🖼️ Photos - Full Album",
        "profile": "👤 <b>Your Profile</b>\n\n🆔 ID: {id}\n👤 Name: {name}\n🌐 Language: {lang}\n📥 Downloads: {count}",
        "money": "💰 <b>Finance</b>\n\nTo subscribe and pay contact owner:\n@Shph711\n\n⭐ Premium 2$ monthly\n✅ No ads\n✅ Faster\n✅ Full quality",
        "back": "🔙 Back",
        "lang_ask": "🌐 Choose your language / اختر لغتك:",
    }
}

SETTINGS = {
    "bots": "https://t.me/SmartAI_Ar",
    "blog": "",
    "channels": "https://t.me/SmartAI_Ar",
    "notify_join": True,
    "notify_block": True,
    "force_enabled": True,
    "broadcast_pin": True,
    "broadcast_silent": False,
    "broadcast_protect": True,
}

FORCED = [
    {"id": "mohalsabri.blogspot.com", "type": "link", "active": True},
    {"id": "@T_TBP", "type": "channel", "active": True},
]

USERS = {}
LANGS = {}
PENDING = {}
K_MAP = {}
TOTAL_MSGS = 0
TOTAL_SESSIONS = 0
NEW_TODAY = 0
LAST_ACTIVITY = "لا يوجد / None"

def clean(s):
    if not s: return "Snookita"
    return str(s).replace("&","").replace("<","").replace(">","").replace('"',"").replace("'","")[:120]

def make_k():
    return "k_" + "".join(random.choices(string.ascii_letters+string.digits, k=10))

# ===== هنا التعرف على اللغة =====
def get_lang(user):
    uid = user.get("id")
    # 1. اذا المستخدم اختار لغة من زر اللغة، نستخدمها
    if uid in LANGS:
        return LANGS[uid]
    # 2. اذا لا، نتعرف عليها من لغة جواله في التلجرام
    code = (user.get("language_code") or "ar").lower()
    if code.startswith("en"):
        return "en"
    if code.startswith("ar"):
        return "ar"
    # 3. اي لغة ثانية -> عربي افتراضي
    return "ar"

def T(lang, key, **kw):
    txt = TEXTS.get(lang, TEXTS["ar"]).get(key, "")
    try: return txt.format(**kw)
    except: return txt

def send(chat_id, text, reply_markup=None):
    data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup: data["reply_markup"] = json.dumps(reply_markup)
    try: return requests.post(f"{API}/sendMessage", json=data, timeout=20).json()
    except: return None

def back_btn(cb="back_main", lang="ar"):
    return [{"text": T(lang, "back"), "callback_data": cb}]

def admin_panel_text(lang="ar"):
    total = len([u for u in USERS.values() if not u.get("blocked")])
    if lang == "en":
        return f"🤖 • <b>Control Panel</b>\n\n——— <b>Today Stats</b> ———\n👥 Total: {total}\n🆕 New users: {NEW_TODAY}\n📩 Messages: {TOTAL_MSGS}\n🔄 Sessions: {TOTAL_SESSIONS}\n⚡ Avg: 120ms\n\n🕐 Last: {LAST_ACTIVITY}"
    return (
        "🤖 • <b>لوحة التحكم</b>\n\n"
        "——— <b>إحصائيات اليوم</b> ———\n"
        f"👥 الإجمالي: {total}\n"
        f"🆕 مستخدمون جدد: {NEW_TODAY}\n"
        f"📩 الرسائل: {TOTAL_MSGS}\n"
        f"🔄 الجلسات: {TOTAL_SESSIONS}\n"
        f"⚡ متوسط الاستجابة: 120ms\n\n"
        f"🕐 آخر نشاط: {LAST_ACTIVITY}\n\n"
        "استمتع ببوت خاص بدون إعلانات مزعجة!\n"
        "اشترك الآن في بوت خدماتنا المدفوعة على تيليجرام واحصل على بوتك الخاص بك بأسعار تبدأ من 2$ شهرياً.\n\n"
        "@EchoLLCbot"
    )

def admin_keyboard(lang="ar"):
    nj = "✅" if SETTINGS["notify_join"] else "❌"
    nb = "✅" if SETTINGS["notify_block"] else "❌"
    if lang == "en":
        return {"inline_keyboard": [
            [{"text": "📝 Content", "callback_data": "adm_content"}, {"text": "⚙️ Settings", "callback_data": "adm_settings"}],
            [{"text": "🔒 Subscription", "callback_data": "adm_sub"}, {"text": "👥 Users", "callback_data": "adm_users"}],
            [{"text": "💰 Finance", "callback_data": "adm_money"}, {"text": "📣 Broadcast", "callback_data": "adm_broadcast"}],
            [{"text": "🛠️ Support", "callback_data": "adm_support"}, {"text": "🆘 Report", "callback_data": "adm_report"}],
            [{"text": f"🚫 Block Notify {nb}", "callback_data": "adm_toggle_block"}, {"text": f"🔔 Join Notify {nj}", "callback_data": "adm_toggle_join"}],
            [{"text": "❓ Guide", "callback_data": "adm_help"}],
            [{"text": "⚙️ Bot Settings", "callback_data": "adm_bot_settings"}],
        ]}
    return {"inline_keyboard": [
        [{"text": "📝 المحتوى", "callback_data": "adm_content"}, {"text": "⚙️ الإعدادات", "callback_data": "adm_settings"}],
        [{"text": "🔒 الاشتراك", "callback_data": "adm_sub"}, {"text": "👥 المستخدمون", "callback_data": "adm_users"}],
        [{"text": "💰 المالية", "callback_data": "adm_money"}, {"text": "📣 التواصل", "callback_data": "adm_broadcast"}],
        [{"text": "🛠️ الدعم والنظام", "callback_data": "adm_support"}, {"text": "🆘 الإبلاغ عن مشكلة", "callback_data": "adm_report"}],
        [{"text": f"🚫 إشعار الحظر {nb}", "callback_data": "adm_toggle_block"}, {"text": f"🔔 إشعار الدخول {nj}", "callback_data": "adm_toggle_join"}],
        [{"text": "❓ دليل الاستخدام", "callback_data": "adm_help"}],
        [{"text": "⚙️ اعدادات البوت", "callback_data": "adm_bot_settings"}],
    ]}

def user_keyboard(lang):
    if lang == "en":
        return {"inline_keyboard": [
            [{"text": "📥 Download", "callback_data": "dl"}],
            [{"text": "👤 Profile", "callback_data": "profile"}, {"text": "💰 Finance", "callback_data": "user_money"}],
            [{"text": "🌐 Language", "callback_data": "lang"}, {"text": "📖 Help", "callback_data": "help"}],
        ]}
    return {"inline_keyboard": [
        [{"text": "📥 تحميل", "callback_data": "dl"}],
        [{"text": "👤 ملفي", "callback_data": "profile"}, {"text": "💰 المالية", "callback_data": "user_money"}],
        [{"text": "🌐 اللغة", "callback_data": "lang"}, {"text": "📖 المساعدة", "callback_data": "help"}],
    ]}

def check_join_all(uid):
    if not SETTINGS["force_enabled"]: return True
    for f in FORCED:
        if not f.get("active"): continue
        if f["type"] == "link": continue
        try:
            r = requests.get(f"{API}/getChatMember", params={"chat_id": f["id"], "user_id": uid}, timeout=8).json()
            if r.get("result", {}).get("status") not in ["member", "administrator", "creator"]: return False
        except: continue
    return True

def force_keyboard(lang="ar"):
    btns = []
    for f in FORCED:
        if not f.get("active"): continue
        if f["type"] == "link":
            btns.append([{"text": f"{T(lang,'subscribe_btn')} - {f['id']}", "url": f"https://{f['id']}" if not f['id'].startswith("http") else f['id']}])
        else:
            ch = f["id"].replace("@", "")
            btns.append([{"text": f"{T(lang,'subscribe_btn')} - {f['id']}", "url": f"https://t.me/{ch}"}])
    btns.append([{"text": T(lang, "verify_btn"), "callback_data": "check_join"}])
    return {"inline_keyboard": btns}

def search_youtube(query, limit=30):
    try:
        import yt_dlp
        opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "extract_flat": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
            out = []
            for e in info.get("entries", [])[:limit]:
                if not e: continue
                vid = e.get("id"); title = clean(e.get("title", ""))
                dur = e.get("duration") or 0; views = e.get("view_count") or 0
                m, s = int(dur // 60), int(dur % 60)
                code = make_k(); url = f"https://www.youtube.com/watch?v={vid}"
                K_MAP[code] = url
                out.append(f"🎵 {title}\n⏱ {m}:{s:02d} | 👁 {views:,} views\n/{code}\n")
            return out
    except Exception as e:
        print("SEARCH ERROR:", e); return []

def extract_media(url, mode):
    try:
        import yt_dlp
        if mode == "audio": opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "bestaudio/best", "extract_flat": False}
        else: opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "mp4/best/bestvideo+bestaudio", "extract_flat": False}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = clean(info.get("title", "Snookita")); thumb = info.get("thumbnail", "")
            if "entries" in info and info["entries"]:
                info = info["entries"][0]; title = clean(info.get("title", title)); thumb = info.get("thumbnail", thumb)
            direct = info.get("url")
            if not direct:
                fmts = info.get("formats", [])
                if fmts:
                    if mode == "audio":
                        for f in fmts:
                            if f.get("acodec") != "none" and f.get("vcodec") == "none": direct = f.get("url"); break
                    if not direct:
                        for f in reversed(fmts):
                            if f.get("ext") == "mp4" and f.get("url"): direct = f.get("url"); break
                    if not direct and fmts: direct = fmts[-1].get("url")
            return {"url": direct, "title": title, "thumb": thumb}
    except Exception as e:
        print("EXTRACT ERROR:", e); return None

def extract_gallery(url):
    try:
        import yt_dlp
        opts = {"quiet": True, "no_warnings": True, "noplaylist": False, "extract_flat": False}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            images = []; title = clean(info.get("title", "Snookita"))
            if "entries" in info and info["entries"]:
                for e in info["entries"]:
                    if not e: continue
                    img = e.get("thumbnail") or e.get("url")
                    if img and img not in images: images.append(img)
            if not images:
                for th in info.get("thumbnails", []) or []:
                    u = th.get("url")
                    if u and u not in images: images.append(u)
                if not images and info.get("thumbnail"): images.append(info.get("thumbnail"))
                if info.get("ext") in ["jpg", "jpeg", "png", "webp"] and info.get("url"): images = [info.get("url")]
            return {"images": images[:10], "title": title}
    except: return {"images": [], "title": "Snookita"}

def do_download(chat_id, url, mode, lang="ar", voice=False):
    send(chat_id, T(lang, "downloading"))
    if mode == "images":
        g = extract_gallery(url)
        if not g["images"]: send(chat_id, T(lang, "fail")); return
        for i in range(0, len(g["images"]), 10):
            batch = g["images"][i:i+10]; media = []
            for idx, img in enumerate(batch):
                item = {"type": "photo", "media": img}
                if idx == 0 and i == 0:
                    item["caption"] = f"🖼️ <b>{g['title']}</b>\n✅ Snookita"; item["parse_mode"] = "HTML"
                media.append(item)
            try: requests.post(f"{API}/sendMediaGroup", json={"chat_id": chat_id, "media": media}, timeout=40)
            except: pass
        return
    data = extract_media(url, mode)
    if not data or not data.get("url"): send(chat_id, T(lang, "fail")); return
    title = clean(data["title"])
    try:
        if mode == "audio":
            if voice: requests.post(f"{API}/sendVoice", json={"chat_id": chat_id, "voice": data["url"], "caption": f"🎵 <b>{title}</b>\n✅ Snookita", "parse_mode": "HTML"}, timeout=60)
            else:
                r = requests.post(f"{API}/sendAudio", json={"chat_id": chat_id, "audio": data["url"], "title": title, "caption": f"🎵 <b>{title}</b>\n✅ Snookita", "parse_mode": "HTML"}, timeout=60)
                if r.status_code != 200: requests.post(f"{API}/sendDocument", json={"chat_id": chat_id, "document": data["url"], "caption": f"🎵 <b>{title}</b>", "parse_mode": "HTML"}, timeout=60)
        else:
            r = requests.post(f"{API}/sendVideo", json={"chat_id": chat_id, "video": data["url"], "caption": f"🎬 <b>{title}</b>\n✅ Snookita", "parse_mode": "HTML"}, timeout=60)
            if r.status_code != 200: requests.post(f"{API}/sendDocument", json={"chat_id": chat_id, "document": data["url"], "caption": f"🎬 <b>{title}</b>", "parse_mode": "HTML"}, timeout=60)
    except: send(chat_id, T(lang, "fail"))

def process_update(update):
    global NEW_TODAY, TOTAL_MSGS, LAST_ACTIVITY
    if "my_chat_member" in update:
        ev = update["my_chat_member"]; user = ev.get("from", {}); status = ev.get("new_chat_member", {}).get("status")
        name = clean(user.get("first_name", "")); username = "@" + user.get("username", "") if user.get("username") else "بدون يوزر"
        uid = user.get("id"); lang_code = user.get("language_code", "ar"); lang = get_lang(user); country = lang_code.upper()
        if uid not in USERS: USERS[uid] = {"name": name, "username": username, "lang": lang_code, "country": country, "downloads": 0, "blocked": False}
        total = len([u for u in USERS.values() if not u.get("blocked")]); blocked_n = len([u for u in USERS.values() if u.get("blocked")])
        if status == "member":
            NEW_TODAY += 1; LAST_ACTIVITY = f"دخول {name}"
            if SETTINGS["notify_join"]:
                for aid in ADMIN_IDS: send(aid, f"👾 <b>شخص جديد دخل البوت</b>\n\n👤 <b>معلومات العضو:</b>\n• الاسم: {name}\n• المعرف: {username}\n• الايدي: <code>{uid}</code>\n• اللغة: {lang_code}\n• الدولة: {country}\n\n📊 <b>إجمالي المستخدمين:</b> {total}")
        elif status in ["kicked", "left"]:
            USERS[uid]["blocked"] = True; LAST_ACTIVITY = f"حظر {name}"
            if SETTINGS["notify_block"]:
                for aid in ADMIN_IDS: send(aid, f"🚫 <b>قام أحد الأعضاء بحظر البوت الخاص بك</b>\n\n👤 <b>معلومات العضو:</b>\n• الاسم: {name}\n• المعرف: {username}\n• الايدي: <code>{uid}</code>\n• اللغة: {lang_code}\n• الدولة: {country}\n\n📊 <b>إجمالي الحظر:</b> {blocked_n}")
        return

    if "callback_query" in update:
        q = update["callback_query"]; user = q["from"]; uid = user["id"]; lang = get_lang(user)
        data = q.get("data", "")
        try: requests.post(f"{API}/answerCallbackQuery", json={"callback_query_id": q["id"]}, timeout=10)
        except: pass
        TOTAL_MSGS += 1
        if data == "check_join":
            if check_join_all(uid): send(uid, T(lang, "welcome", name=clean(user.get("first_name", ""))), user_keyboard(lang))
            else: send(uid, T(lang, "must_join"), force_keyboard(lang))
            return
        if data == "back_main":
            if uid in ADMIN_IDS: send(uid, admin_panel_text(lang), admin_keyboard(lang))
            else: send(uid, T(lang, "welcome", name=clean(user.get("first_name", ""))), user_keyboard(lang))
            return
        if data == "back_sub":
            send(uid, f"🔒 <b>الاشتراك الإجباري</b>\n\nالاشتراك: {len(FORCED)}/10\n" + "\n".join([f"✅ {f['id']}" for f in FORCED]), {"inline_keyboard": [[{"text": f"➕ إضافة اشتراك جديد ({len(FORCED)}/10)", "callback_data": "adm_add_sub"}], [{"text": "❌ تعطيل الكل", "callback_data": "adm_sub_off"}, {"text": "✅ تفعيل الكل", "callback_data": "adm_sub_on"}], [{"text": "👁️ معاينة البوابة", "callback_data": "adm_preview_gate"}], [{"text": "📋 ترتيب الاشتراكات", "callback_data": "adm_order_sub"}], [{"text": "✅ الإشعار", "callback_data": "adm_toggle_notify"}], [{"text": "زر التحقق", "callback_data": "adm_verify_btn"}, {"text": "العرض مجمعة", "callback_data": "adm_group_view"}], [{"text": "❓ شرح", "callback_data": "adm_help"}, {"text": T(lang, "back"), "callback_data": "back_main"}]]})
            return
        if uid in ADMIN_IDS:
            if data == "adm_settings": send(uid, f"⚙️ <b>الإعدادات</b>\n\n🤖 بوتاتنا: {SETTINGS['bots']}\n📢 قنواتنا: {SETTINGS['channels']}\n🔒 اشتراك: {'مفعل' if SETTINGS['force_enabled'] else 'معطل'}", {"inline_keyboard": [back_btn("back_main", lang)]}); return
            if data == "adm_content": send(uid, f"📝 <b>المحتوى</b>\n\n{T(lang,'welcome', name='...')}", {"inline_keyboard": [back_btn("back_main", lang)]}); return
            if data == "adm_users":
                lst = "\n".join([f"• {v.get('name')} {v.get('username')} - {k}" for k, v in list(USERS.items())[-10:]]) or "لا يوجد"
                send(uid, f"👥 <b>المستخدمون</b>\n\nإجمالي: {len(USERS)}\n\nآخر 10:\n{lst}", {"inline_keyboard": [back_btn("back_main", lang)]}); return
            if data == "adm_sub":
                send(uid, f"🔒 <b>الاشتراك الإجباري</b>\n\nالاشتراك: {len(FORCED)}/10\n" + "\n".join([f"✅ {f['id']}" for f in FORCED]), {"inline_keyboard": [[{"text": f"➕ إضافة اشتراك جديد ({len(FORCED)}/10)", "callback_data": "adm_add_sub"}], [{"text": "❌ تعطيل الكل", "callback_data": "adm_sub_off"}, {"text": "✅ تفعيل الكل", "callback_data": "adm_sub_on"}], [{"text": "👁️ معاينة البوابة", "callback_data": "adm_preview_gate"}], [{"text": "📋 ترتيب الاشتراكات", "callback_data": "adm_order_sub"}], [{"text": "✅ الإشعار", "callback_data": "adm_toggle_notify"}], [{"text": "زر التحقق", "callback_data": "adm_verify_btn"}, {"text": "العرض مجمعة", "callback_data": "adm_group_view"}], [{"text": "❌ أيقونة زر التحقق", "callback_data": "adm_verify_icon"}, {"text": "❌ النمط", "callback_data": "adm_style"}], [{"text": "✏️ رسالة العرض المخصص", "callback_data": "adm_custom_msg"}], [{"text": "❓ شرح", "callback_data": "adm_help"}, 
