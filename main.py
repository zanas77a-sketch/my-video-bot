import os
import telebot
import subprocess
import tempfile
import threading
import imageio_ffmpeg

from flask import Flask

TOKEN = os.environ["BOT_TOKEN"]
bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

users = {}

@app.route("/")
def home():
    return "Bot is running!"

@bot.message_handler(commands=["start"])
def start(message):
    users.pop(message.chat.id, None)
    bot.reply_to(
        message,
        "🎬 أهلاً بك في بوت المونتاج!\n\n"
        "أرسل الفيديو أولاً، وبعده أرسل الصوت."
    )

@bot.message_handler(content_types=["video"])
def get_video(message):
    users[message.chat.id] = message.video.file_id
    bot.reply_to(message, "✅ وصل الفيديو!\nالآن أرسل ملف الصوت 🎵")

@bot.message_handler(content_types=["audio", "voice"])
def get_audio(message):
    chat_id = message.chat.id

    if chat_id not in users:
        bot.reply_to(message, "أرسل الفيديو أولاً 🎬")
        return

    video_id = users.pop(chat_id)
    audio_id = (
        message.audio.file_id
        if message.content_type == "audio"
        else message.voice.file_id
    )

    status = bot.reply_to(message, "⏳ جاري دمج الصوت والفيديو...")

    try:
        with tempfile.TemporaryDirectory() as folder:
            video_path = os.path.join(folder, "video.mp4")
            audio_path = os.path.join(folder, "audio")
            output_path = os.path.join(folder, "final.mp4")

            for file_id, path in [
                (video_id, video_path),
                (audio_id, audio_path)
            ]:
                info = bot.get_file(file_id)
                data = bot.download_file(info.file_path)

                with open(path, "wb") as f:
                    f.write(data)

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

            command = [
                ffmpeg, "-y",
                "-stream_loop", "-1",
                "-i", video_path,
                "-i", audio_path,
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "128k",
                "-shortest",
                output_path
            ]

            subprocess.run(
                command,
                check=True,
                capture_output=True,
                timeout=600
            )

            with open(output_path, "rb") as video:
                bot.send_video(
                    chat_id,
                    video,
                    caption="✅ تم دمج الفيديو والصوت بنجاح!"
                )

        bot.delete_message(chat_id, status.message_id)

    except Exception as error:
        print("ERROR:", error)
        bot.reply_to(
            message,
            "❌ حصل خطأ أثناء المعالجة. جرّب ملفات أصغر."
        )

def run_bot():
    bot.infinity_polling(skip_pending=True, timeout=30)

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
