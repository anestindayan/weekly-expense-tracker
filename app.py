import os
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from database import get_connection, init_db
from calculator import (
    get_month_summary,
    get_or_create_week,
    get_standby_summary,
    get_week_summary,
    parse_date,
)

app = Flask(__name__)
init_db()

app.secret_key = os.environ.get("SECRET_KEY", "change-this-to-a-random-secret")
APP_PIN = os.environ.get("APP_PIN", "1234")  # Default for local testing


@app.before_request
def require_pin():
    allowed = {"login", "static"}
    if request.endpoint in allowed or request.path == "/favicon.ico":
        return None
    if not session.get("authenticated"):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Unauthorized"}), 401
        return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        entered_pin = request.form.get("pin", "").strip()
        if entered_pin == APP_PIN:
            session["authenticated"] = True
            return redirect(url_for("index"))
        error = "Incorrect PIN. Try again."
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/week", methods=["GET"])
def api_get_week():
    date_str = request.args.get("date")
    return jsonify(get_week_summary(date_str))


@app.route("/api/week/<int:week_id>", methods=["PUT"])
def api_update_week(week_id):
    data = request.get_json()
    withdrawal = float(data.get("withdrawal_amount", 10000.0))
    days_out = max(1, min(7, int(data.get("days_out", 7))))
    notes = str(data.get("notes", "")).strip()

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE weeks
            SET withdrawal_amount = ?, days_out = ?, notes = ?
            WHERE id = ?
            """,
            (withdrawal, days_out, notes, week_id),
        )
        row = conn.execute(
            "SELECT start_date FROM weeks WHERE id = ?", (week_id,)
        ).fetchone()

    if not row:
        return jsonify({"error": "Week not found"}), 404
    return jsonify(get_week_summary(row["start_date"]))


@app.route("/api/daily", methods=["POST"])
def api_save_daily():
    data = request.get_json()
    target = parse_date(data.get("date"))
    week = get_or_create_week(target)

    breakfast = float(data.get("breakfast") or 0)
    lunch = float(data.get("lunch") or 0)
    dinner = float(data.get("dinner") or 0)
    transport = float(data.get("transport") or 0)
    savings = float(data.get("savings") or 0)

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO daily_expenses (date, week_id, breakfast, lunch, dinner, transport, savings)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                breakfast = excluded.breakfast,
                lunch = excluded.lunch,
                dinner = excluded.dinner,
                transport = excluded.transport,
                savings = excluded.savings
            """,
            (target.isoformat(), week["id"], breakfast, lunch, dinner, transport, savings),
        )

    return jsonify(get_week_summary(target.isoformat()))


@app.route("/api/extra", methods=["POST"])
def api_add_extra():
    data = request.get_json()
    target = parse_date(data.get("date"))
    week = get_or_create_week(target)

    description = str(data.get("description", "")).strip()
    amount = float(data.get("amount") or 0)
    paid_from = data.get("paid_from", "weekly")

    if not description or amount <= 0:
        return jsonify({"error": "Description and positive amount are required"}), 400
    if paid_from not in ("weekly", "standby"):
        return jsonify({"error": "paid_from must be 'weekly' or 'standby'"}), 400

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO extra_expenses (date, week_id, description, amount, paid_from)
            VALUES (?, ?, ?, ?, ?)
            """,
            (target.isoformat(), week["id"], description, amount, paid_from),
        )

    return jsonify(get_week_summary(target.isoformat())), 201


@app.route("/api/extra/<int:extra_id>", methods=["DELETE"])
def api_delete_extra(extra_id):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT date FROM extra_expenses WHERE id = ?", (extra_id,)
        ).fetchone()
        if not row:
            return jsonify({"error": "Item not found"}), 404
        conn.execute("DELETE FROM extra_expenses WHERE id = ?", (extra_id,))

    return jsonify(get_week_summary(row["date"]))


@app.route("/api/standby", methods=["GET", "POST"])
def api_standby():
    if request.method == "GET":
        return jsonify(get_standby_summary())

    data = request.get_json()
    target = parse_date(data.get("date"))
    description = str(data.get("description", "")).strip()
    amount = float(data.get("amount") or 0)

    if not description or amount == 0:
        return jsonify({"error": "Description and non-zero amount required"}), 400

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO standby_transactions (date, description, amount)
            VALUES (?, ?, ?)
            """,
            (target.isoformat(), description, amount),
        )

    return jsonify(get_standby_summary()), 201


@app.route("/api/standby/<int:tx_id>", methods=["DELETE"])
def api_delete_standby(tx_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM standby_transactions WHERE id = ?", (tx_id,))
    return jsonify(get_standby_summary())


@app.route("/api/month", methods=["GET"])
def api_get_month():
    month_str = request.args.get("month")
    return jsonify(get_month_summary(month_str))


@app.route("/api/reset", methods=["POST"])
def api_reset_all():
    with get_connection() as conn:
        conn.executescript(
            """
            DELETE FROM extra_expenses;
            DELETE FROM daily_expenses;
            DELETE FROM weeks;
            DELETE FROM standby_transactions;
            """
        )
    return jsonify({"status": "cleared"})


if __name__ == "__main__":
    app.run(debug=True, port=5000)