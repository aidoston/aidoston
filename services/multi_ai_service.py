"""
Multi-AI Service: Gemini limit tugaganda Groq + DeepSeek ishga tushadi
Javoblar bir-biriga tekshiriladi va eng yaxshisi qaytariladi
"""

import aiohttp
import asyncio
import os
import json

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")

SYSTEM_UZ = (
    "Siz yordamchi AI siz. Har doim o'zbek tilida, qisqa va aniq javob bering. "
    "Do'stona ohangda gapiring."
)


async def ask_groq(question: str) -> str | None:
    if not GROQ_API_KEY:
        return None
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.1-8b-instant",
                    "messages": [
                        {"role": "system", "content": SYSTEM_UZ},
                        {"role": "user", "content": question}
                    ],
                    "max_tokens": 1024,
                    "temperature": 0.7
                },
                timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data["choices"][0]["message"]["content"].strip()
    except Exception:
        pass
    return None


async def ask_deepseek(question: str) -> str | None:
    if not DEEPSEEK_API_KEY:
        return None
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://api.deepseek.com/chat/completions",
                headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "deepseek-chat",
                    "messages": [
                        {"role": "system", "content": SYSTEM_UZ},
                        {"role": "user", "content": question}
                    ],
                    "max_tokens": 1024,
                    "temperature": 0.7
                },
                timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data["choices"][0]["message"]["content"].strip()
    except Exception:
        pass
    return None


async def cross_check_and_merge(question: str, answers: list[tuple[str, str]]) -> str:
    """
    Bir nechta AI javoblarini taqqoslab eng yaxshisini tanlaydi.
    answers: [("Groq", "javob..."), ("DeepSeek", "javob...")] kabi
    """
    if not answers:
        return "❌ Hech qaysi AI javob bera olmadi."

    if len(answers) == 1:
        ai_name, ans = answers[0]
        return f"🤖 {ai_name} javobi:\n\n{ans}"

    # Ikkita yoki undan ko'p javob bo'lsa - Gemini bilan taqqoslaymiz
    # Yoki oddiy: eng uzun va to'liq javobni tanlaymiz
    # Avval Gemini bilan merge qilishga urinib ko'ramiz
    try:
        from services.ai_service import _rate_limited_generate, flash_model
        answers_text = "\n\n".join([f"[{name}]: {ans}" for name, ans in answers])
        merge_prompt = (
            f"Quyida bir savolga turli AI larning javoblari berilgan.\n"
            f"Savol: {question}\n\n"
            f"{answers_text}\n\n"
            f"Bu javoblarni tahlil qil:\n"
            f"1. Umumiy to'g'ri fikrlarni birlashtir\n"
            f"2. Noto'g'ri yoki ziddiyatli qismlarni olib tashla\n"
            f"3. Faqat O'zbek tilida, bitta aniq va to'liq javob ber\n"
            f"Qo'shimcha tushuntirma yozma, faqat yakuniy javob."
        )
        merged = await _rate_limited_generate(flash_model, merge_prompt)
        ai_names = " + ".join([name for name, _ in answers])
        return f"🤖 {ai_names} → tekshirildi:\n\n{merged}"
    except Exception:
        # Gemini ham ishlamasa, eng uzun javobni qaytaramiz
        best_name, best_ans = max(answers, key=lambda x: len(x[1]))
        return f"🤖 {best_name} javobi:\n\n{best_ans}"


async def get_fallback_response(question: str) -> str:
    """
    Gemini 429 berganda ishga tushadi.
    Groq va DeepSeek dan parallel javob oladi, tekshirib qaytaradi.
    """
    available_ais = []
    if GROQ_API_KEY:
        available_ais.append(("Groq", ask_groq))
    if DEEPSEEK_API_KEY:
        available_ais.append(("DeepSeek", ask_deepseek))

    if not available_ais:
        return (
            "⏳ Gemini API kunlik limiti tugadi.\n\n"
            "Ertaga soat 05:00 dan (Toshkent) qayta ishlaydi.\n\n"
            "💡 Tezroq ishlashi uchun Railway Variables ga qo'shing:\n"
            "• GROQ_API_KEY — bepul: console.groq.com\n"
            "• DEEPSEEK_API_KEY — bepul: platform.deepseek.com"
        )

    # Barcha AI lardan parallel javob olish
    tasks = [(name, fn(question)) for name, fn in available_ais]
    results = await asyncio.gather(*[coro for _, coro in tasks], return_exceptions=True)

    answers = []
    for i, result in enumerate(results):
        ai_name = available_ais[i][0]
        if isinstance(result, str) and result:
            answers.append((ai_name, result))

    if not answers:
        return (
            "⏳ Barcha AI lar hozir band.\n\n"
            "Bir oz kutib qayta urinib ko'ring."
        )

    return await cross_check_and_merge(question, answers)
