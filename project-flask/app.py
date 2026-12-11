import os
import sqlite3
from datetime import datetime, date
from functools import wraps
from collections import defaultdict
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    jsonify,
    flash,
    g,
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "spendpulse-dev-secret-change-in-prod-2026")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "spendpulse.db")

EXPENSE_CATEGORIES = {
    "Food": {"color": "#FF6B6B", "icon": "🍔"},
    "Travel": {"color": "#4ECDC4", "icon": "🚌"},
    "Shopping": {"color": "#A78BFA", "icon": "🛍️"},
    "Bills": {"color": "#FBBF24", "icon": "⚡"},
    "Study": {"color": "#38BDF8", "icon": "📚"},
    "Entertainment": {"color": "#F472B6", "icon": "🎬"},
    "Health": {"color": "#34D399", "icon": "💊"},
    "Other": {"color": "#94A3B8", "icon": "✨"},
}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            note TEXT DEFAULT '',
            expense_date TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );

        CREATE TABLE IF NOT EXISTS debts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            debt_type TEXT NOT NULL CHECK(debt_type IN ('i_owe', 'owed_to_me')),
            person_name TEXT NOT NULL,
            amount REAL NOT NULL,
            note TEXT DEFAULT '',
            debt_date TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        );
        """
    )
    db.commit()
    db.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth"))
        return view(*args, **kwargs)

    return wrapped_view


def get_current_user():
    if "user_id" not in session:
        return None
    db = get_db()
    return db.execute(
        "SELECT id, username, email FROM users WHERE id = ?", (session["user_id"],)
    ).fetchone()


def build_expense_summary(user_id):
    db = get_db()
    rows = db.execute(
        """
        SELECT id, amount, category, note, expense_date
        FROM expenses
        WHERE user_id = ?
        ORDER BY expense_date DESC, id DESC
        """,
        (user_id,),
    ).fetchall()

    category_totals = defaultdict(float)
    monthly_groups = defaultdict(lambda: {"label": "", "total": 0.0, "items": []})
    grand_total = 0.0

    for r in rows:
        amt = float(r["amount"])
        cat = r["category"] if r["category"] in EXPENSE_CATEGORIES else "Other"
        grand_total += amt
        category_totals[cat] += amt

        try:
            dt = datetime.strptime(r["expense_date"], "%Y-%m-%d")
            month_key = dt.strftime("%Y-%m")
            month_label = dt.strftime("%B %Y")
            display_date = dt.strftime("%d %b %Y")
        except ValueError:
            month_key = "0000-00"
            month_label = "Unknown Date"
            display_date = r["expense_date"]

        group = monthly_groups[month_key]
        group["label"] = month_label
        group["total"] += amt
        group["items"].append(
            {
                "id": r["id"],
                "amount": round(amt, 2),
                "category": cat,
                "color": EXPENSE_CATEGORIES[cat]["color"],
                "icon": EXPENSE_CATEGORIES[cat]["icon"],
                "note": r["note"] or cat,
                "expense_date": r["expense_date"],
                "display_date": display_date,
            }
        )

    pie_data = []
    for cat, total in sorted(category_totals.items(), key=lambda x: x[1], reverse=True):
        pct = round((total / grand_total) * 100, 1) if grand_total > 0 else 0.0
        pie_data.append(
            {
                "category": cat,
                "amount": round(total, 2),
                "percent": pct,
                "color": EXPENSE_CATEGORIES[cat]["color"],
                "icon": EXPENSE_CATEGORIES[cat]["icon"],
            }
        )

    ordered_months = []
    for key in sorted(monthly_groups.keys(), reverse=True):
        grp = monthly_groups[key]
        ordered_months.append(
            {
                "month_key": key,
                "label": grp["label"],
                "total": round(grp["total"], 2),
                "items": grp["items"],
            }
        )

    return {
        "grand_total": round(grand_total, 2),
        "pie_data": pie_data,
        "monthly_groups": ordered_months,
    }


def get_debts_summary(user_id, debt_type):
    db = get_db()
    rows = db.execute(
        """
        SELECT id, person_name, amount, note, debt_date
        FROM debts
        WHERE user_id = ? AND debt_type = ?
        ORDER BY debt_date DESC, id DESC
        """,
        (user_id, debt_type),
    ).fetchall()

    items = []
    total = 0.0
    for r in rows:
        amt = float(r["amount"])
        total += amt
        try:
            dt = datetime.strptime(r["debt_date"], "%Y-%m-%d")
            display_date = dt.strftime("%d %b %Y")
        except ValueError:
            display_date = r["debt_date"]

        items.append(
            {
                "id": r["id"],
                "person_name": r["person_name"],
                "amount": round(amt, 2),
                "note": r["note"] or "",
                "debt_date": r["debt_date"],
                "display_date": display_date,
            }
        )

    return {"total": round(total, 2), "items": items}


# ---------- Auth Routes ----------


@app.route("/auth")
def auth():
    if "user_id" in session:
        return redirect(url_for("home"))
    mode = request.args.get("mode", "signup")
    return render_template("auth.html", mode=mode)


@app.route("/signup", methods=["POST"])
def signup():
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not username or not email or not password:
        flash("Please fill in your username, email, and password.", "error")
        return redirect(url_for("auth", mode="signup"))

    if len(password) < 4:
        flash("Password should be at least 4 characters.", "error")
        return redirect(url_for("auth", mode="signup"))

    db = get_db()
    existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if existing:
        flash("That email is already registered. Please log in instead.", "error")
        return redirect(url_for("auth", mode="login"))

    pw_hash = generate_password_hash(password)
    cur = db.execute(
        "INSERT INTO users (username, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
        (username, email, pw_hash, datetime.now().isoformat()),
    )
    db.commit()

    session["user_id"] = cur.lastrowid
    return redirect(url_for("home"))


@app.route("/login", methods=["POST"])
def login():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        flash("Invalid email or password. Please try again.", "error")
        return redirect(url_for("auth", mode="login"))

    session["user_id"] = user["id"]
    return redirect(url_for("home"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth", mode="login"))


# ---------- Page Routes ----------


@app.route("/")
@login_required
def home():
    user = get_current_user()
    if not user:
        session.clear()
        return redirect(url_for("auth"))

    expense_summary = build_expense_summary(user["id"])
    i_owe_summary = get_debts_summary(user["id"], "i_owe")
    owed_to_me_summary = get_debts_summary(user["id"], "owed_to_me")

    return render_template(
        "home.html",
        user=user,
        expense_summary=expense_summary,
        i_owe_total=i_owe_summary["total"],
        i_owe_count=len(i_owe_summary["items"]),
        owed_to_me_total=owed_to_me_summary["total"],
        owed_to_me_count=len(owed_to_me_summary["items"]),
    )


@app.route("/expenses")
@login_required
def expenses_page():
    user = get_current_user()
    summary = build_expense_summary(user["id"])
    return render_template(
        "expenses.html",
        user=user,
        summary=summary,
        categories=EXPENSE_CATEGORIES,
        today=date.today().isoformat(),
    )


@app.route("/i-owe")
@login_required
def i_owe_page():
    user = get_current_user()
    summary = get_debts_summary(user["id"], "i_owe")
    return render_template(
        "i_owe.html",
        user=user,
        summary=summary,
        today=date.today().isoformat(),
    )


@app.route("/owed-to-me")
@login_required
def owed_to_me_page():
    user = get_current_user()
    summary = get_debts_summary(user["id"], "owed_to_me")
    return render_template(
        "owed_to_me.html",
        user=user,
        summary=summary,
        today=date.today().isoformat(),
    )


# ---------- JSON API Routes ----------


@app.route("/api/expenses", methods=["POST"])
@login_required
def api_add_expense():
    data = request.get_json(silent=True) or {}
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid amount"}), 400

    if amount <= 0:
        return jsonify({"error": "Amount must be greater than zero"}), 400

    category = data.get("category", "Other")
    if category not in EXPENSE_CATEGORIES:
        category = "Other"

    note = str(data.get("note", "")).strip()[:120]
    expense_date = str(data.get("expense_date", date.today().isoformat())).strip()

    db = get_db()
    db.execute(
        """
        INSERT INTO expenses (user_id, amount, category, note, expense_date, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (session["user_id"], amount, category, note, expense_date, datetime.now().isoformat()),
    )
    db.commit()

    return jsonify(build_expense_summary(session["user_id"])), 201


@app.route("/api/expenses/<int:expense_id>", methods=["PUT"])
@login_required
def api_edit_expense(expense_id):
    data = request.get_json(silent=True) or {}
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid amount"}), 400

    if amount <= 0:
        return jsonify({"error": "Amount must be greater than zero"}), 400

    category = data.get("category", "Other")
    if category not in EXPENSE_CATEGORIES:
        category = "Other"

    note = str(data.get("note", "")).strip()[:120]
    expense_date = str(data.get("expense_date", date.today().isoformat())).strip()

    db = get_db()
    cur = db.execute(
        """
        UPDATE expenses
        SET amount = ?, category = ?, note = ?, expense_date = ?
        WHERE id = ? AND user_id = ?
        """,
        (amount, category, note, expense_date, expense_id, session["user_id"]),
    )
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "Expense not found"}), 404

    return jsonify(build_expense_summary(session["user_id"]))


@app.route("/api/expenses/<int:expense_id>", methods=["DELETE"])
@login_required
def api_delete_expense(expense_id):
    db = get_db()
    cur = db.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, session["user_id"]),
    )
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "Expense not found"}), 404

    return jsonify(build_expense_summary(session["user_id"]))


@app.route("/api/debts", methods=["POST"])
@login_required
def api_add_debt():
    data = request.get_json(silent=True) or {}
    debt_type = data.get("debt_type")
    if debt_type not in ("i_owe", "owed_to_me"):
        return jsonify({"error": "Invalid debt type"}), 400

    person_name = str(data.get("person_name", "")).strip()[:80]
    if not person_name:
        return jsonify({"error": "Person name is required"}), 400

    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid amount"}), 400

    if amount <= 0:
        return jsonify({"error": "Amount must be greater than zero"}), 400

    note = str(data.get("note", "")).strip()[:120]
    debt_date = str(data.get("debt_date", date.today().isoformat())).strip()

    db = get_db()
    db.execute(
        """
        INSERT INTO debts (user_id, debt_type, person_name, amount, note, debt_date, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session["user_id"],
            debt_type,
            person_name,
            amount,
            note,
            debt_date,
            datetime.now().isoformat(),
        ),
    )
    db.commit()

    return jsonify(get_debts_summary(session["user_id"], debt_type)), 201


@app.route("/api/debts/<int:debt_id>", methods=["PUT"])
@login_required
def api_edit_debt(debt_id):
    data = request.get_json(silent=True) or {}
    person_name = str(data.get("person_name", "")).strip()[:80]
    if not person_name:
        return jsonify({"error": "Person name is required"}), 400

    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid amount"}), 400

    if amount <= 0:
        return jsonify({"error": "Amount must be greater than zero"}), 400

    note = str(data.get("note", "")).strip()[:120]
    debt_date = str(data.get("debt_date", date.today().isoformat())).strip()

    db = get_db()
    row = db.execute(
        "SELECT debt_type FROM debts WHERE id = ? AND user_id = ?",
        (debt_id, session["user_id"]),
    ).fetchone()
    if not row:
        return jsonify({"error": "Record not found"}), 404

    db.execute(
        """
        UPDATE debts
        SET person_name = ?, amount = ?, note = ?, debt_date = ?
        WHERE id = ? AND user_id = ?
        """,
        (person_name, amount, note, debt_date, debt_id, session["user_id"]),
    )
    db.commit()

    return jsonify(get_debts_summary(session["user_id"], row["debt_type"]))


@app.route("/api/debts/<int:debt_id>/adjust", methods=["PATCH"])
@login_required
def api_adjust_debt(debt_id):
    data = request.get_json(silent=True) or {}
    try:
        delta = float(data.get("delta", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid adjustment amount"}), 400

    if delta == 0:
        return jsonify({"error": "Adjustment cannot be zero"}), 400

    db = get_db()
    row = db.execute(
        "SELECT debt_type, amount FROM debts WHERE id = ? AND user_id = ?",
        (debt_id, session["user_id"]),
    ).fetchone()
    if not row:
        return jsonify({"error": "Record not found"}), 404

    new_amount = round(float(row["amount"]) + delta, 2)
    if new_amount <= 0:
        db.execute(
            "DELETE FROM debts WHERE id = ? AND user_id = ?",
            (debt_id, session["user_id"]),
        )
    else:
        db.execute(
            "UPDATE debts SET amount = ? WHERE id = ? AND user_id = ?",
            (new_amount, debt_id, session["user_id"]),
        )
    db.commit()

    return jsonify(get_debts_summary(session["user_id"], row["debt_type"]))


@app.route("/api/debts/<int:debt_id>", methods=["DELETE"])
@login_required
def api_delete_debt(debt_id):
    db = get_db()
    row = db.execute(
        "SELECT debt_type FROM debts WHERE id = ? AND user_id = ?",
        (debt_id, session["user_id"]),
    ).fetchone()
    if not row:
        return jsonify({"error": "Record not found"}), 404

    db.execute(
        "DELETE FROM debts WHERE id = ? AND user_id = ?",
        (debt_id, session["user_id"]),
    )
    db.commit()

    return jsonify(get_debts_summary(session["user_id"], row["debt_type"]))


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)