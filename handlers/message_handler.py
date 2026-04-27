"""
Matn xabarlarni qayta ishlash handleri
- Admin: barcha funksiyalar (qarz, reja, xarajat...)
- Guruh a'zolari: AI savol-javob (Gemini + fallback)
"""

import os
import json
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from database import (
    add_debt, get_all_debts, get_debt_summary,
    add_plan, get_today_plans,
    add_expense, add_income,
    add_reminder
)
from services import (
    analyze_intent, generate_response,
    generate_daily_plan, generate_debt_analysis,
    should_use_external_ai
)
from utils.formatters import format_debt_list, format_currency, format_plan

ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))
PLAN_CHANNEL_ID = os.getenv("PLAN_CHANNEL_ID")
DEBT_CHANNEL_ID = os.getenv("DEBT_CHANNEL_ID")


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_USER_ID


def is_group_chat(update: Update) -> bool:
    return update.effective_chat.type in ("group", "supergroup", "channel")


def bot_is_mentioned(update: Update, context) -> bool:
    """Guruhda bot mention qilinganmi yoki reply bo'lganmi"""
    msg = update.message
    if not msg:
        return False
    # Reply to bot
    if msg.reply_to_message and msg.reply_to_message.from_user:
        if msg.reply_to_message.from_user.id == context.bot.id:
            return True
    # @mention
    if msg.entities:
        for entity in msg.entities:
            if entity.type == "mention":
                mention_text = msg.text[entity.offset: entity.offset + entity.length]
                bot_username = f"@{context.bot.username}"
                if mention_text.lower() == bot_username.lower():
                    return True
    return False


async def handle_group_question(update: Update, context, text: str):
    """Guruh a'zolari uchun AI javob — Gemini yoki fallback"""
    await update.message.chat.send_action("typing")
    # Bot mention ni matndan olib tashlash
    if context.bot.username:
        text = text.replace(f"@{context.bot.username}", "").strip()
    if not text:
        await update.message.reply_text("❓ Savolingizni yozing.")
        return

    try:
        response = await generate_response(text)
        await update.message.reply_text(response)
    except Exception as e:
        err = str(e)
        if "429" in err or "quota" in err.lower() or "band" in err.lower() or "limit" in err.lower():
            # Gemini limit → fallback AIs
            await update.message.reply_text("⏳ Boshqa AI lardan so'rayapman...")
            from services.multi_ai_service import get_fallback_response
            fallback = await get_fallback_response(text)
            await update.message.reply_text(fallback)
        else:
            await update.message.reply_text(f"❌ Xatolik: {err}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Barcha matn xabarlarni qayta ishlash"""
    if not update.message or not update.message.text:
        return

    user_id = update.effective_user.id
    text = update.message.text.strip()

    # === GURUH CHATI ===
    if is_group_chat(update):
        if bot_is_mentioned(update, context):
            await handle_group_question(update, context, text)
        return  # mention bo'lmasa guruhda jim turadi

    # === SHAXSIY CHAT ===
    if not is_admin(user_id):
        # Shaxsiy chatda admin bo'lmasa — faqat AI savol-javob
        await handle_group_question(update, context, text)
        return

    await update.message.chat.send_action("typing")

    # Admin uchun to'liq funksiyalar
    intent_data = await analyze_intent(text)
    intent = intent_data.get("intent", "savol")
    action = intent_data.get("action", "boshqa")
    data = intent_data.get("data", {})

    should_redirect, redirect_msg = should_use_external_ai(intent_data)
    if should_redirect:
        await update.message.reply_text(redirect_msg, parse_mode="Markdown")
        return

    if intent == "qarz":
        await handle_debt_intent(update, context, action, data, text)
    elif intent == "reja":
        await handle_plan_intent(update, context, action, data, text)
    elif intent == "xarajat":
        await handle_expense_intent(update, context, action, data, text)
    elif intent == "daromad":
        await handle_income_intent(update, context, action, data, text)
    elif intent == "eslatma":
        await handle_reminder_intent(update, context, action, data, text)
    elif intent == "hisobot":
        await handle_report_intent(update, context, text)
    else:
        try:
            response = await generate_response(text)
            await update.message.reply_text(response)
        except Exception as e:
            err = str(e)
            if "429" in err or "quota" in err.lower() or "band" in err.lower():
                await update.message.reply_text("⏳ Boshqa AI lardan so'rayapman...")
                from services.multi_ai_service import get_fallback_response
                fallback = await get_fallback_response(text)
                await update.message.reply_text(fallback)
            else:
                await update.message.reply_text(f"❌ Xatolik: {err}")


async def handle_debt_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    if action == "korish":
        debts = await get_all_debts(user_id)
        analysis = await generate_debt_analysis(debts)
        keyboard = [[
            InlineKeyboardButton("✅ To'landi deb belgilash", callback_data="debt_pay_menu"),
            InlineKeyboardButton("➕ Yangi qarz", callback_data="debt_add_menu")
        ]]
        await update.message.reply_text(analysis, reply_markup=InlineKeyboardMarkup(keyboard))

    elif action == "qoshish":
        amount = data.get("miqdor")
        person = data.get("shaxs")
        valyuta = data.get("valyuta", "UZS")
        if amount and person:
            debt_type = "men_oldim" if any(
                w in original_text.lower() for w in ["oldim", "olar", "berdi", "beribdi"]
            ) else "men_berdim"
            debt_id = await add_debt(
                user_id=user_id, person_name=person, amount=float(amount),
                currency=valyuta, debt_type=debt_type,
                description=original_text, due_date=data.get("sana")
            )
            debt_text = (
                f"{'💸 Bergan' if debt_type == 'men_berdim' else '💰 Olgan'} qarz\n"
                f"👤 {person}\n💵 {format_currency(float(amount), valyuta)}\n"
                f"📅 {datetime.now().strftime('%d.%m.%Y')}\n📝 {original_text}"
            )
            if DEBT_CHANNEL_ID:
                try:
                    await context.bot.send_message(chat_id=DEBT_CHANNEL_ID, text=debt_text)
                except Exception:
                    pass
            emoji = "💸" if debt_type == "men_berdim" else "💰"
            direction = "bergansiz" if debt_type == "men_berdim" else "olgansiz"
            await update.message.reply_text(
                f"{emoji} Qarz saqlandi!\n\n👤 Shaxs: {person}\n"
                f"💵 Miqdor: {format_currency(float(amount), valyuta)}\n"
                f"📊 Holat: {person}ga {direction}\n🆔 ID: #{debt_id}"
            )
        else:
            response = await generate_response(
                original_text,
                context="Foydalanuvchi qarz haqida gapirdi lekin kimga/kimdan va qancha miqdor aniq emas. Aniq ma'lumotlarni so'ra."
            )
            await update.message.reply_text(response)

    elif action == "tolash":
        debts = await get_all_debts(user_id)
        if not debts:
            await update.message.reply_text("✅ To'lanadigan qarz yo'q!")
            return
        debt_list = format_debt_list(debts)
        await update.message.reply_text(
            f"📋 Qarzlar ro'yxati:\n\n{debt_list}\n\n"
            "Qaysi qarzni to'landi deb belgilash kerak? ID raqamini yuboring (masalan: #3)"
        )
        context.user_data["awaiting_debt_pay"] = True


async def handle_plan_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    if action == "korish":
        plans = await get_today_plans(user_id)
        if plans:
            plan_text = "\n\n".join([format_plan(p) for p in plans])
            await update.message.reply_text(f"📅 Bugungi rejalar:\n\n{plan_text}")
        else:
            await update.message.reply_text(
                "📅 Bugun uchun reja yo'q.\n\nReja tuzish uchun vazifalaringizni yozing!\n"
                "Masalan: 'Bugun: soat 9 da uchrashuv, bank, sport zalga borish'"
            )
    elif action == "yaratish":
        plan = await generate_daily_plan(original_text)
        today = datetime.now().strftime("%Y-%m-%d")
        plan_id = await add_plan(user_id=user_id, plan_date=today, tasks=original_text, priority="normal")
        channel_text = f"📅 {datetime.now().strftime('%d.%m.%Y')} - Kunlik Reja\n\n{plan}"
        if PLAN_CHANNEL_ID:
            try:
                await context.bot.send_message(chat_id=PLAN_CHANNEL_ID, text=channel_text)
            except Exception:
                pass
        await update.message.reply_text(f"✅ Reja saqlandi va kanalga yuborildi!\n\n{plan}")


async def handle_expense_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    amount = data.get("miqdor")
    valyuta = data.get("valyuta", "UZS")
    kategoriya = data.get("kategoriya", "Boshqa")
    if amount:
        await add_expense(user_id=user_id, amount=float(amount), currency=valyuta,
                          category=kategoriya, description=original_text)
        await update.message.reply_text(
            f"💸 Xarajat saqlandi!\n\n💵 {format_currency(float(amount), valyuta)}\n"
            f"🏷️ Kategoriya: {kategoriya}\n📝 {original_text}"
        )
    else:
        response = await generate_response(original_text, context="Foydalanuvchi xarajat haqida gapirdi lekin miqdor aniq emas.")
        await update.message.reply_text(response)


async def handle_income_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    amount = data.get("miqdor")
    valyuta = data.get("valyuta", "UZS")
    if amount:
        await add_income(user_id=user_id, amount=float(amount), currency=valyuta,
                         source=data.get("tavsif", "Noma'lum"), description=original_text)
        await update.message.reply_text(
            f"💰 Daromad saqlandi!\n\n💵 {format_currency(float(amount), valyuta)}\n📝 {original_text}"
        )
    else:
        response = await generate_response(original_text)
        await update.message.reply_text(response)


async def handle_reminder_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    sana = data.get("sana")
    if sana:
        await add_reminder(user_id=user_id, message=original_text, remind_at=sana)
        await update.message.reply_text(
            f"⏰ Eslatma o'rnatildi!\n\n📝 {original_text}\n🕐 Vaqti: {sana}"
        )
    else:
        await update.message.reply_text(
            "⏰ Eslatma uchun vaqtni ham ayting!\n\n"
            "Masalan: 'Ertaga soat 10 da do'xtorga borish'"
        )


async def handle_report_intent(update, context, original_text):
    keyboard = [[
        InlineKeyboardButton("📅 Bugungi reja", callback_data="report_today_plan"),
        InlineKeyboardButton("💰 Qarzlar", callback_data="report_debts"),
    ], [
        InlineKeyboardButton("💸 Bu oylik xarajat", callback_data="report_monthly_expense"),
        InlineKeyboardButton("📊 Umumiy holat", callback_data="report_summary"),
    ]]
    await update.message.reply_text("📊 Qaysi hisobotni ko'rmoqchisiz?", reply_markup=InlineKeyboardMarkup(keyboard))
