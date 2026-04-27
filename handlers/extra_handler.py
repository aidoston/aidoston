"""
Qo'shimcha funksiyalar:
- Pomodoro timer
- Valyuta konvertor
- Byudjet boshqaruvi
- Haftalik maqsadlar
- Streak tracker
"""

import os
import asyncio
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from database import (
    set_monthly_budget, get_monthly_budget,
    get_expenses_by_category_month,
    add_goal, get_active_goals, update_goal_progress,
    update_streak, get_streak, get_monthly_summary
)
from utils.formatters import format_currency

ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))

# USD kurslari (taxminiy, real vaqtda yangilanmaydi)
EXCHANGE_RATES = {
    "USD": 1.0,
    "UZS": 12700.0,
    "RUB": 90.0,
    "EUR": 0.92,
    "KZT": 450.0,
    "TRY": 32.0,
}


# ==================== POMODORO ====================

active_pomodoros = {}  # user_id: {start, duration, task}


async def start_pomodoro(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pomodoro timer boshlash"""
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return

    args = context.args
    task = " ".join(args) if args else "Ish"
    duration = 25  # daqiqa

    # Agar argument raqam bo'lsa, shuni davomiyligi deb ol
    if args and args[0].isdigit():
        duration = int(args[0])
        task = " ".join(args[1:]) if len(args) > 1 else "Ish"

    active_pomodoros[user_id] = {
        "start": datetime.now(),
        "duration": duration,
        "task": task
    }

    keyboard = [[
        InlineKeyboardButton("⏹ To'xtatish", callback_data="pomodoro_stop"),
        InlineKeyboardButton("⏱ Qancha qoldi?", callback_data="pomodoro_check"),
    ]]

    await update.message.reply_text(
        f"🍅 *Pomodoro boshlandi!*\n\n"
        f"📝 Vazifa: {task}\n"
        f"⏱ Davomiyligi: {duration} daqiqa\n"
        f"🏁 Tugaydi: {(datetime.now() + timedelta(minutes=duration)).strftime('%H:%M')}\n\n"
        f"Konsentratsiya! Hech narsa chalg'itmasin 💪",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

    # Timer - fon da ishlaydi
    asyncio.create_task(
        _pomodoro_timer(update, context, user_id, duration, task)
    )


async def _pomodoro_timer(update, context, user_id: int, duration: int, task: str):
    """Pomodoro tugaganda xabar yuborish"""
    await asyncio.sleep(duration * 60)

    if user_id in active_pomodoros:
        del active_pomodoros[user_id]
        keyboard = [[
            InlineKeyboardButton("✅ Yangi Pomodoro", callback_data="pomodoro_new"),
            InlineKeyboardButton("☕ 5 min dam", callback_data="pomodoro_break"),
        ]]
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"🍅 *Pomodoro tugadi!* \n\n"
                     f"✅ Vazifa: {task}\n"
                     f"⏱ {duration} daqiqa ish qildingiz!\n\n"
                     f"Ajoyib! Endi 5 daqiqa dam oling ☕",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        except Exception:
            pass


async def pomodoro_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Pomodoro tugmalari"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data == "pomodoro_stop":
        if user_id in active_pomodoros:
            elapsed = (datetime.now() - active_pomodoros[user_id]["start"]).seconds // 60
            del active_pomodoros[user_id]
            await query.edit_message_text(
                f"⏹ Pomodoro to'xtatildi.\n"
                f"⏱ {elapsed} daqiqa ish qildingiz."
            )
        else:
            await query.edit_message_text("❌ Aktiv Pomodoro yo'q.")

    elif query.data == "pomodoro_check":
        if user_id in active_pomodoros:
            p = active_pomodoros[user_id]
            elapsed = (datetime.now() - p["start"]).seconds // 60
            remaining = p["duration"] - elapsed
            await query.answer(f"⏱ {remaining} daqiqa qoldi!", show_alert=True)
        else:
            await query.answer("❌ Aktiv Pomodoro yo'q", show_alert=True)

    elif query.data == "pomodoro_break":
        await query.edit_message_text(
            "☕ *5 daqiqa dam olish!*\n\n"
            "• Ko'zingizni yoping\n"
            "• Chuqur nafas oling\n"
            "• Suv iching\n\n"
            "5 daqiqadan keyin /pomodoro bilan yangi sessiya boshlang!",
            parse_mode="Markdown"
        )

    elif query.data == "pomodoro_new":
        await query.edit_message_text(
            "🍅 Yangi Pomodoro uchun:\n/pomodoro [vazifa nomi]\n\nMasalan: /pomodoro Hisobot yozish"
        )


# ==================== VALYUTA KONVERTOR ====================

async def currency_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Valyuta konvertori: /valyuta 100 USD UZS"""
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return

    args = context.args

    if not args or len(args) < 3:
        rates_text = "\n".join([
            f"• 1 USD = {EXCHANGE_RATES['UZS']:,.0f} UZS",
            f"• 1 USD = {EXCHANGE_RATES['RUB']:,.0f} RUB",
            f"• 1 USD = {EXCHANGE_RATES['EUR']:,.2f} EUR",
            f"• 1 USD = {EXCHANGE_RATES['KZT']:,.0f} KZT",
        ])
        await update.message.reply_text(
            f"💱 *Valyuta Konvertor*\n\n"
            f"Foydalanish: `/valyuta 100 USD UZS`\n\n"
            f"*Joriy kurslar (taxminiy):*\n{rates_text}\n\n"
            f"Valyutalar: USD, UZS, RUB, EUR, KZT, TRY",
            parse_mode="Markdown"
        )
        return

    try:
        amount = float(args[0].replace(",", ""))
        from_cur = args[1].upper()
        to_cur = args[2].upper()

        if from_cur not in EXCHANGE_RATES or to_cur not in EXCHANGE_RATES:
            await update.message.reply_text(
                "❌ Valyuta topilmadi.\nMavjud: USD, UZS, RUB, EUR, KZT, TRY"
            )
            return

        # USD orqali konvertatsiya
        usd_amount = amount / EXCHANGE_RATES[from_cur]
        result = usd_amount * EXCHANGE_RATES[to_cur]

        await update.message.reply_text(
            f"💱 *Valyuta Konvertatsiya*\n\n"
            f"📥 {amount:,.2f} {from_cur}\n"
            f"📤 {result:,.2f} {to_cur}\n\n"
            f"_Kurs taxminiy, real kurs farq qilishi mumkin_",
            parse_mode="Markdown"
        )
    except ValueError:
        await update.message.reply_text("❌ Miqdorni to'g'ri kiriting. Masalan: /valyuta 100 USD UZS")


# ==================== BYUDJET ====================

async def budget_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/byudjet - oylik byudjet ko'rish yoki o'rnatish"""
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return

    args = context.args
    now = datetime.now()
    month = now.strftime("%Y-%m")

    if args and args[0].replace(",", "").isdigit():
        # Byudjet o'rnatish
        amount = float(args[0].replace(",", ""))
        await set_monthly_budget(user_id, amount, "UZS", month)
        await update.message.reply_text(
            f"✅ *Bu oylik byudjet o'rnatildi!*\n\n"
            f"💰 Byudjet: {format_currency(amount, 'UZS')}\n"
            f"📅 Oy: {now.strftime('%B %Y')}",
            parse_mode="Markdown"
        )
    else:
        # Byudjet holati
        budget = await get_monthly_budget(user_id, month)
        summary = await get_monthly_summary(user_id, now.year, now.month)

        total_expense = 0
        for amount, currency in (summary.get("expenses") or []):
            if amount and currency == "UZS":
                total_expense += amount

        if budget:
            budget_amount = budget["amount"]
            remaining = budget_amount - total_expense
            percent = (total_expense / budget_amount * 100) if budget_amount > 0 else 0

            # Progress bar
            filled = int(percent / 10)
            bar = "🟩" * min(filled, 10) + "⬜" * max(0, 10 - filled)
            if percent > 80:
                bar = "🟥" * min(filled, 10) + "⬜" * max(0, 10 - filled)
            elif percent > 60:
                bar = "🟨" * min(filled, 10) + "⬜" * max(0, 10 - filled)

            status = "✅ Yaxshi" if percent < 60 else ("⚠️ Ehtiyot" if percent < 90 else "🚨 Limit!")

            await update.message.reply_text(
                f"📊 *{now.strftime('%B %Y')} Byudjet*\n\n"
                f"💰 Byudjet: {format_currency(budget_amount, 'UZS')}\n"
                f"💸 Sarflangan: {format_currency(total_expense, 'UZS')}\n"
                f"💵 Qolgan: {format_currency(max(0, remaining), 'UZS')}\n\n"
                f"{bar} {percent:.0f}%\n"
                f"Holat: {status}\n\n"
                f"_Byudjet o'rnatish: /byudjet 5000000_",
                parse_mode="Markdown"
            )
        else:
            await update.message.reply_text(
                f"📊 *Byudjet o'rnatilmagan*\n\n"
                f"Bu oylik xarajat: {format_currency(total_expense, 'UZS')}\n\n"
                f"Byudjet o'rnatish uchun:\n`/byudjet 5000000`\n\n"
                f"(Masalan: 5,000,000 so'm)",
                parse_mode="Markdown"
            )


# ==================== MAQSADLAR ====================

async def goals_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/maqsad - maqsadlarni boshqarish"""
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return

    args = context.args

    if args:
        # Yangi maqsad qo'shish
        title = " ".join(args)
        target = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d")
        goal_id = await add_goal(user_id, title, target)
        await update.message.reply_text(
            f"🎯 *Yangi maqsad qo'shildi!*\n\n"
            f"📌 {title}\n"
            f"📅 Muddat: 30 kun\n"
            f"🆔 #{goal_id}",
            parse_mode="Markdown"
        )
    else:
        goals = await get_active_goals(user_id)

        if not goals:
            await update.message.reply_text(
                "🎯 *Hali maqsad yo'q*\n\n"
                "Maqsad qo'shish: `/maqsad Ingliz tilini o'rganish`",
                parse_mode="Markdown"
            )
            return

        text = "🎯 *Faol maqsadlar:*\n\n"
        keyboard = []
        for g in goals:
            bar_len = g["progress"] // 10
            bar = "🟩" * bar_len + "⬜" * (10 - bar_len)
            text += f"#{g['id']} *{g['title']}*\n{bar} {g['progress']}%\n\n"
            keyboard.append([
                InlineKeyboardButton(
                    f"#{g['id']} progress yangilash",
                    callback_data=f"goal_update_{g['id']}"
                )
            ])

        await update.message.reply_text(
            text, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )


async def goals_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Maqsad tugmalari"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if query.data.startswith("goal_update_"):
        goal_id = int(query.data.split("_")[-1])
        context.user_data["updating_goal"] = goal_id
        keyboard = [
            [InlineKeyboardButton("25%", callback_data=f"goal_prog_{goal_id}_25"),
             InlineKeyboardButton("50%", callback_data=f"goal_prog_{goal_id}_50")],
            [InlineKeyboardButton("75%", callback_data=f"goal_prog_{goal_id}_75"),
             InlineKeyboardButton("100% ✅", callback_data=f"goal_prog_{goal_id}_100")],
        ]
        await query.edit_message_reply_markup(InlineKeyboardMarkup(keyboard))

    elif query.data.startswith("goal_prog_"):
        parts = query.data.split("_")
        goal_id = int(parts[2])
        progress = int(parts[3])
        await update_goal_progress(goal_id, user_id, progress)
        msg = f"✅ Maqsad #{goal_id} - {progress}% ga yangilandi!"
        if progress == 100:
            msg = f"🎉 Tabriklaymiz! Maqsad #{goal_id} bajarildi! 🏆"
        await query.edit_message_text(msg)


# ==================== STREAK VA STATISTIKA ====================

async def mystats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/menstats - shaxsiy statistika"""
    user_id = update.effective_user.id
    if user_id != ADMIN_USER_ID:
        return

    streak_data = await get_streak(user_id)
    current = streak_data.get("current_streak", 0)
    longest = streak_data.get("longest_streak", 0)

    now = datetime.now()
    summary = await get_monthly_summary(user_id, now.year, now.month)
    goals = await get_active_goals(user_id)

    total_expense = sum(a for a, c in (summary.get("expenses") or []) if a and c == "UZS")
    total_income = sum(a for a, c in (summary.get("incomes") or []) if a and c == "UZS")

    streak_emoji = "🔥" if current >= 7 else ("⚡" if current >= 3 else "✨")

    await update.message.reply_text(
        f"📈 *Mening Statistikam*\n\n"
        f"{streak_emoji} *Streak:* {current} kun ketma-ket\n"
        f"🏆 *Eng uzun streak:* {longest} kun\n\n"
        f"💰 *Bu oy daromad:* {format_currency(total_income, 'UZS')}\n"
        f"💸 *Bu oy xarajat:* {format_currency(total_expense, 'UZS')}\n"
        f"💵 *Balans:* {format_currency(total_income - total_expense, 'UZS')}\n\n"
        f"🎯 *Faol maqsadlar:* {len(goals)} ta",
        parse_mode="Markdown"
    )
