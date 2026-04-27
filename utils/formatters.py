"""
Matn formatlash yordamchi funksiyalari
"""

from typing import List, Dict


def format_currency(amount: float, currency: str = "UZS") -> str:
    """Pul miqdorini chiroyli formatlash"""
    currency_symbols = {
        "UZS": "so'm",
        "USD": "$",
        "EUR": "€",
        "RUB": "₽",
    }

    if currency == "USD":
        return f"${amount:,.2f}"
    elif currency == "EUR":
        return f"€{amount:,.2f}"
    elif currency == "RUB":
        return f"{amount:,.0f} ₽"
    else:  # UZS
        if amount >= 1_000_000:
            return f"{amount / 1_000_000:.1f} mln so'm"
        elif amount >= 1_000:
            return f"{amount:,.0f} so'm"
        else:
            return f"{amount:.0f} so'm"


def format_debt_list(debts: List[Dict]) -> str:
    """Qarzlar ro'yxatini formatlash"""
    if not debts:
        return "✅ Qarz yo'q!"

    result = []
    for debt in debts:
        emoji = "💸" if debt["debt_type"] == "men_berdim" else "💰"
        direction = "menga qarzdor" if debt["debt_type"] == "men_berdim" else "mendan olgan"

        line = (
            f"{emoji} #{debt['id']} *{debt['person_name']}* — "
            f"{format_currency(debt['amount'], debt['currency'])}\n"
            f"   └ {direction}"
        )

        if debt.get("due_date"):
            line += f" | muddat: {debt['due_date']}"

        result.append(line)

    return "\n\n".join(result)


def format_plan(plan: Dict) -> str:
    """Reja elementini formatlash"""
    priority_emoji = {
        "high": "🔴",
        "normal": "🟡",
        "low": "🟢"
    }
    emoji = priority_emoji.get(plan.get("priority", "normal"), "🟡")
    return f"{emoji} {plan['tasks']}"


def format_summary_text(title: str, items: List[str]) -> str:
    """Umumiy xulosa formatlash"""
    if not items:
        return f"*{title}*\n_Ma'lumot yo'q_"

    text = f"*{title}*\n"
    for item in items:
        text += f"• {item}\n"
    return text


def shorten_text(text: str, max_length: int = 100) -> str:
    """Uzun matnni qisqartirish"""
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."


def parse_amount(text: str) -> float | None:
    """Matndan miqdorni ajratish"""
    import re

    # k/ming/mln kabi qisqartmalarni ishlov berish
    text = text.lower().replace(" ", "")
    text = text.replace(",", "")

    # "500k" → 500000
    k_match = re.search(r'(\d+(?:\.\d+)?)k', text)
    if k_match:
        return float(k_match.group(1)) * 1000

    # "1.5mln" yoki "1.5 million"
    mln_match = re.search(r'(\d+(?:\.\d+)?)\s*m(?:ln|illion|ilion)?', text)
    if mln_match:
        return float(mln_match.group(1)) * 1_000_000

    # Oddiy raqam
    num_match = re.search(r'(\d+(?:\.\d+)?)', text)
    if num_match:
        return float(num_match.group(1))

    return None
