"""
Multi-AI Service:
- pollinations.ai (API key siz, bepul, cheksiz)
- Avtomatik javob yaxshilash
- "To'liqroq", "aniqroq" desa → yaxshilangan javob
- Limit tugasa → guruh AI botlarini mention
"""

import aiohttp
import asyncio
import os

SYSTEM_UZ = (
    "Siz yordam beruvchi AI siz. "
    "FAQAT o'zbek tilida javob bering. "
    "Aniq, to'liq va foydali bo'ling."
)

POLLINATIONS_URL = "https://text.pollinations.ai/"

# Railway Variables: GROUP_AI_BOTS=@ChatGPTBot,@GeminiBot
GROUP_AI_BOTS = os.getenv("GROUP_AI_BOTS", "@ChatGPTBot,@GeminiBot")

# Yaxshilash so'zlari
IMPROVE_KEYWORDS = [
    "to'liqroq", "toliqroq", "aniqroq", "batafsil", "yaxshiroq",
    "kengroq", "ko'proq", "kobroq", "tushunmadim", "yana bir bor",
    "boshqacha", "oddiyroq", "misollar", "misol ber", "davom et",
    "kengaytir", "tushuntir", "qanday", "yana",
]

# Qiyin masala belgilari
HARD_KEYWORDS = [
    "kod yaz", "dastur", "algorithm", "matematik", "integral",
    "fizika", "kimyo", "formula", "hisobla", "python", "java",
    "sql", "tarjima", "analiz", "tahlil",
]


def is_improve_request(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in IMPROVE_KEYWORDS)


def is_hard_question(text: str) -> bool:
    t = text.lower()
    return any(kw in t for kw in HARD_KEYWORDS)


def get_group_bots_mention(question: str) -> str | None:
    """Guruh AI botlarini mention qiluvchi xabar"""
    bots = [b.strip() for b in GROUP_AI_BOTS.split(",") if b.strip()]
    if not bots:
        return None
    return " ".join(bots) + "\n\n" + question


async def _ask_pollinations(messages: list, model: str = "openai") -> str | None:
    """pollinations.ai — API key shart emas, bepul, cheksiz"""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                POLLINATIONS_URL,
                json={"messages": messages, "model": model, "seed": 42, "private": True},
                timeout=aiohttp.ClientTimeout(total=60),
                headers={"Content-Type": "application/json"}
            ) as resp:
                if resp.status == 200:
                    text = await resp.text()
                    return text.strip() if text.strip() else None
    except Exception:
        pass
    return None


async def _pollinations_improve(question: str, draft: str, instruction: str) -> str:
    """Pollinations bilan javobni yaxshilash"""
    messages = [
        {"role": "system", "content": SYSTEM_UZ},
        {"role": "user", "content": question},
        {"role": "assistant", "content": draft},
        {"role": "user", "content": instruction}
    ]
    improved = await _ask_pollinations(messages)
    return improved if improved else draft


async def improve_response(original_question: str, previous_answer: str, user_request: str) -> str:
    """
    Foydalanuvchi "to'liqroq", "aniqroq" deganda — javobni yaxshilash.
    1. Avval Gemini bilan urinadi
    2. Gemini band bo'lsa → pollinations bilan
    3. 2 bosqichda yaxshilaydi
    """
    req_lower = user_request.lower()

    if any(w in req_lower for w in ["oddiyroq", "tushunmadim", "oson", "sodda"]):
        instruction1 = "Bu javobni yanada SODDA va TUSHUNARLI qilib qayta yoz. Misollar qo'sh."
        instruction2 = "Juda oddiy so'zlar bilan qisqacha tushuntir."
    elif any(w in req_lower for w in ["batafsil", "to'liqroq", "toliqroq", "ko'proq", "kengaytir"]):
        instruction1 = "Bu javobni ANCHA TO'LIQROQ va BATAFSIL qilib qayta yoz. Muhim tafsilotlarni qo'sh."
        instruction2 = "Yana to'liqroq qil. Misollar va izohlar qo'sh."
    elif any(w in req_lower for w in ["aniqroq", "tushuntir", "aniq"]):
        instruction1 = "Bu javobni ANIQLASHTIR. Noaniqliklarni yo'q qil."
        instruction2 = "Eng muhim nuqtalarni ajratib ko'rsat."
    elif any(w in req_lower for w in ["misollar", "misol ber"]):
        instruction1 = "Bu javobga amaliy MISOLLAR qo'sh."
        instruction2 = "Yana ko'proq misollar qo'sh, har birini tushuntir."
    elif any(w in req_lower for w in ["boshqacha", "boshqa usul"]):
        instruction1 = "BOSHQACHA yondashuv bilan qayta javob ber."
        instruction2 = "Birinchi javobdan farqli, yangi nuqtai nazardan yoz."
    else:
        instruction1 = "Bu javobni YAXSHILA: to'liqroq va aniqroq qil."
        instruction2 = "Yana bir marta tekshir va eng yaxshi variantni ber."

    # Avval Gemini bilan urinish
    try:
        from services.ai_service import _rate_limited_generate, pro_model
        prompt = (
            f"Savol: {original_question}\n\n"
            f"Oldingi javob:\n{previous_answer}\n\n"
            f"Vazifa: {instruction1}\n\n"
            f"Faqat yaxshilangan javobni ber, boshqa izoh yozma. O'zbek tilida."
        )
        improved1 = await _rate_limited_generate(pro_model, prompt)

        prompt2 = (
            f"Savol: {original_question}\n\n"
            f"Javob:\n{improved1}\n\n"
            f"Vazifa: {instruction2}\n\n"
            f"Faqat yakuniy javobni ber. O'zbek tilida."
        )
        improved2 = await _rate_limited_generate(pro_model, prompt2)
        return improved2

    except Exception:
        pass

    # Gemini band → pollinations bilan
    draft = await _pollinations_improve(original_question, previous_answer, instruction1)
    final = await _pollinations_improve(original_question, draft, instruction2)
    return final


async def get_fallback_response(question: str) -> str:
    """
    Gemini 429 bo'lganda:
    1. pollinations.ai dan javob oladi
    2. Avtomatik 2 marta yaxshilaydi
    """
    messages = [
        {"role": "system", "content": SYSTEM_UZ},
        {"role": "user", "content": question}
    ]

    # 1-bosqich: dastlabki javob
    draft = await _ask_pollinations(messages)
    if not draft:
        draft = await _ask_pollinations(messages, model="mistral")

    if not draft:
        return (
            "⏳ AI servislar hozir band.\n\n"
            "Bir oz kutib qayta urinib ko'ring."
        )

    # 2-bosqich: to'liqroq qil
    improved1 = await _pollinations_improve(
        question, draft,
        "Bu javobni YANADA TO'LIQROQ va ANIQROQ qilib qayta yoz. Muhim tafsilotlarni qo'sh."
    )

    # 3-bosqich: soddalashtir
    improved2 = await _pollinations_improve(
        question, improved1,
        "Endi bu javobni YANADA SODDA va TUSHUNARLI qilib yoz. Eng muhimini qoldir."
    )

    return f"🤖 AI javobi:\n\n{improved2}"
