from .db import (
    init_db,
    add_debt, get_all_debts, mark_debt_paid, get_debt_summary, get_upcoming_debts,
    add_plan, get_today_plans,
    add_expense, add_income, get_monthly_summary,
    add_reminder, get_pending_reminders, mark_reminder_sent
)

__all__ = [
    "init_db",
    "add_debt", "get_all_debts", "mark_debt_paid", "get_debt_summary", "get_upcoming_debts",
    "add_plan", "get_today_plans",
    "add_expense", "add_income", "get_monthly_summary",
    "add_reminder", "get_pending_reminders", "mark_reminder_sent"
]
from .db import (
    add_goal, get_active_goals, update_goal_progress,
    set_monthly_budget, get_monthly_budget,
    get_expenses_by_category_month,
    update_streak, get_streak
)
