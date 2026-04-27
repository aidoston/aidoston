"""
Database - PostgreSQL (Railway)
aiosqlite o'rniga asyncpg ishlatiladi
"""

import asyncpg
import os
from datetime import datetime, timedelta
from typing import List, Dict

_pool = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        database_url = os.getenv("DATABASE_URL")
        if not database_url:
            raise ValueError("❌ DATABASE_URL o'rnatilmagan! Railway PostgreSQL ni ulang.")
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        _pool = await asyncpg.create_pool(database_url, min_size=1, max_size=10)
    return _pool


async def init_db():
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS debts (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                person_name TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'UZS',
                debt_type TEXT NOT NULL,
                description TEXT,
                due_date TEXT,
                is_paid INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW(),
                paid_at TIMESTAMP
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS plans (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                plan_date TEXT NOT NULL,
                tasks TEXT NOT NULL,
                priority TEXT DEFAULT 'normal',
                is_completed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'UZS',
                category TEXT,
                description TEXT,
                expense_date TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS incomes (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'UZS',
                source TEXT,
                description TEXT,
                income_date TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS reminders (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                message TEXT NOT NULL,
                remind_at TEXT NOT NULL,
                is_sent INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS important_dates (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                title TEXT NOT NULL,
                event_date TEXT NOT NULL,
                repeat_yearly INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS goals (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                title TEXT NOT NULL,
                category TEXT DEFAULT 'umumiy',
                target_date TEXT,
                progress INTEGER DEFAULT 0,
                is_done INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT NOW()
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id SERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT DEFAULT 'UZS',
                month TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT NOW(),
                UNIQUE(user_id, month)
            )
        """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS streaks (
                user_id BIGINT PRIMARY KEY,
                current_streak INTEGER DEFAULT 1,
                last_active TEXT,
                longest_streak INTEGER DEFAULT 1
            )
        """)
    print("✅ Database (PostgreSQL) tayyor!")


# ==================== QARZ ====================

async def add_debt(user_id, person_name, amount, currency, debt_type, description="", due_date=None):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("""
            INSERT INTO debts (user_id, person_name, amount, currency, debt_type, description, due_date)
            VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id
        """, user_id, person_name, amount, currency, debt_type, description, due_date)
        return row["id"]

async def get_all_debts(user_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM debts WHERE user_id=$1 AND is_paid=0 ORDER BY created_at DESC", user_id)
        return [dict(r) for r in rows]

async def mark_debt_paid(debt_id, user_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        res = await conn.execute("UPDATE debts SET is_paid=1, paid_at=NOW() WHERE id=$1 AND user_id=$2", debt_id, user_id)
        return res.split()[-1] != "0"

async def get_debt_summary(user_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        gave = await conn.fetch("SELECT SUM(amount), currency FROM debts WHERE user_id=$1 AND debt_type='men_berdim' AND is_paid=0 GROUP BY currency", user_id)
        took = await conn.fetch("SELECT SUM(amount), currency FROM debts WHERE user_id=$1 AND debt_type='men_oldim' AND is_paid=0 GROUP BY currency", user_id)
        return {"men_berdim": [dict(r) for r in gave], "men_oldim": [dict(r) for r in took]}

async def get_upcoming_debts(user_id, days=3):
    deadline = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    today = datetime.now().strftime("%Y-%m-%d")
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM debts WHERE user_id=$1 AND is_paid=0 AND due_date IS NOT NULL AND due_date BETWEEN $2 AND $3 ORDER BY due_date ASC", user_id, today, deadline)
        return [dict(r) for r in rows]


# ==================== REJA ====================

async def add_plan(user_id, plan_date, tasks, priority="normal"):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("INSERT INTO plans (user_id, plan_date, tasks, priority) VALUES ($1,$2,$3,$4) RETURNING id", user_id, plan_date, tasks, priority)
        return row["id"]

async def get_today_plans(user_id):
    today = datetime.now().strftime("%Y-%m-%d")
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM plans WHERE user_id=$1 AND plan_date=$2 ORDER BY created_at DESC", user_id, today)
        return [dict(r) for r in rows]


# ==================== XARAJAT ====================

async def add_expense(user_id, amount, currency, category, description=""):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("INSERT INTO expenses (user_id, amount, currency, category, description) VALUES ($1,$2,$3,$4,$5) RETURNING id", user_id, amount, currency, category, description)
        return row["id"]

async def add_income(user_id, amount, currency, source, description=""):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("INSERT INTO incomes (user_id, amount, currency, source, description) VALUES ($1,$2,$3,$4,$5) RETURNING id", user_id, amount, currency, source, description)
        return row["id"]

async def get_monthly_summary(user_id, year, month):
    month_str = f"{year}-{month:02d}"
    pool = await get_pool()
    async with pool.acquire() as conn:
        expenses = await conn.fetch("SELECT SUM(amount), currency FROM expenses WHERE user_id=$1 AND TO_CHAR(expense_date,'YYYY-MM')=$2 GROUP BY currency", user_id, month_str)
        incomes = await conn.fetch("SELECT SUM(amount), currency FROM incomes WHERE user_id=$1 AND TO_CHAR(income_date,'YYYY-MM')=$2 GROUP BY currency", user_id, month_str)
        by_cat = await conn.fetch("SELECT category, SUM(amount) FROM expenses WHERE user_id=$1 AND TO_CHAR(expense_date,'YYYY-MM')=$2 GROUP BY category ORDER BY SUM(amount) DESC", user_id, month_str)
        return {"expenses": [dict(r) for r in expenses], "incomes": [dict(r) for r in incomes], "by_category": [dict(r) for r in by_cat]}

async def get_expenses_by_category_month(user_id, month=None):
    if not month:
        month = datetime.now().strftime("%Y-%m")
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT category, SUM(amount) as total, currency, COUNT(*) as count FROM expenses WHERE user_id=$1 AND TO_CHAR(expense_date,'YYYY-MM')=$2 GROUP BY category, currency ORDER BY total DESC", user_id, month)
        return [dict(r) for r in rows]


# ==================== ESLATMA ====================

async def add_reminder(user_id, message, remind_at):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("INSERT INTO reminders (user_id, message, remind_at) VALUES ($1,$2,$3) RETURNING id", user_id, message, remind_at)
        return row["id"]

async def get_pending_reminders():
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM reminders WHERE is_sent=0 AND remind_at<=$1", now)
        return [dict(r) for r in rows]

async def mark_reminder_sent(reminder_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE reminders SET is_sent=1 WHERE id=$1", reminder_id)


# ==================== MAQSADLAR ====================

async def add_goal(user_id, title, target_date, category="umumiy"):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("INSERT INTO goals (user_id, title, category, target_date) VALUES ($1,$2,$3,$4) RETURNING id", user_id, title, category, target_date)
        return row["id"]

async def get_active_goals(user_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT * FROM goals WHERE user_id=$1 AND is_done=0 ORDER BY target_date ASC", user_id)
        return [dict(r) for r in rows]

async def update_goal_progress(goal_id, user_id, progress):
    is_done = 1 if progress >= 100 else 0
    pool = await get_pool()
    async with pool.acquire() as conn:
        res = await conn.execute("UPDATE goals SET progress=$1, is_done=$2 WHERE id=$3 AND user_id=$4", progress, is_done, goal_id, user_id)
        return res.split()[-1] != "0"


# ==================== BYUDJET ====================

async def set_monthly_budget(user_id, amount, currency="UZS", month=None):
    if not month:
        month = datetime.now().strftime("%Y-%m")
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("INSERT INTO budgets (user_id, amount, currency, month) VALUES ($1,$2,$3,$4) ON CONFLICT(user_id,month) DO UPDATE SET amount=EXCLUDED.amount RETURNING id", user_id, amount, currency, month)
        return row["id"]

async def get_monthly_budget(user_id, month=None):
    if not month:
        month = datetime.now().strftime("%Y-%m")
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM budgets WHERE user_id=$1 AND month=$2", user_id, month)
        return dict(row) if row else {}


# ==================== STREAK ====================

async def update_streak(user_id):
    today = datetime.now().strftime("%Y-%m-%d")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM streaks WHERE user_id=$1", user_id)
        if not row:
            await conn.execute("INSERT INTO streaks (user_id, current_streak, last_active, longest_streak) VALUES ($1,1,$2,1)", user_id, today)
            return 1
        row = dict(row)
        if row["last_active"] == today:
            return row["current_streak"]
        elif row["last_active"] == yesterday:
            new_streak = row["current_streak"] + 1
            longest = max(new_streak, row["longest_streak"])
        else:
            new_streak = 1
            longest = row["longest_streak"]
        await conn.execute("UPDATE streaks SET current_streak=$1, last_active=$2, longest_streak=$3 WHERE user_id=$4", new_streak, today, longest, user_id)
        return new_streak

async def get_streak(user_id):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM streaks WHERE user_id=$1", user_id)
        return dict(row) if row else {"current_streak": 0, "longest_streak": 0}
