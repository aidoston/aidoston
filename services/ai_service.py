"""
Gemini AI Service
Gemini Flash - tez va bepul (kunlik savollar)
Gemini Pro - murakkab tahlillar uchun
"""

import google.generativeai as genai
import os
import json
from datetime import datetime

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Ikki model - Flash tez va bepul, Pro aqlli
flash_model = genai.GenerativeModel("gemini-2.0-flash-exp")
pro_model = genai.GenerativeModel("gemini-1.5-pro")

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
    """
    Xabar niyatini aniqlash - qaysi funksiyaga tegishli
    Returns: {intent, action, data}
    """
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
}}

Misollar:
- "Akbardan 500 ming oldim" → intent: "qarz", action: "qoshish"
- "Bugun nima qilishim kerak?" → intent: "reja", action: "korish"  
- "Kino uchun 50k sarfladim" → intent: "xarajat", action: "qoshish"
- "Qarzlarim haqida" → intent: "qarz", action: "korish"
- "Ertaga soat 10 da uchrashuv bor" → intent: "eslatma", action: "yaratish"
"""

    try:
        response = flash_model.generate_content(prompt)
        text_response = response.text.strip()
        # JSON ni tozalash
        if "```json" in text_response:
            text_response = text_response.split("```json")[1].split("```")[0]
        elif "```" in text_response:
            text_response = text_response.split("```")[1].split("```")[0]
        return json.loads(text_response.strip())
    except Exception as e:
        return {
            "intent": "savol",
            "action": "boshqa",
            "data": {},
            "murakkablik": "oddiy"
        }


async def generate_response(user_message: str, context: str = "", use_pro: bool = False) -> str:
    """Foydalanuvchiga javob generatsiya qilish"""
    model = pro_model if use_pro else flash_model

    full_prompt = f"""{SYSTEM_PROMPT}

Hozirgi vaqt: {datetime.now().strftime('%Y-%m-%d %H:%M')}

{f"Ma'lumot konteksti:{context}" if context else ""}

Foydalanuvchi: {user_message}

Yordamchi:"""

    try:
        response = model.generate_content(full_prompt)
        return response.text.strip()
    except Exception as e:
        return f"❌ Xatolik yuz berdi: {str(e)}\n\nIltimos qayta urinib ko'ring."


async def generate_daily_plan(tasks_input: str) -> str:
    """Kunlik reja yaratish"""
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
        response = pro_model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"❌ Reja yaratishda xatolik: {str(e)}"


async def generate_debt_analysis(debts: list) -> str:
    """Qarzlar tahlili"""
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
1. Umumiy hisobni ko'rsat (men berganlar va men olganlar)
2. Eng katta qarzni ajratib ko'rsat
3. Muddati yaqin qarzlar bo'lsa ogohlantir
4. Umumiy moliyaviy holat haqida qisqa tavsiya ber

O'zbek tilida, chiroyli formatda javob ber."""

    try:
        response = flash_model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"❌ Tahlil qilishda xatolik: {str(e)}"


async def generate_morning_brief(plans: list, debts: list, user_name: str = "Do'stim") -> str:
    """Ertalabki brief generatsiya"""
    today = datetime.now().strftime("%d-%m-%Y, %A")

    plans_text = "\n".join([p.get('tasks', '') for p in plans]) if plans else "Bugungi reja yo'q"
    urgent_debts = [d for d in debts if d.get('due_date')]

    prompt = f"""{SYSTEM_PROMPT}

Ertalabki brief yaratish uchun ma'lumotlar:
- Sana: {today}
- Bugungi rejalar: {plans_text}
- Muddatli qarzlar: {len(urgent_debts)} ta

Quyidagilarni o'z ichiga olgan ertalabki xabar yoz:
1. Salomlashish va kun tilagi
2. Bugungi muhim vazifalar (borsa)
3. Muddatli qarzlar eslatmasi (borsa)
4. Kun uchun motivatsion so'z

Qisqa, energik va ijobiy ohangda yoz. O'zbek tilida."""

    try:
        response = flash_model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"🌅 Xayrli tong, {user_name}!\n\nBugun ham samarali kun bo'lsin! 💪"


async def generate_evening_report(plans: list, expenses: list) -> str:
    """Kechki hisobot generatsiya"""
    prompt = f"""{SYSTEM_PROMPT}

Kechki hisobot uchun:
- Bugungi reja: {len(plans)} ta vazifa
- Bugungi xarajatlar: {len(expenses)} ta

Qisqa kechki yakunlovchi xabar yoz:
1. Bugunni baholash
2. Ertangi kun uchun eslatma
3. Dam olish tilagi

O'zbek tilida, iliq ohangda."""

    try:
        response = flash_model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return "🌙 Xayrli kech! Bugungi kun uchun rahmat. Ertaga yangi imkoniyatlar kutmoqda! 😊"


async def process_voice_to_text(audio_path: str) -> str:
    """
    Audio faylni matnga o'girish - Whisper ishlatiladi
    """
    try:
        import whisper
        model = whisper.load_model("base")
        result = model.transcribe(audio_path, language="uz")
        return result["text"].strip()
    except ImportError:
        # Whisper o'rnatilmagan bo'lsa Gemini ishlatiladi
        try:
            with open(audio_path, "rb") as f:
                audio_data = f.read()
            myfile = genai.upload_file(audio_path)
            response = flash_model.generate_content([
                "Bu audio faylni o'zbek tiliga transkripsiya qil. Faqat transkripsiya matni.",
                myfile
            ])
            return response.text.strip()
        except Exception as e:
            return f"Audio o'qishda xatolik: {str(e)}"
    except Exception as e:
        return f"Audio qayta ishlashda xatolik: {str(e)}"


def should_use_external_ai(intent_data: dict) -> tuple:
    """
    Tashqi AI ga yo'naltirish kerakmi?
    Returns: (should_redirect, message)
    """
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
