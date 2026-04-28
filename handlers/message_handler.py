"""
Matn xabarlarni qayta ishlash
- Admin: to'liq funksiyalar
- Guruh: AI savol-javob + avtomatik yaxshilash + bot mention fallback
"""

import os
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from database import (
    add_debt, get_all_debts,
    add_plan, get_today_plans,
    add_expense, add_income, add_reminder
)
from services import (
    analyze_intent, generate_response,
    generate_daily_plan, generate_debt_analysis,
    should_use_external_ai
)
from services.multi_ai_service import (
    is_improve_request, is_hard_question,
    get_group_bots_mention, improve_response
)
from utils.formatters import format_debt_list, format_currency, format_plan

ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))
PLAN_CHANNEL_ID = os.getenv("PLAN_CHANNEL_ID")
DEBT_CHANNEL_ID = os.getenv("DEBT_CHANNEL_ID")


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_USER_ID


def is_group(update: Update) -> bool:
    return update.effective_chat.type in ("group", "supergroup")


def bot_mentioned(update: Update, context) -> bool:
    msg = update.message
    if not msg:
        return False
    if msg.reply_to_message and msg.reply_to_message.from_user:
        if msg.reply_to_message.from_user.id == context.bot.id:
            return True
    if msg.entities:
        for e in msg.entities:
            if e.type == "mention":
                name = msg.text[e.offset:e.offset + e.length]
                if name.lower() == f"@{context.bot.username}".lower():
                    return True
    return False


def clean_text(text: str, bot_username: str) -> str:
    return text.replace(f"@{bot_username}", "").strip()


async def ai_answer(update: Update, context, text: str):
    """
    AI javob beradi. Xatolik bo'lsa guruh botlarini mention qiladi.
    Oldingi javob saqlangan bo'lsa va yaxshilash so'ralsa — improve qiladi.
    """
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    await update.message.chat.send_action("typing")

    # --- Yaxshilash so'rovi (to'liqroq, aniqroq...) ---
    last = context.chat_data.get(f"last_{user_id}")
    if last and is_improve_request(text):
        try:
            improved = await improve_response(last["question"], last["answer"], text)
            context.chat_data[f"last_{user_id}"] = {
                "question": last["question"],
                "answer": improved
            }
            await update.message.reply_text(
                f"✨ Yaxshilangan javob:\n\n{improved}",
                reply_to_message_id=update.message.message_id
            )
            return
        except Exception as e:
            err = str(e)
            is_quota = any(w in err for w in ["429", "quota", "band", "limit", "Limit"])
            if not is_quota:
                await update.message.reply_text(f"❌ Xatolik: {err}")
                return
            # Limit → pollinations bilan yaxshilash
            try:
                from services.multi_ai_service import get_fallback_response
                fallback = await get_fallback_response(last["question"] + " (" + text + ")")
                context.chat_data[f"last_{user_id}"] = {"question": last["question"], "answer": fallback}
                await update.message.reply_text("✨ Yaxshilangan javob:\n\n" + fallback)
                return
            except Exception:
                pass

    # --- Asosiy AI javob (Gemini) ---
    hard = is_hard_question(text)
    gemini_ok = False
    try:
        response = await generate_response(text, use_pro=hard)
        context.chat_data[f"last_{user_id}"] = {"question": text, "answer": response}
        await update.message.reply_text(response)
        gemini_ok = True
        return
    except Exception as e:
        err = str(e)
        # Gemini limit emas, boshqa xato → xatoni ko'rsat
        is_quota_err = any(w in err for w in ["429", "quota", "band", "limit", "Limit"])
        if not is_quota_err:
            await update.message.reply_text(f"❌ Xatolik: {err}")
            return
        # Limit xatosi — pollinations ga o'tamiz

    if not gemini_ok:
        # --- Pollinations.ai fallback (API keysiz, bepul, cheksiz) ---
        await update.message.chat.send_action("typing")
        from services.multi_ai_service import get_fallback_response
        fallback = await get_fallback_response(text)
        context.chat_data[f"last_{user_id}"] = {"question": text, "answer": fallback}
        await update.message.reply_text(fallback)

        # Guruhda qo'shimcha AI botlarni ham mention qil
        if is_group(update):
            mention_msg = get_group_bots_mention(text)
            if mention_msg:
                await context.bot.send_message(chat_id=chat_id, text=mention_msg)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    user_id = update.effective_user.id
    text = update.message.text.strip()
    if context.bot.username:
        text = clean_text(text, context.bot.username)
    if not text:
        return

    # === GURUH ===
    if is_group(update):
        if bot_mentioned(update, context):
            await ai_answer(update, context, text)
        return

    # === SHAXSIY CHAT — admin ===
    if is_admin(user_id):
        await update.message.chat.send_action("typing")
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
            await ai_answer(update, context, text)
    else:
        # Shaxsiy chatda admin bo'lmasa — faqat AI savol-javob
        await ai_answer(update, context, text)


# ===================== ADMIN HANDLERS =====================

async def handle_debt_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    if action == "korish":
        debts = await get_all_debts(user_id)
        analysis = await generate_debt_analysis(debts)
        keyboard = [[
            InlineKeyboardButton("✅ To'landi", callback_data="debt_pay_menu"),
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
            if DEBT_CHANNEL_ID:
                try:
                    await context.bot.send_message(chat_id=DEBT_CHANNEL_ID, text=(
                        f"{'💸 Bergan' if debt_type == 'men_berdim' else '💰 Olgan'} qarz\n"
                        f"👤 {person}\n💵 {format_currency(float(amount), valyuta)}\n"
                        f"📅 {datetime.now().strftime('%d.%m.%Y')}\n📝 {original_text}"
                    ))
                except Exception:
                    pass
            emoji = "💸" if debt_type == "men_berdim" else "💰"
            direction = "bergansiz" if debt_type == "men_berdim" else "olgansiz"
            await update.message.reply_text(
                f"{emoji} Qarz saqlandi!\n\n👤 {person}\n"
                f"💵 {format_currency(float(amount), valyuta)}\n"
                f"📊 {person}ga {direction}\n🆔 #{debt_id}"
            )
        else:
            resp = await generate_response(original_text,
                context="Qarz haqida gapirdi lekin kimga/kimdan va miqdor aniq emas. So'ra.")
            await update.message.reply_text(resp)

    elif action == "tolash":
        debts = await get_all_debts(user_id)
        if not debts:
            await update.message.reply_text("✅ To'lanadigan qarz yo'q!")
            return
        await update.message.reply_text(
            f"📋 Qarzlar:\n\n{format_debt_list(debts)}\n\nQaysi ID? (masalan: #3)"
        )
        context.user_data["awaiting_debt_pay"] = True


async def handle_plan_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    if action == "korish":
        plans = await get_today_plans(user_id)
        if plans:
            await update.message.reply_text(
                "📅 Bugungi rejalar:\n\n" + "\n\n".join([format_plan(p) for p in plans])
            )
        else:
            await update.message.reply_text(
                "📅 Bugun uchun reja yo'q.\n\nMisol: 'Bugun: soat 9 uchrashuv, bank, sport'"
            )
    elif action == "yaratish":
        plan = await generate_daily_plan(original_text)
        today = datetime.now().strftime("%Y-%m-%d")
        await add_plan(user_id=user_id, plan_date=today, tasks=original_text, priority="normal")
        if PLAN_CHANNEL_ID:
            try:
                await context.bot.send_message(
                    chat_id=PLAN_CHANNEL_ID,
                    text=f"📅 {datetime.now().strftime('%d.%m.%Y')} - Kunlik Reja\n\n{plan}"
                )
            except Exception:
                pass
        await update.message.reply_text(f"✅ Reja saqlandi!\n\n{plan}")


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
            f"🏷️ {kategoriya}\n📝 {original_text}"
        )
    else:
        resp = await generate_response(original_text, context="Xarajat miqdori aniq emas, so'ra.")
        await update.message.reply_text(resp)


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
        resp = await generate_response(original_text)
        await update.message.reply_text(resp)


async def handle_reminder_intent(update, context, action, data, original_text):
    user_id = update.effective_user.id
    sana = data.get("sana")
    if sana:
        await add_reminder(user_id=user_id, message=original_text, remind_at=sana)
        await update.message.reply_text(f"⏰ Eslatma o'rnatildi!\n\n📝 {original_text}\n🕐 {sana}")
    else:
        await update.message.reply_text(
            "⏰ Vaqtni ham ayting!\nMasalan: 'Ertaga soat 10 da do'xtorga borish'"
        )


async def handle_report_intent(update, context, original_text):
    keyboard = [[
        InlineKeyboardButton("📅 Bugungi reja", callback_data="report_today_plan"),
        InlineKeyboardButton("💰 Qarzlar", callback_data="report_debts"),
    ], [
        InlineKeyboardButton("💸 Oylik xarajat", callback_data="report_monthly_expense"),
        InlineKeyboardButton("📊 Umumiy holat", callback_data="report_summary"),
    ]]
    await update.message.reply_text("📊 Qaysi hisobotni ko'rmoqchisiz?",
                                    reply_markup=InlineKeyboardMarkup(keyboard))
