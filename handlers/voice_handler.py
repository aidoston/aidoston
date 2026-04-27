"""
Audio/Ovozli xabarlarni qayta ishlash
Whisper yoki Gemini bilan transkripsiya
"""

import os
import tempfile
from telegram import Update
from telegram.ext import ContextTypes

from services import process_voice_to_text
from handlers.message_handler import handle_message, is_admin

ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))


async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ovozli xabarlarni qayta ishlash"""
    user_id = update.effective_user.id

    if not is_admin(user_id):
        return

    await update.message.chat.send_action("typing")
    processing_msg = await update.message.reply_text("🎤 Audio tinglanmoqda...")

    try:
        # Audio faylni yuklab olish
        voice = update.message.voice or update.message.audio
        voice_file = await context.bot.get_file(voice.file_id)

        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp_file:
            tmp_path = tmp_file.name

        await voice_file.download_to_drive(tmp_path)

        # Matnga o'girish
        text = await process_voice_to_text(tmp_path)

        # Vaqtinchalik faylni o'chirish
        os.unlink(tmp_path)

        if text and len(text) > 2:
            await processing_msg.edit_text(f"🎤 *Tingladim:* _{text}_", parse_mode="Markdown")

            # Oddiy xabar sifatida qayta ishlash
            update.message.text = text
            await handle_message(update, context)
        else:
            await processing_msg.edit_text(
                "❌ Audio aniq tushunilmadi.\n"
                "Iltimos aniqroq va sekinroq gapiring yoki matn yozing."
            )

    except Exception as e:
        await processing_msg.edit_text(
            f"❌ Audio qayta ishlashda xatolik.\n"
            "Iltimos matn yozing yoki qayta urinib ko'ring."
        )
        print(f"Voice error: {e}")
