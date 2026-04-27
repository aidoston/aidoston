"""
Buyruq handlerlari
/start, /help, /debts, /plan, /stats va boshqalar
"""

import os
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from database import (
    get_all_debts, get_debt_summary, get_today_plans,
    get_monthly_summary, mark_debt_paid
)
from services import generate_debt_analysis, generate_morning_brief
from utils.formatters import format_currency, format_debt_list

ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_USER_ID


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bot boshlash"""
    user_id = update.effective_user.id

    if not is_admin(user_id):
        await update.message.reply_text("⛔ Bu bot faqat shaxsiy foydalanish uchun.")
        return

    welcome_text = """🤖 *Shaxsiy AI Yordamchingiz*

Salom! Men sizning kuchli shaxsiy yordamchingizman.

*Nima qila olaman:*
📅 Kunlik reja tuzish va boshqarish
💰 Qarzlarni kuzatish (bergan/olgan)
💸 Xarajat va daromadlarni hisoblash  
⏰ Eslatmalar o'rnatish
📊 Moliyaviy hisobotlar
🎤 Audio xabarlarni tushunish

*Buyruqlar:*
/plan — Bugungi reja
/debts — Qarzlar ro'yxati
/stats — Oylik statistika
/brief — Ertalabki brief
/help — Yordam

*Shunchaki yozing yoki gapirib yuboring!*
Masalan: "Akbardan 500 ming so'm oldim" yoki "Bugungi rejam..."

Bot doim tayyor! 💪"""

    keyboard = [[
        InlineKeyboardButton("📅 Bugungi reja", callback_data="cmd_plan"),
        InlineKeyboardButton("💰 Qarzlar", callback_data="cmd_debts"),
    ], [
        InlineKeyboardButton("📊 Statistika", callback_data="cmd_stats"),
        InlineKeyboardButton("⏰ Eslatma", callback_data="cmd_reminder"),
    ]]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        welcome_text,
        parse_mode="Markdown",
        reply_markup=reply_markup
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Yordam ko'rsatish"""
    if not is_admin(update.effective_user.id):
        return

    help_text = """📖 *Yordam - Qanday ishlatish*

*🗣️ Oddiy gapirish:*
Bot sizning so'zlaringizni tushunadi.

*Qarz misollari:*
• "Sardorga 200k so'm berdim"
• "Temurdan 1 million oldim"
• "Qarzlarimni ko'rsat"
• "Sardor qarzini to'ladi"

*Reja misollari:*
• "Bugun: bank, bozor, sport"
• "Bugungi rejam nima?"
• "Reja tuz: soat 9 uchrashuv, 12 lunch, 3 sport"

*Xarajat/Daromad:*
• "Taksi uchun 15k sarfladim"
• "Bugun 500k oldin oylik"
• "Kino 80 ming tushdi"

*Eslatma:*
• "Ertaga soat 10 da shifokor"
• "5-yanvar to'lov muddati"

*Buyruqlar:*
/plan — Bugungi rejalar
/debts — Barcha qarzlar
/stats — Oylik hisobot
/brief — Ertalabki xulosa
/clear — Menyu yopish

*🎤 Audio:*
Ovozli xabar yuboring - bot tushunadi!"""

    await update.message.reply_text(help_text, parse_mode="Markdown")


async def debts_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Qarzlar ro'yxati"""
    if not is_admin(update.effective_user.id):
        return

    user_id = update.effective_user.id
    await update.message.chat.send_action("typing")

    debts = await get_all_debts(user_id)
    analysis = await generate_debt_analysis(debts)

    keyboard = []
    if debts:
        keyboard = [[
            InlineKeyboardButton("✅ To'landi belgilash", callback_data="debt_pay_menu"),
            InlineKeyboardButton("🔄 Yangilash", callback_data="refresh_debts"),
        ]]

    reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None
    await update.message.reply_text(analysis, reply_markup=reply_markup)


async def plan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Bugungi reja"""
    if not is_admin(update.effective_user.id):
        return

    user_id = update.effective_user.id
    plans = await get_today_plans(user_id)

    if plans:
        plan_text = f"📅 *Bugungi reja - {datetime.now().strftime('%d.%m.%Y')}*\n\n"
        for i, plan in enumerate(plans, 1):
            plan_text += f"{i}. {plan['tasks']}\n"

        keyboard = [[
            InlineKeyboardButton("➕ Yangi vazifa qo'sh", callback_data="plan_add"),
            InlineKeyboardButton("🔄 Yangilash", callback_data="refresh_plan"),
        ]]
        await update.message.reply_text(
            plan_text,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await update.message.reply_text(
            f"📅 *{datetime.now().strftime('%d.%m.%Y')} - Bugungi reja*\n\n"
            "Hali reja tuzilmagan.\n\n"
            "Vazifalaringizni yozing, men rejalashtirib beraman!\n"
            "Masalan: _'Bugun: bank, bozor, do'xtorga borish, hisobot yozish'_",
            parse_mode="Markdown"
        )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Oylik statistika"""
    if not is_admin(update.effective_user.id):
        return

    user_id = update.effective_user.id
    now = datetime.now()

    await update.message.chat.send_action("typing")
    summary = await get_monthly_summary(user_id, now.year, now.month)

    month_name = now.strftime("%B %Y")
    stats_text = f"📊 *{month_name} Moliyaviy Hisobot*\n\n"

    # Daromadlar
    if summary["incomes"]:
        stats_text += "💰 *Daromadlar:*\n"
        for amount, currency in summary["incomes"]:
            if amount:
                stats_text += f"  • {format_currency(amount, currency or 'UZS')}\n"
    else:
        stats_text += "💰 *Daromad:* Mavjud emas\n"

    stats_text += "\n"

    # Xarajatlar
    if summary["expenses"]:
        stats_text += "💸 *Xarajatlar:*\n"
        for amount, currency in summary["expenses"]:
            if amount:
                stats_text += f"  • {format_currency(amount, currency or 'UZS')}\n"
    else:
        stats_text += "💸 *Xarajat:* Mavjud emas\n"

    stats_text += "\n"

    # Kategoriyalar bo'yicha
    if summary["by_category"]:
        stats_text += "🏷️ *Kategoriyalar:*\n"
        for category, amount in summary["by_category"][:5]:  # Top 5
            if amount:
                stats_text += f"  • {category or 'Boshqa'}: {format_currency(amount, 'UZS')}\n"

    keyboard = [[
        InlineKeyboardButton("📅 Kunlik", callback_data="stats_daily"),
        InlineKeyboardButton("📆 Haftalik", callback_data="stats_weekly"),
        InlineKeyboardButton("📊 Oylik", callback_data="stats_monthly"),
    ]]

    await update.message.reply_text(
        stats_text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def brief_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ertalabki brief"""
    if not is_admin(update.effective_user.id):
        return

    user_id = update.effective_user.id
    await update.message.chat.send_action("typing")

    plans = await get_today_plans(user_id)
    from database import get_all_debts
    debts = await get_all_debts(user_id)

    brief = await generate_morning_brief(plans, debts)
    await update.message.reply_text(brief)


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tugma bosishlarni qayta ishlash"""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    if not is_admin(user_id):
        return

    data = query.data

    # Qarz menyu
    if data == "debt_pay_menu":
        debts = await get_all_debts(user_id)
        if not debts:
            await query.edit_message_text("✅ To'lanadigan qarz yo'q!")
            return

        keyboard = []
        for debt in debts[:8]:  # Max 8 ta tugma
            label = f"#{debt['id']} {debt['person_name']} - {format_currency(debt['amount'], debt['currency'])}"
            keyboard.append([InlineKeyboardButton(label, callback_data=f"pay_debt_{debt['id']}")])

        keyboard.append([InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel")])

        await query.edit_message_text(
            "✅ Qaysi qarzni to'landi deb belgilash kerak?",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif data.startswith("pay_debt_"):
        debt_id = int(data.split("_")[-1])
        success = await mark_debt_paid(debt_id, user_id)

        if success:
            await query.edit_message_text(f"✅ Qarz #{debt_id} to'landi deb belgilandi!")
        else:
            await query.edit_message_text("❌ Xatolik yuz berdi.")

    elif data == "refresh_debts":
        debts = await get_all_debts(user_id)
        analysis = await generate_debt_analysis(debts)
        keyboard = [[
            InlineKeyboardButton("✅ To'landi belgilash", callback_data="debt_pay_menu"),
            InlineKeyboardButton("🔄 Yangilash", callback_data="refresh_debts"),
        ]]
        try:
            await query.edit_message_text(analysis, reply_markup=InlineKeyboardMarkup(keyboard))
        except Exception:
            pass

    elif data == "cmd_plan":
        plans = await get_today_plans(user_id)
        if plans:
            text = f"📅 Bugungi reja:\n\n" + "\n".join([f"• {p['tasks']}" for p in plans])
        else:
            text = "📅 Bugun uchun reja yo'q. Vazifalaringizni yozing!"
        await query.edit_message_text(text)

    elif data == "cmd_debts":
        debts = await get_all_debts(user_id)
        analysis = await generate_debt_analysis(debts)
        await query.edit_message_text(analysis)

    elif data == "cancel":
        await query.edit_message_text("❌ Bekor qilindi.")

    elif data in ["report_today_plan", "report_debts", "report_monthly_expense", "report_summary"]:
        await handle_report_callback(query, user_id, data)


async def handle_report_callback(query, user_id: int, report_type: str):
    """Hisobot tugmalari"""
    if report_type == "report_today_plan":
        plans = await get_today_plans(user_id)
        if plans:
            text = "📅 Bugungi rejalar:\n\n" + "\n".join([f"• {p['tasks']}" for p in plans])
        else:
            text = "📅 Bugun uchun reja yo'q."
        await query.edit_message_text(text)

    elif report_type == "report_debts":
        debts = await get_all_debts(user_id)
        analysis = await generate_debt_analysis(debts)
        await query.edit_message_text(analysis)

    elif report_type == "report_monthly_expense":
        now = datetime.now()
        summary = await get_monthly_summary(user_id, now.year, now.month)
        text = f"💸 {now.strftime('%B %Y')} xarajatlar:\n\n"
        if summary["expenses"]:
            for amount, currency in summary["expenses"]:
                if amount:
                    text += f"• {format_currency(amount, currency or 'UZS')}\n"
            if summary["by_category"]:
                text += "\n🏷️ Kategoriyalar:\n"
                for cat, amt in summary["by_category"][:5]:
                    text += f"• {cat or 'Boshqa'}: {format_currency(amt, 'UZS')}\n"
        else:
            text += "Xarajat yo'q."
        await query.edit_message_text(text)
