from datetime import date, datetime, timedelta
from database import get_connection


def parse_date(date_str: str | None) -> date:
    """Convert 'YYYY-MM-DD' to a date object, defaulting to today."""
    if not date_str:
        return date.today()
    return datetime.strptime(date_str, "%Y-%m-%d").date()


def get_week_bounds(target_date: date) -> tuple[date, date]:
    """Return (Monday, Sunday) for the week containing target_date."""
    monday = target_date - timedelta(days=target_date.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def get_or_create_week(target_date: date) -> dict:
    """Fetch the week record for target_date, creating it if needed."""
    monday, sunday = get_week_bounds(target_date)
    start_str = monday.isoformat()
    end_str = sunday.isoformat()

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM weeks WHERE start_date = ?", (start_str,)
        ).fetchone()

        if row is None:
            cursor = conn.execute(
                """
                INSERT INTO weeks (start_date, end_date, withdrawal_amount, days_out)
                VALUES (?, ?, 0.0, 7)
                """,
                (start_str, end_str),
            )
            row = conn.execute(
                "SELECT * FROM weeks WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()

        return dict(row)


def get_standby_summary() -> dict:
    """Calculate current Standby / Account balance and list recent transactions."""
    with get_connection() as conn:
        tx_rows = conn.execute(
            "SELECT * FROM standby_transactions ORDER BY date DESC, id DESC"
        ).fetchall()
        tx_total = sum(r["amount"] for r in tx_rows)

        standby_extras = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM extra_expenses WHERE paid_from = 'standby'"
        ).fetchone()["total"]

    balance = round(tx_total - standby_extras, 2)
    return {
        "balance": balance,
        "transactions": [dict(r) for r in tx_rows],
    }


def get_week_summary(date_str: str | None = None) -> dict:
    """Return full daily breakdown and summary metrics for a Mon-Sun week."""
    target = parse_date(date_str)
    week = get_or_create_week(target)
    monday = parse_date(week["start_date"])
    sunday = parse_date(week["end_date"])
    today = date.today()

    days_out = max(int(week["days_out"]), 1)
    withdrawal = float(week["withdrawal_amount"])
    base_daily_target = round(withdrawal / days_out, 2)

    with get_connection() as conn:
        daily_rows = conn.execute(
            "SELECT * FROM daily_expenses WHERE week_id = ?", (week["id"],)
        ).fetchall()
        extra_rows = conn.execute(
            "SELECT * FROM extra_expenses WHERE week_id = ? ORDER BY date, id",
            (week["id"],),
        ).fetchall()

    daily_map = {r["date"]: dict(r) for r in daily_rows}
    extras_by_date: dict[str, list[dict]] = {}
    for e in extra_rows:
        extras_by_date.setdefault(e["date"], []).append(dict(e))

    days = []
    total_routine = 0.0
    total_extra_weekly = 0.0
    total_extra_standby = 0.0
    total_dedicated_savings = 0.0
    today_spent = 0.0

    for offset in range(7):
        current_day = monday + timedelta(days=offset)
        day_str = current_day.isoformat()
        rec = daily_map.get(day_str, {})
        day_extras = extras_by_date.get(day_str, [])

        breakfast = float(rec.get("breakfast", 0.0))
        lunch = float(rec.get("lunch", 0.0))
        dinner = float(rec.get("dinner", 0.0))
        transport = float(rec.get("transport", 0.0))
        savings = float(rec.get("savings", 0.0))

        routine_total = round(breakfast + lunch + dinner + transport, 2)
        extra_weekly = round(
            sum(e["amount"] for e in day_extras if e["paid_from"] == "weekly"), 2
        )
        extra_standby = round(
            sum(e["amount"] for e in day_extras if e["paid_from"] == "standby"), 2
        )
        day_spent = round(routine_total + extra_weekly, 2)

        has_activity = day_spent > 0 or savings > 0 or current_day <= today
        daily_saving = round(base_daily_target - day_spent, 2) if has_activity else None

        total_routine += routine_total
        total_extra_weekly += extra_weekly
        total_extra_standby += extra_standby
        total_dedicated_savings += savings

        if current_day == today:
            today_spent = day_spent

        days.append(
            {
                "date": day_str,
                "day_name": current_day.strftime("%A"),
                "short_date": current_day.strftime("%b %d"),
                "is_today": current_day == today,
                "breakfast": breakfast,
                "lunch": lunch,
                "dinner": dinner,
                "transport": transport,
                "savings": savings,
                "routine_total": routine_total,
                "extra_weekly": extra_weekly,
                "extra_standby": extra_standby,
                "total_spent": day_spent,
                "daily_saving": daily_saving,
                "extras": day_extras,
            }
        )

    total_spent = round(total_routine + total_extra_weekly, 2)
    cash_balance = round(withdrawal - total_spent - total_dedicated_savings, 2)
    end_of_week_savings = round(withdrawal - total_spent, 2)

    # Dynamic Safe Spend for Today
    if monday <= today <= sunday:
        days_left_including_today = (sunday - today).days + 1
        available_start_of_today = cash_balance + today_spent
        safe_spend_today = round(
            max(0.0, available_start_of_today / days_left_including_today), 2
        )
        remaining_today = round(safe_spend_today - today_spent, 2)
    elif today < monday:
        days_left_including_today = days_out
        safe_spend_today = base_daily_target
        remaining_today = base_daily_target
    else:
        days_left_including_today = 0
        safe_spend_today = 0.0
        remaining_today = 0.0

    return {
        "week": week,
        "days": days,
        "summary": {
            "withdrawal": round(withdrawal, 2),
            "days_out": days_out,
            "base_daily_target": base_daily_target,
            "safe_spend_today": safe_spend_today,
            "remaining_today": remaining_today,
            "days_left": days_left_including_today,
            "total_routine": round(total_routine, 2),
            "total_extra_weekly": round(total_extra_weekly, 2),
            "total_extra_standby": round(total_extra_standby, 2),
            "total_spent": total_spent,
            "total_dedicated_savings": round(total_dedicated_savings, 2),
            "cash_balance": cash_balance,
            "end_of_week_savings": end_of_week_savings,
        },
        "standby": get_standby_summary(),
    }


def get_month_summary(month_str: str | None = None) -> dict:
    """Return monthly totals and week-by-week breakdown for 'YYYY-MM'."""
    if not month_str:
        month_str = date.today().strftime("%Y-%m")

    with get_connection() as conn:
        weeks = conn.execute(
            "SELECT * FROM weeks WHERE start_date LIKE ? ORDER BY start_date ASC",
            (f"{month_str}-%",),
        ).fetchall()

    weekly_breakdown = []
    totals = {
        "withdrawal": 0.0,
        "routine": 0.0,
        "extra_weekly": 0.0,
        "extra_standby": 0.0,
        "total_spent": 0.0,
        "total_saved": 0.0,
    }

    for w in weeks:
        data = get_week_summary(w["start_date"])
        s = data["summary"]
        weekly_breakdown.append(
            {
                "week_id": w["id"],
                "start_date": w["start_date"],
                "end_date": w["end_date"],
                "withdrawal": s["withdrawal"],
                "routine": s["total_routine"],
                "extra_weekly": s["total_extra_weekly"],
                "total_spent": s["total_spent"],
                "saved": s["end_of_week_savings"],
            }
        )
        totals["withdrawal"] += s["withdrawal"]
        totals["routine"] += s["total_routine"]
        totals["extra_weekly"] += s["total_extra_weekly"]
        totals["extra_standby"] += s["total_extra_standby"]
        totals["total_spent"] += s["total_spent"]
        totals["total_saved"] += s["end_of_week_savings"]

    totals = {k: round(v, 2) for k, v in totals.items()}

    return {
        "month": month_str,
        "totals": totals,
        "weeks": weekly_breakdown,
    }