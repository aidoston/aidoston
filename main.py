"""
Telegram AI Yordamchi - Asosiy fayl
Railway da ishga tushirish uchun: python main.py
"""

import os
import asyncio
import logging
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters
)

# .env faylni yuklash
load_dotenv()

# Logging sozlash
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Handlerlarni import qilish
from handlers import (
    start_command, help_command, debts_command,
    plan_command, stats_command, brief_command,
    callback_handler, handle_message, handle_voice
)
from database import init_db
from scheduler import setup_scheduler


async def error_handler(update: object, context) -> None:
    """Xatolarni ushlab qolish"""
    logger.error(f"Xatolik: {context.error}", exc_info=True)

    if update and hasattr(update, 'effective_message') and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Xatolik yuz berdi. Iltimos qayta urinib ko'ring."
            )
        except Exception:
            pass


async def post_init(application: Application) -> None:
    """Bot ishga tushgandan keyin"""
    # Databaseni ishga tushirish
    await init_db()

    # Schedulerni ishga tushirish
    setup_scheduler(application.bot)

    bot_info = await application.bot.get_me()
    logger.info(f"✅ Bot ishga tushdi: @{bot_info.username}")
    print(f"""
╔══════════════════════════════════════╗
║    🤖 Telegram AI Yordamchi          ║
╠══════════════════════════════════════╣
║  Bot: @{bot_info.username:<30}║
║  Status: ✅ Ishlayapti               ║
╚══════════════════════════════════════╝
    """)


def main():
    """Asosiy funksiya"""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("❌ TELEGRAM_BOT_TOKEN o'rnatilmagan!")

    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError("❌ GEMINI_API_KEY o'rnatilmagan!")

    if not os.getenv("ADMIN_USER_ID"):
        raise ValueError("❌ ADMIN_USER_ID o'rnatilmagan!")

    # Application yaratish
    app = (
        Application.builder()
        .token(token)
        .post_init(post_init)
        .build()
    )

    # Buyruqlar
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("debts", debts_command))
    app.add_handler(CommandHandler("plan", plan_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("brief", brief_command))

    # Tugma bosimlari
    app.add_handler(CallbackQueryHandler(callback_handler))

    # Audio/Ovoz xabarlar
    app.add_handler(MessageHandler(
        filters.VOICE | filters.AUDIO,
        handle_voice
    ))

    # Matn xabarlar (buyruqlardan tashqari)
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        handle_message
    ))

    # Xato handler
    app.add_error_handler(error_handler)

    # Botni ishga tushirish
    print("🚀 Bot ishga tushmoqda...")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True
    )


if __name__ == "__main__":
    main()
