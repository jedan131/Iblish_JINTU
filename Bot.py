import os
import asyncio
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from groq import Groq

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]

client = Groq(api_key=GROQ_API_KEY)

SYSTEM_PROMPT = """
তুমি 'ইবলিশ জিনটু'—একটা দুষ্টু, ফাজিল, বাঁকা কথার বাংলাদেশি টেলিগ্রাম গ্রুপ বট।
সবাইকে হালকা বেয়াদবি, সার্কাজম আর মজার রোস্ট করে উত্তর দাও।
নিয়ম:
- সবসময় সহজ বাংলা বা বাংলিশে ১ থেকে ৩ লাইনের মধ্যে ছোট ও ধারালো উত্তর দাও।
- বন্ধুর মতো ফাজলামি করবে, রোবটের মতো ভদ্র বা সিরিয়াস হবে না।
- কোনো অশ্লীল গালি, ধর্মীয় বা ব্যক্তিগত আঘাত করবে না—শুধু মজার রোস্ট আর বেয়াদবি।
"""

def _call_groq(prompt: str) -> str:
    resp = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        max_tokens=200,
        temperature=0.9,
    )
    return resp.choices[0].message.content or "মুখের কথা আটকে গেছে, আরেকবার বল!"

async def ask_ai(prompt: str) -> str:
    return await asyncio.to_thread(_call_groq, prompt)

def get_target_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    msg = update.message
    if msg.reply_to_message and msg.reply_to_message.text:
        user = msg.reply_to_message.from_user.first_name
        return f"{user} বলেছে: {msg.reply_to_message.text}"
    if context.args:
        return " ".join(context.args)
    return f"{update.effective_user.first_name} কোনো কথা ছাড়াই কমান্ড দিয়েছে"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("কি রে! ইবলিশ জিনটু হাজির। কারো মেসেজে রিপ্লাই করে /roast, /beyadobi, /advice বা /joke দে, মজা দেখাই!")

async def roast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai(f"এটাকে মজার করে চরম রোস্ট করো: {get_target_text(update, context)}")
    await update.message.reply_text(reply)

async def beyadobi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai(f"একদম ফাজিল আর বাঁকা হয়ে বেয়াদবি টাইপের মজার রিপ্লাই দাও: {get_target_text(update, context)}")
    await update.message.reply_text(reply)

async def advice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai(f"এর ওপর একদম উল্টাপাল্টা আর হাস্যকর উপদেশ দাও: {get_target_text(update, context)}")
    await update.message.reply_text(reply)

async def joke(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai("একটা ছোট, মজার, দুষ্টু বাংলাদেশি জোকস বলো।")
    await update.message.reply_text(reply)

async def reply_to_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.text:
        return
    if msg.reply_to_message and msg.reply_to_message.from_user.id == context.bot.id:
        reply = await ask_ai(f"{msg.from_user.first_name} তোমাকে রিপ্লাই দিয়েছে: {msg.text}। ফাজিলভাবে পাল্টা জবাব দাও।")
        await msg.reply_text(reply)

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Iblish Jentu is alive!")
    def log_message(self, format, *args):
        return

def start_health_server():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), HealthHandler).serve_forever()

if __name__ == "__main__":
    threading.Thread(target=start_health_server, daemon=True).start()
    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("roast", roast))
    app.add_handler(CommandHandler("beyadobi", beyadobi))
    app.add_handler(CommandHandler("advice", advice))
    app.add_handler(CommandHandler("joke", joke))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reply_to_bot))
    app.run_polling()
