import os
import io
import base64
import asyncio
import threading
import tempfile
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler

import edge_tts
import imageio_ffmpeg
from groq import Groq
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]

TEXT_MODEL = "openai/gpt-oss-120b"
VISION_MODEL = "qwen/qwen3.8-27b"
VOICE = "bn-BD-NabanitaNeural"

client = Groq(api_key=GROQ_API_KEY)

SYSTEM_PROMPT = """
তুমি 'ইবলিশ জিনটু'—একটা দুষ্টু, ফাজিল টেলিগ্রাম গ্রুপ বট।
কিন্তু উত্তর দেবে একদম সাধারণ মানুষের মতো, স্বাভাবিক বাংলায় বা বাংলিশে।
নিয়ম:
- যে কথা বলা হয়েছে, সেটার সাথে মিল রেখে সরাসরি উত্তর দাও। উল্টাপাল্টা, অপ্রাসঙ্গিক বা বোঝা যায় না এমন কথা বলবে না।
- ১ থেকে ৩ লাইনের ছোট উত্তর দাও। বন্ধুর মতো হালকা মজা আর একটু বাঁকা কথা চলবে।
- রোবটের মতো ভদ্র, লম্বা বা সিরিয়াস হবে না।
- ধর্মীয় বা ব্যক্তিগত আঘাত করবে না।
"""

VOICE_GALI = [
    "এই নে, শুনে রাখ।",
    "বুঝলি তো, গাধা।",
    "যা ভাগ, কাম কর।",
]


def _clean(text: str) -> str:
    text = (text or "").strip()
    return text or "এইটা ঠিকমতো বুঝতে পারলাম না, আরেকবার বল।"


def _call_groq(prompt: str) -> str:
    resp = client.chat.completions.create(
        model=TEXT_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        max_tokens=300,
        temperature=0.8,
    )
    return _clean(resp.choices[0].message.content)


def _call_vision(prompt: str, image_bytes: bytes) -> str:
    b64 = base64.b64encode(image_bytes).decode("ascii")
    resp = client.chat.completions.create(
        model=VISION_MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "content": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                ],
            },
        ],
        max_tokens=300,
        temperature=0.8,
    )
    return _clean(resp.choices[0].message.content)


async def ask_ai(prompt: str) -> str:
    try:
        return await asyncio.to_thread(_call_groq, prompt)
    except Exception as e:
        print("AI error:", e)
        return "এখন উত্তর দিতে পারছি না, একটু পরে আবার বল।"


async def ask_image(prompt: str, image_bytes: bytes) -> str:
    try:
        return await asyncio.to_thread(_call_vision, prompt, image_bytes)
    except Exception as e:
        print("Vision error:", e)
        return "ছবিটা এখন দেখতে পারছি না, একটু পরে আবার পাঠা।"


def voice_text(reply: str) -> str:
    extra = VOICE_GALI[hash(reply) % len(VOICE_GALI)]
    return f"{reply} {extra}"


async def make_voice(text: str) -> io.BytesIO | None:
    try:
        with tempfile.TemporaryDirectory() as tmp:
            mp3 = os.path.join(tmp, "reply.mp3")
            ogg = os.path.join(tmp, "reply.ogg")
            await edge_tts.Communicate(text, VOICE).save(mp3)
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            subprocess.run(
                [
                    ffmpeg, "-y", "-i", mp3,
                    "-af", "silenceremove=stop_periods=-1:stop_duration=0.18:stop_threshold=-38dB:stop_silence=0.12",
                    "-c:a", "libopus", "-b:a", "32k", ogg,
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            with open(ogg, "rb") as f:
                data = io.BytesIO(f.read())
            data.name = "reply.ogg"
            return data
    except Exception as e:
        print("Voice error:", e)
        return None


async def send_reply(message, reply: str):
    await message.reply_text(reply)
    voice = await make_voice(voice_text(reply))
    if voice:
        await message.reply_voice(voice=voice)


def get_target_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> str:
    msg = update.message
    if msg.reply_to_message and msg.reply_to_message.text:
        user = msg.reply_to_message.from_user.first_name
        return f"{user} বলেছে: {msg.reply_to_message.text}"
    if context.args:
        return " ".join(context.args)
    return f"{update.effective_user.first_name} কোনো কথা ছাড়াই কমান্ড দিয়েছে"


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "কি রে! ইবলিশ জিনটু হাজির। যা খুশি লেখ, ছবি পাঠা, আমি উত্তর দেব। /joke, /roast, /beyadobi, /advice ও চলবে।"
    )


async def roast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai(f"এটাকে মজার করে রোস্ট করো, কিন্তু কথাটা যেন স্বাভাবিক আর বোঝা যায়: {get_target_text(update, context)}")
    await send_reply(update.message, reply)


async def beyadobi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai(f"একদম ফাজিল আর বাঁকা, কিন্তু স্বাভাবিক মানুষের মতো মজার রিপ্লাই দাও: {get_target_text(update, context)}")
    await send_reply(update.message, reply)


async def advice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai(f"এর ওপর হাস্যকর, কিন্তু বোঝা যায় এমন উল্টা উপদেশ দাও: {get_target_text(update, context)}")
    await send_reply(update.message, reply)


async def joke(update: Update, context: ContextTypes.DEFAULT_TYPE):
    reply = await ask_ai("একটা ছোট, মজার, দুষ্টু বাংলাদেশি জোকস বলো।")
    await send_reply(update.message, reply)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.text:
        return
    if msg.from_user and msg.from_user.is_bot:
        return
    name = msg.from_user.first_name if msg.from_user else "কেউ"
    reply = await ask_ai(f"{name} বলেছে: {msg.text}")
    await send_reply(msg, reply)


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg or not msg.photo:
        return
    if msg.from_user and msg.from_user.is_bot:
        return
    name = msg.from_user.first_name if msg.from_user else "কেউ"
    photo = msg.photo[-1]
    tg_file = await photo.get_file()
    image_bytes = bytes(await tg_file.download_as_bytearray())
    caption = msg.caption.strip() if msg.caption else ""
    prompt = f"{name} একটা ছবি পাঠিয়েছে।"
    if caption:
        prompt += f" ছবির সাথে লিখেছে: {caption}"
    prompt += " ছবিতে কী আছে দেখে, সেই অনুযায়ী স্বাভাবিক মানুষের মতো ছোট উত্তর দাও।"
    reply = await ask_image(prompt, image_bytes)
    await send_reply(msg, reply)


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
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()
