"""
Multi-AI Service — API key siz, bepul, cheksiz
pollinations.ai ishlatadi (hech qanday ro'yxat shart emas)
Javobni avtomatik 1-2 marta yaxshilatadi
"""

import aiohttp
import asyncio

SYSTEM_UZ = (
    "Siz yordam beruvchi AI siz. "
    "FAQAT o'zbek tilida javob bering. "
    "Aniq, to'liq va foydali bo'ling."
)

POLLINATIONS_URL = "https://text.pollinations.ai/"


async def _ask_pollinations(messages: list, model: str = "openai") -> str | None:
    """pollinations.ai ga so'rov yuborish — API key shart emas"""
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


async def _improve_answer(question: str, draft: str, attempt: int) -> str:
    """
    Javobni yaxshilash — 'to'liqroq va aniqroq qil' deb qayta so'raydi
    attempt: 1 yoki 2
    """
    improve_instructions = [
        "Bu javobni YANADA TO'LIQROQ va ANIQROQ qilib qayta yoz. Muhim tafsilotlarni qo'sh.",
        "Endi bu javobni YANADA SODDA va TUSHUNARLI qilib yoz. Keraksiz qismlarni olib tashla, eng muhimini qoldir."
    ]

    messages = [
        {"role": "system", "content": SYSTEM_UZ},
        {"role": "user", "content": question},
        {"role": "assistant", "content": draft},
        {"role": "user", "content": improve_instructions[attempt - 1]}
    ]

    improved = await _ask_pollinations(messages)
    return improved if improved else draft


async def get_fallback_response(question: str) -> str:
    """
    Gemini 429 bo'lganda ishga tushadi:
    1. pollinations.ai dan javob oladi
    2. Avtomatik 2 marta yaxshilaydi
    3. Yakuniy javobni qaytaradi
    """
    # 1-bosqich: dastlabki javob
    messages = [
        {"role": "system", "content": SYSTEM_UZ},
        {"role": "user", "content": question}
    ]

    draft = await _ask_pollinations(messages)

    if not draft:
        # Boshqa model bilan urinib ko'rish
        draft = await _ask_pollinations(messages, model="mistral")

    if not draft:
        return (
            "⏳ AI servislar hozir band.\n\n"
            "Bir oz kutib qayta urinib ko'ring."
        )

    # 2-bosqich: 1-yaxshilash (to'liqroq)
    improved1 = await _improve_answer(question, draft, attempt=1)

    # 3-bosqich: 2-yaxshilash (soddalashtirish)
    improved2 = await _improve_answer(question, improved1, attempt=2)

    return f"🤖 AI javobi:\n\n{improved2}"
