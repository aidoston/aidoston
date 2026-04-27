"""
Avtomatik xabarlar scheduleri
- Ertalabki brief (7:00)
- Kechki hisobot (21:00)
- Eslatmalar tekshiruvi (har 5 daqiqa)
- Qarz muddati ogohlantirishi
"""

import os
import asyncio
import pytz
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from database import (
    get_today_plans, get_all_debts,
    get_pending_reminders, mark_reminder_sent,
    get_upcoming_debts, get_monthly_summary
)
from services import generate_morning_brief, generate_evening_report

TIMEZONE = os.getenv("TIMEZONE", "Asia/Tashkent")
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))
PLAN_CHANNEL_ID = os.getenv("PLAN_CHANNEL_ID")
DEBT_CHANNEL_ID = os.getenv("DEBT_CHANNEL_ID")
MORNING_HOUR = int(os.getenv("MORNING_BRIEF_HOUR", "7"))
MORNING_MIN = int(os.getenv("MORNING_BRIEF_MINUTE", "0"))
EVENING_HOUR = int(os.getenv("EVENING_REPORT_HOUR", "21"))
EVENING_MIN = int(os.getenv("EVENING_REPORT_MINUTE", "0"))

tz = pytz.timezone(TIMEZONE)
scheduler = AsyncIOScheduler(timezone=tz)
_bot = None


def setup_scheduler(bot):
    """Schedulerni sozlash va ishga tushurish"""
    global _bot
    _bot = bot

    # Ertalabki brief
    scheduler.add_job(
        send_morning_brief,
        CronTrigger(hour=MORNING_HOUR, minute=MORNING_MIN, timezone=tz),
        id="morning_brief",
        replace_existing=True
    )

    # Kechki hisobot
    scheduler.add_job(
        send_evening_report,
        CronTrigger(hour=EVENING_HOUR, minute=EVENING_MIN, timezone=tz),
        id="evening_report",
        replace_existing=True
    )

    # Eslatmalarni tekshirish (har 5 daqiqa)
    scheduler.add_job(
        check_reminders,
        "interval",
        minutes=5,
        id="check_reminders",
        replace_existing=True
    )

    # Qarz muddati ogohlantirishi (har kuni soat 9:00 da)
    scheduler.add_job(
        check_debt_deadlines,
        CronTrigger(hour=9, minute=0, timezone=tz),
        id="debt_deadlines",
        replace_existing=True
    )

    scheduler.start()
    print(f"✅ Scheduler ishga tushdi! (Timezone: {TIMEZONE})")
    print(f"   📅 Ertalabki brief: {MORNING_HOUR:02d}:{MORNING_MIN:02d}")
    print(f"   🌙 Kechki hisobot: {EVENING_HOUR:02d}:{EVENING_MIN:02d}")


async def send_morning_brief():
    """Ertalabki brief yuborish"""
    if not _bot or not ADMIN_USER_ID:
        return

    try:
        plans = await get_today_plans(ADMIN_USER_ID)
        debts = await get_all_debts(ADMIN_USER_ID)

        brief = await generate_morning_brief(plans, debts)

        # Foydalanuvchiga yuborish
        await _bot.send_message(
            chat_id=ADMIN_USER_ID,
            text=brief
        )

        # Reja kanalga ham yuborish
        if PLAN_CHANNEL_ID and plans:
            from utils.formatters import format_plan
            plan_text = (
                f"🌅 *{datetime.now().strftime('%d.%m.%Y')} - Kunlik Reja*\n\n" +
                "\n".join([format_plan(p) for p in plans])
            )
            await _bot.send_message(
                chat_id=PLAN_CHANNEL_ID,
                text=plan_text,
                parse_mode="Markdown"
            )

        print(f"✅ Ertalabki brief yuborildi: {datetime.now()}")

    except Exception as e:
        print(f"❌ Ertalabki brief xatolik: {e}")


async def send_evening_report():
    """Kechki hisobot yuborish"""
    if not _bot or not ADMIN_USER_ID:
        return

    try:
        plans = await get_today_plans(ADMIN_USER_ID)
        now = datetime.now()
        monthly = await get_monthly_summary(ADMIN_USER_ID, now.year, now.month)

        expenses = monthly.get("expenses", [])
        report = await generate_evening_report(plans, expenses)

        await _bot.send_message(
            chat_id=ADMIN_USER_ID,
            text=report
        )

        print(f"✅ Kechki hisobot yuborildi: {datetime.now()}")

    except Exception as e:
        print(f"❌ Kechki hisobot xatolik: {e}")


async def check_reminders():
    """Eslatmalarni tekshirish va yuborish"""
    if not _bot:
        return

    try:
        reminders = await get_pending_reminders()

        for reminder in reminders:
            try:
                await _bot.send_message(
                    chat_id=reminder["user_id"],
                    text=f"⏰ *Eslatma!*\n\n{reminder['message']}",
                    parse_mode="Markdown"
                )
                await mark_reminder_sent(reminder["id"])
            except Exception as e:
                print(f"❌ Eslatma yuborishda xatolik #{reminder['id']}: {e}")

    except Exception as e:
        print(f"❌ Eslatmalar tekshirishda xatolik: {e}")


async def check_debt_deadlines():
    """Yaqinlashayotgan qarz muddatlarini tekshirish"""
    if not _bot or not ADMIN_USER_ID:
        return

    try:
        upcoming = await get_upcoming_debts(ADMIN_USER_ID, days=3)

        if upcoming:
            from utils.formatters import format_currency
            text = "⚠️ *Qarz muddati yaqinlashmoqda!*\n\n"

            for debt in upcoming:
                emoji = "💸" if debt["debt_type"] == "men_berdim" else "💰"
                text += (
                    f"{emoji} {debt['person_name']} — "
                    f"{format_currency(debt['amount'], debt['currency'])}\n"
                    f"   📅 Muddat: {debt['due_date']}\n\n"
                )

            await _bot.send_message(
                chat_id=ADMIN_USER_ID,
                text=text,
                parse_mode="Markdown"
            )

            # Qarz kanalga ham yuborish
            if DEBT_CHANNEL_ID:
                await _bot.send_message(
                    chat_id=DEBT_CHANNEL_ID,
                    text=text,
                    parse_mode="Markdown"
                )

    except Exception as e:
        print(f"❌ Qarz muddati tekshirishda xatolik: {e}")
