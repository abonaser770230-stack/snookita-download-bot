import json, os, requests, random, string
from flask import Flask, request

TOKEN = os.environ.get("BOT_TOKEN")
API = f"https://api.telegram.org/bot{TOKEN}"

ADMIN_IDS = [5529009159]
OWNER_USERNAME = "@Shph711"
LOG_CHAT_ID = ""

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

def get_lang(user):
    uid = user.get("id")
    if uid in LANGS:
        return LANGS[uid]
    code = (user.get("language_code") or "ar").lower()
    if code.startswith("en"):
        return "en"
    if code.startswith("ar"):
        return "ar"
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
                send(uid, f"🔒 <b>الاشتراك الإجباري</b>\n\nالاشتراك: {len(FORCED)}/10\n" + "\n".join([f"✅ {f['id']}" for f in FORCED]), {"inline_keyboard": [[{"text": f"➕ إضافة اشتراك جديد ({len(FORCED)}/10)", "callback_data": "adm_add_sub"}], [{"text": "❌ تعطيل الكل", "callback_data": "adm_sub_off"}, {"text": "✅ تفعيل الكل", "callback_data": "adm_sub_on"}], [{"text": "👁️ معاينة البوابة", "callback_data": "adm_preview_gate"}], [{"text": "📋 ترتيب الاشتراكات", "callback_data": "adm_order_sub"}], [{"text": "✅ الإشعار", "callback_data": "adm_toggle_notify"}], [{"text": "زر التحقق", "callback_data": "adm_verify_btn"}, {"text": "العرض مجمعة", "callback_data": "adm_group_view"}], [{"text": "❌ أيقونة زر التحقق", "callback_data": "adm_verify_icon"}, {"text": "❌ النمط", "callback_data": "adm_style"}], [{"text": "✏️ رسالة العرض المخصص", "callback_data": "adm_custom_msg"}], [{"text": "❓ شرح", "callback_data": "adm_help"}, {"text": T(lang, "back"), "callback_data": "back_main"}]]}); return
            if data == "adm_add_sub":
                send(uid, "<b>اختر نوع الاشتراك:</b>", {"inline_keyboard": [[{"text": "📢 قناة عامة", "callback_data": "add_public_channel"}, {"text": "🔒 قناة خاصة", "callback_data": "add_private_channel"}], [{"text": "👥 مجموعة عامة", "callback_data": "add_public_group"}, {"text": "🔐 مجموعة خاصة", "callback_data": "add_private_group"}], [{"text": "🤖 بوت", "callback_data": "add_bot_sub"}, {"text": "🔗 رابط", "callback_data": "add_link_sub"}], [{"text": "❓ شرح", "callback_data": "adm_help"}, {"text": T(lang, "back"), "callback_data": "back_sub"}]]}); return
            if data == "add_public_channel": send(uid, "📢 <b>أضف معرف القناة</b>\n\nارسل معرف القناة (channel@)\n\n⚠️ يجب أن يكون البوت مشرفاً في القناة حتى يتمكن من التحقق\n\nمثال: /add_channel @T_TBP", {"inline_keyboard": [back_btn("back_sub", lang)]}); return
            if data == "add_private_channel": send(uid, "🔒 <b>إضافة قناة خاصة</b>\n\n1. أضف البوت مشرف في قناتك\n2. ارسل توجيه لأي رسالة من القناة", {"inline_keyboard": [back_btn("back_sub", lang)]}); return
            if data == "adm_broadcast":
                total = len(USERS); priv = len([u for u in USERS.values() if not u.get("blocked")])
                send(uid, f"📣 <b>التواصل</b>\n\nالكل: {total}\nالخاص: {priv}\nالمحظورون: 0", {"inline_keyboard": [[{"text": "⚡ إذاعة سريعة", "callback_data": "bc_fast"}, {"text": "📣 الإذاعة", "callback_data": "bc_main"}], [{"text": "📩 توجيه الرسائل", "callback_data": "bc_forward"}], [{"text": "📌 التثبيت ✅" if SETTINGS["broadcast_pin"] else "📌 التثبيت", "callback_data": "bc_toggle_pin"}, {"text": "🔕 صامت", "callback_data": "bc_toggle_silent"}], [{"text": "🔒 حماية المحتوى ✅" if SETTINGS["broadcast_protect"] else "🔒 حماية المحتوى", "callback_data": "bc_toggle_protect"}, {"text": "🔗 معاينة الرابط", "callback_data": "bc_toggle_preview"}], [{"text": "📋 السجل", "callback_data": "bc_log"}, {"text": "📖 المساعدة", "callback_data": "adm_help"}], [{"text": "🚀 بدء الإذاعة الآن", "callback_data": "bc_start"}], [{"text": T(lang, "back"), "callback_data": "back_main"}]]}); return
            if data == "bc_start": send(uid, "<b>اختر طريقة الإرسال:</b>", {"inline_keyboard": [[{"text": "✉️ رسالة مباشرة", "callback_data": "bc_direct"}], [{"text": "↪️ إعادة توجيه رسالة", "callback_data": "bc_forward"}], [{"text": T(lang, "back"), "callback_data": "adm_broadcast"}]]}); return
            if data == "bc_direct": send(uid, "<b>اختر الجمهور:</b>", {"inline_keyboard": [[{"text": "👥 الجميع", "callback_data": "bc_aud_all"}], [{"text": "👥 المجموعات والقنوات", "callback_data": "bc_aud_groups"}], [{"text": "👤 خاص فقط", "callback_data": "bc_aud_private"}], [{"text": T(lang, "back"), "callback_data": "adm_broadcast"}]]}); return
            if data in ["bc_aud_all", "bc_aud_groups", "bc_aud_private"]:
                PENDING[uid] = f"BC:{data}"; send(uid, "📣 <b>ارسل الرسالة التي تريد إذاعتها</b>\n\nنص، صورة، فيديو، مستند، صوت، ملصق", {"inline_keyboard": [back_btn("adm_broadcast", lang)]}); return
            if data == "adm_money": send(uid, T(lang, "money"), {"inline_keyboard": [back_btn("back_main", lang)]}); return
            if data == "adm_toggle_block": SETTINGS["notify_block"] = not SETTINGS["notify_block"]; send(uid, admin_panel_text(lang), admin_keyboard(lang)); return
            if data == "adm_toggle_join": SETTINGS["notify_join"] = not SETTINGS["notify_join"]; send(uid, admin_panel_text(lang), admin_keyboard(lang)); return
            if data == "adm_sub_off":
                for f in FORCED: f["active"] = False
                SETTINGS["force_enabled"] = False; send(uid, "❌ تم تعطيل الاشتراك", {"inline_keyboard": [back_btn("back_sub", lang)]}); return
            if data == "adm_sub_on":
                for f in FORCED: f["active"] = True
                SETTINGS["force_enabled"] = True; send(uid, "✅ تم تفعيل الاشتراك", {"inline_keyboard": [back_btn("back_sub", lang)]}); return
            if data == "adm_preview_gate": send(uid, T(lang, "must_join"), force_keyboard(lang)); return
            if data == "adm_help": send(uid, T(lang, "help"), {"inline_keyboard": [back_btn("back_main", lang)]}); return
            if data == "adm_bot_settings": send(uid, "⚙️ <b>اعدادات البوت</b>", {"inline_keyboard": [back_btn("back_main", lang)]}); return
        if data.startswith("dl_"):
            parts = data.split("_", 2)
            if len(parts) == 3:
                typ = parts[1]; code = "k_" + parts[2]; url = K_MAP.get(code) or PENDING.get(uid)
                if url:
                    if typ == "video": do_download(uid, url, "video", lang)
                    elif typ == "audio": do_download(uid, url, "audio", lang)
                    elif typ == "voice": do_download(uid, url, "audio", lang, voice=True)
                return
        if data == "get_video":
            url = PENDING.get(uid)
            if url: do_download(uid, url, "video", lang)
            return
        if data == "get_audio":
            url = PENDING.get(uid)
            if url: do_download(uid, url, "audio", lang)
            return
        if data == "get_images":
            url = PENDING.get(uid)
            if url: do_download(uid, url, "images", lang)
            return
        if data == "profile":
            u = USERS.get(uid, {}); send(uid, T(lang, "profile", id=uid, name=clean(user.get("first_name", "")), lang=lang, count=u.get("downloads", 0)), {"inline_keyboard": [back_btn("back_main", lang)]}); return
        if data == "user_money": send(uid, T(lang, "money"), {"inline_keyboard": [back_btn("back_main", lang)]}); return
        if data == "help": send(uid, T(lang, "help"), {"inline_keyboard": [back_btn("back_main", lang)]}); return
        if data == "lang": send(uid, T(lang, "lang_ask"), {"inline_keyboard": [[{"text": "🇸🇦 عربي", "callback_data": "set_ar"}, {"text": "🇺🇸 English", "callback_data": "set_en"}], back_btn("back_main", lang)]}); return
        if data == "set_ar": LANGS[uid] = "ar"; send(uid, T("ar", "welcome", name=clean(user.get("first_name", ""))), user_keyboard("ar")); return
        if data == "set_en": LANGS[uid] = "en"; send(uid, T("en", "welcome", name=clean(user.get("first_name", ""))), user_keyboard("en")); return
        if data == "dl": send(uid, T(lang, "send_link")); return
        return

    if "message" in update:
        msg = update["message"]; user = msg.get("from", {}); uid = user.get("id"); chat_id = msg["chat"]["id"]
        text = msg.get("text", ""); lang = get_lang(user)
        TOTAL_MSGS += 1
        if uid not in USERS: USERS[uid] = {"name": clean(user.get("first_name", "")), "username": "@" + user.get("username", "") if user.get("username") else "بدون يوزر", "lang": user.get("language_code", "ar"), "country": (user.get("language_code", "ar")).upper(), "downloads": 0, "blocked": False}
        if uid in ADMIN_IDS:
            if text.startswith("/add_channel "):
                ch = text.replace("/add_channel ", "").strip(); FORCED.append({"id": ch, "type": "channel", "active": True}); send(chat_id, f"✅ تم اضافة القناة: {ch}"); return
            if text.startswith("/set_bots "): SETTINGS["bots"] = text.replace("/set_bots ", "").strip(); send(chat_id, "✅ تم تحديث بوتاتنا"); return
            if text == "/settings": send(chat_id, f"⚙️ اعدادات:\nبوتاتنا: {SETTINGS['bots']}\nاشتراك: {FORCED}"); return
            if PENDING.get(uid, "").startswith("BC:"):
                PENDING.pop(uid); n = 0
                for target in list(USERS.keys()):
                    if USERS[target].get("blocked"): continue
                    try: send(target, f"📢 <b>اعلان</b>\n\n{text}"); n += 1
                    except: pass
                send(chat_id, f"✅ تم ارسال الاذاعة لـ {n} مستخدم", {"inline_keyboard": [[{"text": "🗑️ حذف الإذاعة", "callback_data": "bc_delete"}]]}); return
        if text == "/start":
            if uid in ADMIN_IDS: send(chat_id, admin_panel_text(lang), admin_keyboard(lang)); return
            if not check_join_all(uid): send(chat_id, T(lang, "must_join"), force_keyboard(lang)); return
            send(chat_id, T(lang, "welcome", name=clean(user.get("first_name", ""))), user_keyboard(lang)); return
        if text == "/help": send(chat_id, T(lang, "help")); return
        if text == "/profile": send(chat_id, T(lang, "profile", id=uid, name=clean(user.get("first_name", "")), lang=lang, count=USERS.get(uid, {}).get("downloads", 0))); return
        if text.startswith("/k_"):
            code = text.strip().split()[0].replace("/", ""); url = K_MAP.get(code)
            if not url: send(chat_id, T(lang, "fail")); return
            if not check_join_all(uid): send(chat_id, T(lang, "must_join"), force_keyboard(lang)); return
            PENDING[uid] = url; d = extract_media(url, "video")
            if d:
                kb = {"inline_keyboard": [[{"text": T(lang, "video"), "callback_data": f"dl_video_{code[2:]}"}], [{"text": T(lang, "audio"), "callback_data": f"dl_audio_{code[2:]}"}], [{"text": T(lang, "voice"), "callback_data": f"dl_voice_{code[2:]}"}]]}
                try: requests.post(f"{API}/sendPhoto", json={"chat_id": chat_id, "photo": d.get("thumb") or d["url"], "caption": f"🎵 <b>{d['title']}</b>\n\n{T(lang,'choose_format')}", "parse_mode": "HTML", "reply_markup": json.dumps(kb)}, timeout=30)
                except: send(chat_id, f"🎵 <b>{d['title']}</b>\n\n{T(lang,'choose_format')}", kb)
            return
        if "http" in text:
            if not check_join_all(uid): send(chat_id, T(lang, "must_join"), force_keyboard(lang)); return
            for w in text.split():
                if w.startswith("http"): PENDING[uid] = w; break
            else: PENDING[uid] = text
            send(chat_id, T(lang, "choose"), {"inline_keyboard": [[{"text": T(lang, "video"), "callback_data": "get_video"}, {"text": T(lang, "audio"), "callback_data": "get_audio"}], [{"text": T(lang, "images"), "callback_data": "get_images"}]]})
            return
        if text and not text.startswith("/"):
            if not check_join_all(uid): send(chat_id, T(lang, "must_join"), force_keyboard(lang)); return
            send(chat_id, T(lang, "searching", q=clean(text)))
            results = search_youtube(text, 30)
            if not results: send(chat_id, T(lang, "fail")); return
            send(chat_id, T(lang, "search_result", q=clean(text)) + "\n".join(results[:15]))
            if len(results) > 15: send(chat_id, T(lang, "search_more") + "\n".join(results[15:]))
            return

# ===== Vercel Flask - هذا اللي كان ناقص =====
app = Flask(__name__)

@app.route('/', methods=['GET', 'POST'])
def webhook():
    if request.method == 'POST':
        try:
            update = request.get_json(force=True)
            if update:
                process_update(update)
        except Exception as e:
            print(e)
        return 'ok'
    return 'Bot is running!'

handler = app
