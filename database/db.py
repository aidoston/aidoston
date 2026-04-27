"""
Database - barcha ma'lumotlarni saqlash
SQLite ishlatiladi, Railway da ham ishlaydi
"""

import aiosqlite
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

DB_PATH = os.getenv("DB_PATH", "bot_data.db")


async def init_db():
    """Barcha jadvallarni yaratish"""
    async with aiosqlite.connect(DB_PATH) as db:
        # Qarzlar jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS debts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                person_name TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'UZS',
                debt_type TEXT NOT NULL,  -- 'men_berdim' yoki 'men_oldim'
                description TEXT,
                due_date TEXT,
                is_paid INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                paid_at TEXT
            )
        """)

        # Kunlik rejalar jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                plan_date TEXT NOT NULL,
                tasks TEXT NOT NULL,  -- JSON format
                priority TEXT DEFAULT 'normal',
                is_completed INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Xarajatlar jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'UZS',
                category TEXT,
                description TEXT,
                expense_date TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Daromadlar jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS incomes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'UZS',
                source TEXT,
                description TEXT,
                income_date TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Eslatmalar jadvali
        await db.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                remind_at TEXT NOT NULL,
                is_sent INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Muhim sanalar
        await db.execute("""
            CREATE TABLE IF NOT EXISTS important_dates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                event_date TEXT NOT NULL,
                repeat_yearly INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.commit()
    print("✅ Database tayyor!")


# ==================== QARZ FUNKSIYALARI ====================

async def add_debt(user_id: int, person_name: str, amount: float,
                   currency: str, debt_type: str, description: str = "",
                   due_date: str = None) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO debts (user_id, person_name, amount, currency, debt_type, description, due_date)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, person_name, amount, currency, debt_type, description, due_date))
        await db.commit()
        return cursor.lastrowid


async def get_all_debts(user_id: int) -> List[Dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT * FROM debts WHERE user_id = ? AND is_paid = 0
            ORDER BY created_at DESC
        """, (user_id,))
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def mark_debt_paid(debt_id: int, user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            UPDATE debts SET is_paid = 1, paid_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
        """, (debt_id, user_id))
        await db.commit()
        return cursor.rowcount > 0


async def get_debt_summary(user_id: int) -> Dict:
    """Qarzlar umumiy hisobi"""
    async with aiosqlite.connect(DB_PATH) as db:
        # Men berdim (menga qarzdorlar)
        cursor = await db.execute("""
            SELECT SUM(amount), currency FROM debts
            WHERE user_id = ? AND debt_type = 'men_berdim' AND is_paid = 0
            GROUP BY currency
        """, (user_id,))
        gave = await cursor.fetchall()

        # Men oldim (men qarzman)
        cursor = await db.execute("""
            SELECT SUM(amount), currency FROM debts
            WHERE user_id = ? AND debt_type = 'men_oldim' AND is_paid = 0
            GROUP BY currency
        """, (user_id,))
        took = await cursor.fetchall()

        return {"men_berdim": gave, "men_oldim": took}


# ==================== REJA FUNKSIYALARI ====================

async def add_plan(user_id: int, plan_date: str, tasks: str, priority: str = "normal") -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO plans (user_id, plan_date, tasks, priority)
            VALUES (?, ?, ?, ?)
        """, (user_id, plan_date, tasks, priority))
        await db.commit()
        return cursor.lastrowid


async def get_today_plans(user_id: int) -> List[Dict]:
    today = datetime.now().strftime("%Y-%m-%d")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT * FROM plans WHERE user_id = ? AND plan_date = ?
            ORDER BY created_at DESC
        """, (user_id, today))
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


# ==================== XARAJAT FUNKSIYALARI ====================

async def add_expense(user_id: int, amount: float, currency: str,
                      category: str, description: str = "") -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO expenses (user_id, amount, currency, category, description)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, amount, currency, category, description))
        await db.commit()
        return cursor.lastrowid


async def add_income(user_id: int, amount: float, currency: str,
                     source: str, description: str = "") -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO incomes (user_id, amount, currency, source, description)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, amount, currency, source, description))
        await db.commit()
        return cursor.lastrowid


async def get_monthly_summary(user_id: int, year: int, month: int) -> Dict:
    """Oylik moliyaviy hisobot"""
    month_str = f"{year}-{month:02d}"
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            SELECT SUM(amount), currency FROM expenses
            WHERE user_id = ? AND strftime('%Y-%m', expense_date) = ?
            GROUP BY currency
        """, (user_id, month_str))
        expenses = await cursor.fetchall()

        cursor = await db.execute("""
            SELECT SUM(amount), currency FROM incomes
            WHERE user_id = ? AND strftime('%Y-%m', income_date) = ?
            GROUP BY currency
        """, (user_id, month_str))
        incomes = await cursor.fetchall()

        cursor = await db.execute("""
            SELECT category, SUM(amount) FROM expenses
            WHERE user_id = ? AND strftime('%Y-%m', expense_date) = ?
            GROUP BY category ORDER BY SUM(amount) DESC
        """, (user_id, month_str))
        by_category = await cursor.fetchall()

        return {
            "expenses": expenses,
            "incomes": incomes,
            "by_category": by_category
        }


# ==================== ESLATMA FUNKSIYALARI ====================

async def add_reminder(user_id: int, message: str, remind_at: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO reminders (user_id, message, remind_at)
            VALUES (?, ?, ?)
        """, (user_id, message, remind_at))
        await db.commit()
        return cursor.lastrowid


async def get_pending_reminders() -> List[Dict]:
    """Yuborilmagan eslatmalarni olish"""
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT * FROM reminders
            WHERE is_sent = 0 AND remind_at <= ?
        """, (now,))
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def mark_reminder_sent(reminder_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE reminders SET is_sent = 1 WHERE id = ?", (reminder_id,))
        await db.commit()


async def get_upcoming_debts(user_id: int, days: int = 3) -> List[Dict]:
    """Yaqin kunlarda to'lanishi kerak qarzlar"""
    from datetime import timedelta
    deadline = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    today = datetime.now().strftime("%Y-%m-%d")

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("""
            SELECT * FROM debts
            WHERE user_id = ? AND is_paid = 0
            AND due_date IS NOT NULL
            AND due_date BETWEEN ? AND ?
            ORDER BY due_date ASC
        """, (user_id, today, deadline))
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]
