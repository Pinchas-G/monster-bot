import logging, os, asyncio, threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, ContextTypes, MessageHandler, filters, CallbackQueryHandler, CommandHandler
import config, downloader

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

download_queue = asyncio.Queue()

# שרת בריאות ל-Render
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Monster Bot is Running")

def run_health_server():
    port = int(os.environ.get('PORT', 8080))
    server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
    server.serve_forever()

async def download_worker(context: ContextTypes.DEFAULT_TYPE):
    if download_queue.empty(): return
    url, mode, fid, chat_id, title = await download_queue.get()
    try:
        status_msg = await context.bot.send_message(chat_id, f"⚙️ המפלצת בענן עובדת על:\n*{title}*", parse_mode='Markdown')
        path = await downloader.download_media(url, fid, mode)
        if path and os.path.exists(path):
            await status_msg.edit_text(f"⬆️ מעלה את '{title}'...")
            with open(path, 'rb') as f:
                if mode == 'video':
                    await context.bot.send_video(chat_id, f, caption=title, write_timeout=2000)
                else:
                    await context.bot.send_audio(chat_id, f, title=title, write_timeout=2000)
            downloader.cleanup(path)
            await status_msg.delete()
        else:
            await context.bot.send_message(chat_id, f"❌ הורדה נכשלה: {title}")
    except Exception as e:
        logging.error(f"Error: {e}")
    finally:
        download_queue.task_done()

async def process_link(url, update, context, is_callback=False):
    target = update.callback_query.message if is_callback else update.message
    info = await downloader.get_info(url)
    if not info: return await target.reply_text("❌ לינק לא תקין.")

    if info.get('type') == 'playlist':
        context.user_data['playlist_info'] = info
        kb = [[InlineKeyboardButton("🎵 הורד פלייליסט (MP3)", callback_data="pl_audio")]]
        await target.reply_text(f"📁 פלייליסט: {info['title']}\n📦 {len(info['entries'])} שירים", reply_markup=InlineKeyboardMarkup(kb))
        return

    context.user_data['info'] = info
    kb = [[InlineKeyboardButton(f"🎥 {f['height']}p ({f['size']})", callback_data=f"dl_v_{f['format_id']}")] for f in info.get('formats', [])]
    kb.append([InlineKeyboardButton("🎵 MP3", callback_data="dl_audio")])
    try:
        await target.reply_photo(photo=info['thumb'], caption=f"🎬 *{info['title']}*", reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')
    except:
        await target.reply_text(f"🎬 *{info['title']}*\n\n(אין תצוגה מקדימה)", reply_markup=InlineKeyboardMarkup(kb), parse_mode='Markdown')

async def handle_text(update, context):
    text = update.message.text
    if text.startswith('http'): await process_link(text, update, context)
    else:
        res = await downloader.search_youtube(text)
        if not res: return await update.message.reply_text("❌ אין תוצאות.")
        context.user_data['search_results'] = res
        kb = [[InlineKeyboardButton(f"📺 {r['title'][:40]}", callback_data=f"sel_{i}")] for i, r in enumerate(res)]
        await update.message.reply_text("🎯 בחר מהרשימה:", reply_markup=InlineKeyboardMarkup(kb))

async def button_click(update, context):
    query = update.callback_query
    await query.answer()
    if query.data == "pl_audio":
        pl = context.user_data.get('playlist_info')
        await query.message.reply_text(f"✅ {len(pl['entries'])} שירים נוספו לתור הענן!")
        for entry in pl['entries']:
            link = entry['url'] if 'http' in entry['url'] else f"https://www.youtube.com/watch?v={entry['url']}"
            await download_queue.put((link, 'audio', None, update.effective_chat.id, entry.get('title', 'Song')))
        return
    if query.data.startswith("sel_"):
        idx = int(query.data.split("_")[1])
        url = context.user_data['search_results'][idx].get('url') or context.user_data['search_results'][idx].get('webpage_url')
        await process_link(url, update, context, True)
        return
    info = context.user_data.get('info')
    mode = 'audio' if query.data == "dl_audio" else 'video'
    fid = query.data.split("_")[2] if mode == 'video' and 'dl_v_' in query.data else None
    await download_queue.put((info['url'], mode, fid, update.effective_chat.id, info['title']))
    await query.message.reply_text(f"⏳ בתור (מקום {download_queue.qsize()})")

async def status_cmd(update, context):
    s = downloader.get_system_status()
    await update.message.reply_text(f"📊 *סטטוס ענן:*\n💾 פנוי: {s['free']}\n🧠 מעבד: {s['cpu']}\n⏳ תור: {download_queue.qsize()}", parse_mode='Markdown')

if __name__ == '__main__':
    threading.Thread(target=run_health_server, daemon=True).start()
    app = ApplicationBuilder().token(config.BOT_TOKEN).build()
    app.job_queue.run_repeating(download_worker, interval=5, first=1)
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(CallbackQueryHandler(button_click))
    app.run_polling(drop_pending_updates=True)
