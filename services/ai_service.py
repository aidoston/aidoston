"""
Gemini AI Service
gemini-1.5-flash - bepul tier ko'proq (1500 req/kun)
Retry + backoff - 429 xatolarida avtomatik qayta urinish
"""

import google.generativeai as genai
import os
import json
import asyncio
import time
from datetime import datetime

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# gemini-1.5-flash: 1500 req/kun bepul (gemini-2.0-flash dan ko'p)
# gemini-1.5-flash-8b: eng ko'p bepul quota
flash_model = genai.GenerativeModel("gemini-1.5-flash-8b")
pro_model = genai.GenerativeModel("gemini-1.5-flash")

# Rate limiting - so'rovlar orasida minimal vaqt
_last_request_time = 0
MIN_REQUEST_INTERVAL = 1.0  # sekundda 1 ta so'rov max


async def _rate_limited_generate(model, prompt, max_retries=3):
    """429 xatolikda avtomatik retry + backoff"""
    global _last_request_time

    for attempt in range(max_retries):
        # Rate limiting - so'rovlar orasida pauza
        now = time.time()
        elapsed = now - _last_request_time
        if elapsed < MIN_REQUEST_INTERVAL:
            await asyncio.sleep(MIN_REQUEST_INTERVAL - elapsed)

        try:
            _last_request_time = time.time()
            # Sync funksiyani async da ishlatish
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None, lambda: model.generate_content(prompt)
            )
            return response.text.strip()

        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "quota" in err_str.lower() or "rate" in err_str.lower():
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) * 10  # 10s, 20s, 40s
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    raise Exception("QUOTA_EXCEEDED")
            raise e

    raise Exception("Maksimal urinishlar soni tugadi.")


SYSTEM_PROMPT = """Siz shaxsiy AI yordamchisiz. Foydalanuvchi o'zbek tilida gaplashadi.

Siz quyidagilarga yordam berasiz:
1. Kunlik reja tuzish va boshqarish
2. Qarzlarni kuzatish (kim kimga qancha qarz)
3. Moliyaviy hisob-kitob (xarajat, daromad, byudjet)
4. Eslatmalar o'rnatish
5. Vaqtni samarali boshqarish
6. Har qanday savol va vazifalar

Javob berish qoidalari:
- Har doim o'zbek tilida javob bering
- Qisqa, aniq va foydali bo'ling
- Raqamlar va ro'yxatlarni tartibli ko'rsating
- Do'stona va yordam beruvchi ohangda gapiring
- Pul miqdorlarini ko'rsatganda vergul bilan ajrating (masalan: 1,500,000 so'm)

Muhim: Foydalanuvchi sizni "bot" deb emas, "yordamchi" deb his qilsin."""


async def analyze_intent(text: str) -> dict:
    """Xabar niyatini aniqlash"""
    prompt = f"""Quyidagi xabarni tahlil qil va JSON formatida javob ber:

Xabar: "{text}"

JSON formatda qaytarish kerak (boshqa hech narsa yozma):
{{
    "intent": "qarz|reja|xarajat|daromad|eslatma|savol|hisobot|boshqa",
    "action": "qoshish|korish|tolash|yaratish|hisoblash|boshqa",
    "data": {{
        "miqdor": null,
        "valyuta": "UZS",
        "shaxs": null,
        "sana": null,
        "tavsif": null,
        "kategoriya": null
    }},
    "murakkablik": "oddiy|murakkab"
}}"""

    try:
        text_response = await _rate_limited_generate(flash_model, prompt)
        if "```json" in text_response:
            text_response = text_response.split("```json")[1].split("```")[0]
        elif "```" in text_response:
            text_response = text_response.split("```")[1].split("```")[0]
        return json.loads(text_response.strip())
    except Exception:
        return {"intent": "savol", "action": "boshqa", "data": {}, "murakkablik": "oddiy"}


async def generate_response(user_message: str, context: str = "", use_pro: bool = False) -> str:
    """Foydalanuvchiga javob generatsiya qilish"""
    model = pro_model if use_pro else flash_model
    full_prompt = f"""{SYSTEM_PROMPT}

Hozirgi vaqt: {datetime.now().strftime('%Y-%m-%d %H:%M')}

{f"Ma'lumot konteksti:{context}" if context else ""}

Foydalanuvchi: {user_message}

Yordamchi:"""

    try:
        return await _rate_limited_generate(model, full_prompt)
    except Exception as e:
        err = str(e)
        if "QUOTA_EXCEEDED" in err or "429" in err or "quota" in err.lower():
            from services.multi_ai_service import get_fallback_response
            return await get_fallback_response(user_message)
        return f"❌ Xatolik yuz berdi: {err}"


async def generate_daily_plan(tasks_input: str) -> str:
    prompt = f"""{SYSTEM_PROMPT}

Foydalanuvchi bugun quyidagi vazifalarini aytdi:
{tasks_input}

Ularga asoslanib quyidagilarni qil:
1. Vazifalarni muhimlik va vaqt bo'yicha tartibla
2. Har bir vazifaga taxminiy vaqt bel
3. Motivatsion xabar qo'sh
4. Formatni chiroyli va o'qilishi oson qil

Faqat o'zbek tilida javob ber."""
    try:
        return await _rate_limited_generate(pro_model, prompt)
    except Exception as e:
        return f"❌ Reja yaratishda xatolik: {str(e)}"


async def generate_debt_analysis(debts: list) -> str:
    if not debts:
        return "✅ Hozircha hech qanday qarz yo'q!"

    debt_text = "\n".join([
        f"- {d['person_name']}: {d['amount']:,.0f} {d['currency']} "
        f"({'menga qarzdor' if d['debt_type'] == 'men_berdim' else 'mendan olgan'})"
        f"{' - muddati: ' + d['due_date'] if d.get('due_date') else ''}"
        for d in debts
    ])

    prompt = f"""{SYSTEM_PROMPT}

Qarzlar ro'yxati:
{debt_text}

Quyidagilarni qil:
1. Umumiy hisobni ko'rsat
2. Eng katta qarzni ajratib ko'rsat
3. Muddati yaqin qarzlar bo'lsa ogohlantir
4. Umumiy moliyaviy holat haqida qisqa tavsiya ber

O'zbek tilida, chiroyli formatda javob ber."""
    try:
        return await _rate_limited_generate(flash_model, prompt)
    except Exception as e:
        return f"❌ Tahlil qilishda xatolik: {str(e)}"


async def generate_morning_brief(plans: list, debts: list, user_name: str = "Do'stim") -> str:
    today = datetime.now().strftime("%d-%m-%Y, %A")
    plans_text = "\n".join([p.get('tasks', '') for p in plans]) if plans else "Bugungi reja yo'q"
    urgent_debts = [d for d in debts if d.get('due_date')]

    prompt = f"""{SYSTEM_PROMPT}

Ertalabki brief yaratish uchun ma'lumotlar:
- Sana: {today}
- Bugungi rejalar: {plans_text}
- Muddatli qarzlar: {len(urgent_debts)} ta

Qisqa, energik va ijobiy ohangda yoz. O'zbek tilida."""
    try:
        return await _rate_limited_generate(flash_model, prompt)
    except Exception as e:
        return f"🌅 Xayrli tong, {user_name}!\n\nBugun ham samarali kun bo'lsin! 💪"


async def generate_evening_report(plans: list, expenses: list) -> str:
    prompt = f"""{SYSTEM_PROMPT}

Kechki hisobot uchun:
- Bugungi reja: {len(plans)} ta vazifa
- Bugungi xarajatlar: {len(expenses)} ta

Qisqa kechki yakunlovchi xabar yoz. O'zbek tilida, iliq ohangda."""
    try:
        return await _rate_limited_generate(flash_model, prompt)
    except Exception as e:
        return "🌙 Xayrli kech! Bugungi kun uchun rahmat. Ertaga yangi imkoniyatlar kutmoqda! 😊"


async def process_voice_to_text(audio_path: str) -> str:
    try:
        loop = asyncio.get_event_loop()
        myfile = await loop.run_in_executor(None, lambda: genai.upload_file(audio_path))
        response = await loop.run_in_executor(
            None,
            lambda: flash_model.generate_content([
                "Bu audio faylni o'zbek tiliga transkripsiya qil. Faqat transkripsiya matni, boshqa hech narsa yozma.",
                myfile
            ])
        )
        return response.text.strip()
    except Exception as e:
        return f"Audio qayta ishlashda xatolik: {str(e)}"


def should_use_external_ai(intent_data: dict) -> tuple:
    murakkab = intent_data.get("murakkablik") == "murakkab"
    intent = intent_data.get("intent", "")
    if murakkab and intent in ["kod", "matematika", "ilmiy"]:
        return True, (
            "🤖 Bu savol murakkab ko'rinadi. Quyidagi AI lardan biridan foydalanishingiz mumkin:\n\n"
            "• [ChatGPT](https://t.me/ChatGPTBot) - umumiy masalalar uchun\n"
            "• [DeepSeek](https://t.me/deepseek_v3bot) - matematik va kod uchun\n"
            "• [Claude](https://t.me/claude_ai_bot) - tahlil va yozish uchun\n\n"
            "Yoki savolingizni batafsil aytib bering, men ham harakat qilaman! 💪"
        )
    return False, ""
