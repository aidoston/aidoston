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

load_dotenv()

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

from handlers import (
    start_command, help_command, debts_command,
    plan_command, stats_command, brief_command,
    callback_handler, handle_message, handle_voice,
    start_pomodoro, currency_command, budget_command,
    goals_command, mystats_command, pomodoro_callback, goals_callback
)
from database import init_db, update_streak
from scheduler import setup_scheduler

ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))


async def error_handler(update: object, context) -> None:
    logger.error(f"Xatolik: {context.error}", exc_info=True)
    if update and hasattr(update, 'effective_message') and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Xatolik yuz berdi. Iltimos qayta urinib ko'ring."
            )
        except Exception:
            pass


async def post_init(application: Application) -> None:
    await init_db()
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


async def streak_middleware(update: Update, context) -> None:
    """Har xabar kelganda streak yangilash"""
    if update.effective_user and update.effective_user.id == ADMIN_USER_ID:
        await update_streak(update.effective_user.id)


def main():
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise ValueError("❌ TELEGRAM_BOT_TOKEN o'rnatilmagan!")
    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError("❌ GEMINI_API_KEY o'rnatilmagan!")
    if not os.getenv("ADMIN_USER_ID"):
        raise ValueError("❌ ADMIN_USER_ID o'rnatilmagan!")

    app = (
        Application.builder()
        .token(token)
        .post_init(post_init)
        .build()
    )

    # Asosiy buyruqlar
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("debts", debts_command))
    app.add_handler(CommandHandler("plan", plan_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("brief", brief_command))

    # Yangi buyruqlar
    app.add_handler(CommandHandler("pomodoro", start_pomodoro))
    app.add_handler(CommandHandler(["valyuta", "kurs"], currency_command))
    app.add_handler(CommandHandler("byudjet", budget_command))
    app.add_handler(CommandHandler(["maqsad", "goals"], goals_command))
    app.add_handler(CommandHandler(["menstats", "mystats"], mystats_command))

    # Callback tugmalar (tartib muhim - aniq patternlar birinchi)
    app.add_handler(CallbackQueryHandler(pomodoro_callback, pattern="^pomodoro_"))
    app.add_handler(CallbackQueryHandler(goals_callback, pattern="^goal_"))
    app.add_handler(CallbackQueryHandler(callback_handler))

    # Audio
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, handle_voice))

    # Matn
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    app.add_error_handler(error_handler)

    print("🚀 Bot ishga tushmoqda...")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True
    )


if __name__ == "__main__":
    main()
