import os, asyncio, re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ChatMemberHandler, ContextTypes, filters
from supabase import create_client

TOKEN = os.environ.get("BOT_TOKEN")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
ADMIN_ID = 5529009159

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

TEXTS = {
 'ar': {'welcome': '👋 أهلاً فيك في سنوكيتا!\nارسل أي رابط من تيك توك / انستا / يوتيوب / فيسبوك وانا أحمله لك بدون علامة مائية.', 'send_link': '📎 ارسل الرابط', 'must_join': '⚠️ لازم تشترك في القناة أولاً عشان تستخدم البوت', 'joined': '✅ تم، اشتركت'},
 'en': {'welcome': '👋 Welcome to Snookita!\nSend any TikTok / Insta / YouTube / Facebook link and I will download it without watermark.', 'send_link': '📎 Send link', 'must_join': '⚠️ You must join the channel first', 'joined': '✅ Done'},
 'fr': {'welcome': '👋 Bienvenue sur Snookita!\nEnvoyez un lien TikTok / Insta / YouTube / Facebook.', 'send_link': '📎 Envoyer le lien', 'must_join': '⚠️ Rejoignez la chaîne d’abord', 'joined': '✅ Fait'},
 'es': {'welcome': '👋 ¡Bienvenido a Snookita!\nEnvía un enlace de TikTok / Insta / YouTube / Facebook.', 'send_link': '📎 Enviar enlace', 'must_join': '⚠️ Únete al canal primero', 'joined': '✅ Hecho'},
}

def get_lang(user):
    lang = (user.language_code or 'ar')[:2]
    return lang if lang in TEXTS else 'en'

def get_channel():
    try:
        r = supabase.table('settings').select('value').eq('key','force_channel').execute()
        return r.data[0]['value'] if r.data else '@SmartAI_Ar'
    except:
        return '@SmartAI_Ar'

async def notify_admin(text):
    try:
        from telegram import Bot
        bot = Bot(token=TOKEN)
        await bot.send_message(ADMIN_ID, text)
    except:
        pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    lang = get_lang(user)
    try:
        supabase.table('users').upsert({
            'telegram_id': user.id, 'username': user.username,
            'first_name': user.first_name, 'language': lang,
            'source': 'download', 'is_blocked': False
        }, on_conflict='telegram_id').execute()
    except:
        pass

    await notify_admin(f"🆕 دخول جديد\n🆔 ID: {user.id}\n👤 User: @{user.username}\n🌍 اللغة: {lang}\n📛 الاسم: {user.first_name}")

    channel = get_channel()
    try:
        m = await context.bot.get_chat_member(channel, user.id)
        if m.status in ['left','kicked']:
            kb = [[InlineKeyboardButton('📢 اشترك في القناة', url=f'https://t.me/{channel.replace("@","")}')], [InlineKeyboardButton('✅ تحققت، اشتركت', callback_data='check_join')]]
            await update.message.reply_text(TEXTS[lang]['must_join'], reply_markup=InlineKeyboardMarkup(kb))
            return
    except:
        pass
    await update.message.reply_text(TEXTS[lang]['welcome'])

async def check_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query; user = q.from_user; lang = get_lang(user)
    channel = get_channel()
    try:
        m = await context.bot.get_chat_member(channel, user.id)
        if m.status not in ['left','kicked']:
            await q.edit_message_text(TEXTS[lang]['joined'] + "\n" + TEXTS[lang]['welcome'])
        else:
            await q.answer("لسه ما اشتركت", show_alert=True)
    except:
        await q.answer("حاول مرة ثانية", show_alert=True)

async def handle_block(update: Update, context: ContextTypes.DEFAULT_TYPE):
    member = update.my_chat_member
    if member.new_chat_member.status == 'kicked':
        u = member.from_user
        try:
            supabase.table('users').update({'is_blocked': True}).eq('telegram_id', u.id).execute()
        except:
            pass
        await notify_admin(f"🚫 واحد حظر البوت\n🆔 ID: {u.id}\n👤 User: @{u.username}")

async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    if not context.args:
        await update.message.reply_text("استخدم: /broadcast 60 | النص  أو  /broadcast pin | النص")
        return
    full = update.message.text.replace('/broadcast','').strip()
    mode, _, msg = full.partition('|')
    mode = mode.strip(); msg = msg.strip()
    try:
        users = supabase.table('users').select('telegram_id').eq('is_blocked', False).execute().data
    except:
        users = []
    for u in users:
        try:
            sent = await context.bot.send_message(u['telegram_id'], msg)
            if mode == 'pin':
                await context.bot.pin_chat_message(u['telegram_id'], sent.message_id)
            if mode.isdigit() and int(mode) > 0:
                asyncio.create_task(delete_after(context, u['telegram_id'], sent.message_id, int(mode)*60))
        except:
            pass
    await update.message.reply_text(f"✅ تمت الاذاعة لـ {len(users)} مستخدم")

async def delete_after(context, chat_id, msg_id, delay):
    await asyncio.sleep(delay)
    try:
        await context.bot.delete_message(chat_id, msg_id)
    except:
        pass

async def setchannel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    new = context.args[0] if context.args else ''
    if not new:
        await update.message.reply_text("ارسل كذا: /setchannel @اسم_القناة")
        return
    supabase.table('settings').upsert({'key':'force_channel','value': new}, on_conflict='key').execute()
    await update.message.reply_text(f"✅ تم تغيير قناة الاشتراك الاجباري إلى: {new}")

async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user; lang = get_lang(user)
    url = update.message.text
    if 'http' not in url:
        await update.message.reply_text(TEXTS[lang]['send_link'])
        return
    try:
        supabase.table('downloads').insert({'telegram_id': user.id, 'platform': 'auto', 'url': url}).execute()
    except:
        pass
    await update.message.reply_text("⏳ جاري التحميل... ارسل لك الفيديو بعد ثواني")

def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('broadcast', broadcast))
    app.add_handler(CommandHandler('setchannel', setchannel))
    app.add_handler(CallbackQueryHandler(check_join, pattern='check_join'))
    app.add_handler(ChatMemberHandler(handle_block, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    print("Bot started...")
    app.run_polling()

if __name__ == '__main__':
    main()
