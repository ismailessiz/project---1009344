"""Bank Account Simulator - Flask application."""

import csv
import io
import os
import secrets
import sqlite3
from datetime import datetime

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import (generate_account_number, login_required, merge_sort, money,
                     parse_amount, parse_date)

app = Flask(__name__)
# No secret is stored in the code. Without SECRET_KEY a random key is used,
# so users simply have to log in again after the server restarts.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
# The browser does not send our cookie with forms posted from other websites
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["DATABASE"] = os.path.join(app.root_path, "bank.db")
app.jinja_env.filters["money"] = money

ACCOUNT_TYPES = ["Current", "Savings", "Student", "Business"]
# Sort options on the statement page: name -> (dictionary key, descending?)
SORT_OPTIONS = {
    "newest": ("id", True),
    "oldest": ("id", False),
    "largest": ("amount", True),
    "smallest": ("amount", False),
}


# ---------- Database ----------

def get_db():
    """Open one database connection per request."""
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row  # allows row["column"]
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error):
    """Close the connection when the request ends."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create the tables if they do not exist yet."""
    with app.app_context():
        with app.open_resource("schema.sql", mode="r") as file:
            get_db().executescript(file.read())


init_db()


def get_user_accounts():
    """Return all accounts of the logged-in user."""
    return get_db().execute(
        "SELECT * FROM accounts WHERE user_id = ? ORDER BY id",
        (session["user_id"],)).fetchall()


def get_own_account(account_id):
    """Return an account only if it belongs to the logged-in user."""
    return get_db().execute(
        "SELECT * FROM accounts WHERE id = ? AND user_id = ?",
        (account_id, session["user_id"])).fetchone()


def change_balance(account_id, change, kind, description, other_account_id=None):
    """Add (or subtract) cents and record the transaction.

    Returns False if the balance would become negative. The caller commits,
    so both halves of a transfer are saved together or not at all.
    """
    db = get_db()
    # The balance check is inside the UPDATE, so two requests at the same
    # time cannot both spend the same money.
    cursor = db.execute(
        "UPDATE accounts SET balance = balance + ? WHERE id = ? AND balance + ? >= 0",
        (change, account_id, change))
    if cursor.rowcount == 0:
        return False
    db.execute(
        """INSERT INTO transactions
           (account_id, other_account_id, kind, amount, balance_after, description, created_at)
           SELECT id, ?, ?, ?, balance, ?, ? FROM accounts WHERE id = ?""",
        (other_account_id, kind, abs(change), description,
         datetime.now().strftime("%Y-%m-%d %H:%M:%S"), account_id))
    return True


# ---------- Registration and login ----------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    error = None
    if not 3 <= len(username) <= 30:
        error = "Username must have 3 to 30 characters."
    elif len(password) < 10:
        error = "Password must have at least 10 characters."
    elif password != request.form.get("confirmation", ""):
        error = "Passwords do not match."

    if error is None:
        db = get_db()
        try:
            cursor = db.execute(
                "INSERT INTO users (username, hash) VALUES (?, ?)",
                (username, generate_password_hash(password, method="pbkdf2:sha256")))
            db.commit()
        except sqlite3.IntegrityError:  # the username column is UNIQUE
            error = "This username is already taken."
        else:
            session.clear()
            session["user_id"] = cursor.lastrowid
            session["username"] = username
            flash("Welcome! Open your first account to begin.", "success")
            return redirect(url_for("index"))

    flash(error, "error")
    return render_template("register.html"), 400


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    user = get_db().execute(
        "SELECT * FROM users WHERE username = ?",
        (request.form.get("username", "").strip(),)).fetchone()
    if user is None or not check_password_hash(user["hash"], request.form.get("password", "")):
        flash("Wrong username or password.", "error")
        return render_template("login.html"), 400

    session.clear()
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    return redirect(url_for("index"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- Accounts (create, read, update, delete) ----------

@app.route("/")
@login_required
def index():
    accounts = get_user_accounts()
    total = sum(account["balance"] for account in accounts)
    # JOIN: transactions do not store the user, so go through accounts
    recent = get_db().execute(
        """SELECT transactions.*, accounts.name AS account_name
           FROM transactions
           JOIN accounts ON accounts.id = transactions.account_id
           WHERE accounts.user_id = ?
           ORDER BY transactions.id DESC LIMIT 10""",
        (session["user_id"],)).fetchall()
    return render_template("index.html", accounts=accounts, total=total, recent=recent)


def validate_account_form():
    """Return (name, type, error) from the submitted account form."""
    name = request.form.get("name", "").strip()
    account_type = request.form.get("type", "")
    error = None
    if not 1 <= len(name) <= 40:
        error = "Account name must have 1 to 40 characters."
    elif account_type not in ACCOUNT_TYPES:
        error = "Choose a valid account type."
    return name, account_type, error


@app.route("/accounts/new", methods=["GET", "POST"])
@login_required
def new_account():
    if request.method == "POST":
        name, account_type, error = validate_account_form()
        first_deposit = 0
        if request.form.get("deposit", "").strip():  # this field is optional
            first_deposit = parse_amount(request.form["deposit"])
            if first_deposit is None:
                error = error or "First deposit must be a positive amount, e.g. 50.00."

        if error is None:
            db = get_db()
            # Make sure that the random number is not in use already
            number = generate_account_number()
            while db.execute("SELECT id FROM accounts WHERE number = ?", (number,)).fetchone():
                number = generate_account_number()
            cursor = db.execute(
                "INSERT INTO accounts (user_id, number, name, type, created_at) VALUES (?, ?, ?, ?, ?)",
                (session["user_id"], number, name, account_type,
                 datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            if first_deposit > 0:
                change_balance(cursor.lastrowid, first_deposit, "deposit", "First deposit")
            db.commit()
            flash(f"Account {number} opened.", "success")
            return redirect(url_for("index"))
        flash(error, "error")
        return render_template("account_form.html", account=None, types=ACCOUNT_TYPES), 400

    return render_template("account_form.html", account=None, types=ACCOUNT_TYPES)


@app.route("/accounts/<int:account_id>/edit", methods=["GET", "POST"])
@login_required
def edit_account(account_id):
    account = get_own_account(account_id) or abort(404)
    if request.method == "POST":
        name, account_type, error = validate_account_form()
        if error is None:
            db = get_db()
            db.execute("UPDATE accounts SET name = ?, type = ? WHERE id = ? AND user_id = ?",
                       (name, account_type, account_id, session["user_id"]))
            db.commit()
            flash("Account updated.", "success")
            return redirect(url_for("index"))
        flash(error, "error")
        return render_template("account_form.html", account=account, types=ACCOUNT_TYPES), 400
    return render_template("account_form.html", account=account, types=ACCOUNT_TYPES)


@app.route("/accounts/<int:account_id>/delete", methods=["POST"])
@login_required
def delete_account(account_id):
    get_own_account(account_id) or abort(404)
    db = get_db()
    # Like a real bank, only an empty account can be closed.
    # Its transactions are deleted too (ON DELETE CASCADE).
    cursor = db.execute("DELETE FROM accounts WHERE id = ? AND user_id = ? AND balance = 0",
                        (account_id, session["user_id"]))
    db.commit()
    if cursor.rowcount == 0:
        flash("Withdraw or transfer the remaining balance before closing the account.", "error")
    else:
        flash("Account closed.", "success")
    return redirect(url_for("index"))


# ---------- Moving money ----------

@app.route("/cash", methods=["GET", "POST"])
@login_required
def cash():
    """Deposit or withdraw money."""
    if request.method == "POST":
        account = get_own_account(request.form.get("account_id", ""))
        action = request.form.get("action", "")
        amount = parse_amount(request.form.get("amount"))
        description = request.form.get("description", "").strip()

        if account is None:
            error = "Choose one of your accounts."
        elif action not in ("deposit", "withdrawal"):
            error = "Choose deposit or withdrawal."
        elif amount is None:
            error = "Enter a positive amount with at most two decimals, e.g. 25.50."
        elif len(description) > 100:
            error = "Description can have at most 100 characters."
        else:
            change = amount if action == "deposit" else -amount
            if change_balance(account["id"], change, action, description):
                get_db().commit()
                flash(f"{action.capitalize()} of {money(amount)} completed.", "success")
                return redirect(url_for("statement", account_id=account["id"]))
            error = f"Not enough money. The balance is {money(account['balance'])}."
        flash(error, "error")
        return render_template("cash.html", accounts=get_user_accounts()), 400
    return render_template("cash.html", accounts=get_user_accounts())


@app.route("/transfer", methods=["GET", "POST"])
@login_required
def transfer():
    """Special feature: transfer money with balance validation."""
    if request.method == "POST":
        db = get_db()
        sender = get_own_account(request.form.get("from_id", ""))
        number = request.form.get("to_number", "").strip().upper()
        receiver = db.execute("SELECT * FROM accounts WHERE number = ?", (number,)).fetchone()
        amount = parse_amount(request.form.get("amount"))
        description = request.form.get("description", "").strip()

        if sender is None:
            error = "Choose one of your accounts to send from."
        elif receiver is None:
            error = "No account exists with this number."
        elif sender["id"] == receiver["id"]:
            error = "You cannot transfer to the same account."
        elif amount is None:
            error = "Enter a positive amount with at most two decimals, e.g. 25.50."
        elif len(description) > 100:
            error = "Description can have at most 100 characters."
        elif not change_balance(sender["id"], -amount, "transfer_out", description, receiver["id"]):
            error = f"Not enough money. The balance is {money(sender['balance'])}."
        else:
            change_balance(receiver["id"], amount, "transfer_in", description, sender["id"])
            db.commit()  # one commit saves both sides of the transfer
            flash(f"{money(amount)} sent to {receiver['number']}.", "success")
            return redirect(url_for("statement", account_id=sender["id"]))
        flash(error, "error")
        return render_template("transfer.html", accounts=get_user_accounts()), 400
    return render_template("transfer.html", accounts=get_user_accounts())


# ---------- Statements and summary ----------

@app.route("/accounts/<int:account_id>/statement")
@login_required
def statement(account_id):
    """Special feature: account statement for a chosen period."""
    account = get_own_account(account_id) or abort(404)
    db = get_db()

    # Default period: from the first day of this month until today
    today = datetime.now().strftime("%Y-%m-%d")
    start = parse_date(request.args.get("start", today[:8] + "01"))
    end = parse_date(request.args.get("end", today))
    if start is None or end is None or start > end:
        flash("Invalid period. This month is shown instead.", "error")
        start, end = today[:8] + "01", today

    sort = request.args.get("sort", "newest")
    if sort not in SORT_OPTIONS:
        sort = "newest"

    # Opening balance = everything that happened before the period
    opening = db.execute(
        """SELECT COALESCE(SUM(CASE WHEN kind IN ('deposit', 'transfer_in')
                               THEN amount ELSE -amount END), 0) AS balance
           FROM transactions WHERE account_id = ? AND date(created_at) < ?""",
        (account_id, start)).fetchone()["balance"]

    # LEFT JOIN keeps deposits and withdrawals, which have no other account
    rows = db.execute(
        """SELECT transactions.*, other.number AS other_number
           FROM transactions
           LEFT JOIN accounts AS other ON other.id = transactions.other_account_id
           WHERE transactions.account_id = ? AND date(transactions.created_at) BETWEEN ? AND ?""",
        (account_id, start, end)).fetchall()

    money_in = 0
    money_out = 0
    transactions = []
    for row in rows:
        transaction = dict(row)
        transaction["incoming"] = row["kind"] in ("deposit", "transfer_in")
        if transaction["incoming"]:
            money_in += row["amount"]
        else:
            money_out += row["amount"]
        transactions.append(transaction)

    key, descending = SORT_OPTIONS[sort]
    transactions = merge_sort(transactions, key, descending)

    if request.args.get("format") == "csv":
        return statement_csv(account, transactions, start, end)

    return render_template("statement.html", account=account, transactions=transactions,
                           start=start, end=end, sort=sort, sort_options=SORT_OPTIONS,
                           opening=opening, money_in=money_in, money_out=money_out,
                           closing=opening + money_in - money_out)


def statement_csv(account, transactions, start, end):
    """Return the statement as a CSV file download."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Type", "Description", "Other account", "Amount", "Balance after"])
    for item in transactions:
        description = item["description"]
        # A cell that starts with one of these could run as a spreadsheet formula
        if description.startswith(("=", "+", "-", "@")):
            description = "'" + description
        sign = "" if item["incoming"] else "-"
        writer.writerow([item["created_at"], item["kind"], description, item["other_number"] or "",
                         f"{sign}{item['amount'] / 100:.2f}", f"{item['balance_after'] / 100:.2f}"])
    filename = f"statement_{account['number']}_{start}_{end}.csv"
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@app.route("/summary")
@login_required
def summary():
    """Statistics for all accounts of the user."""
    db = get_db()
    by_kind = db.execute(
        """SELECT kind, COUNT(*) AS count, SUM(amount) AS total, AVG(amount) AS average
           FROM transactions JOIN accounts ON accounts.id = transactions.account_id
           WHERE accounts.user_id = ? GROUP BY kind ORDER BY total DESC""",
        (session["user_id"],)).fetchall()
    by_month = db.execute(
        """SELECT strftime('%Y-%m', transactions.created_at) AS month,
                  SUM(CASE WHEN kind IN ('deposit', 'transfer_in') THEN amount ELSE 0 END) AS money_in,
                  SUM(CASE WHEN kind IN ('withdrawal', 'transfer_out') THEN amount ELSE 0 END) AS money_out
           FROM transactions JOIN accounts ON accounts.id = transactions.account_id
           WHERE accounts.user_id = ? GROUP BY month ORDER BY month DESC LIMIT 6""",
        (session["user_id"],)).fetchall()
    # The largest value fills the whole bar; other bars are relative to it
    largest = max([max(row["money_in"], row["money_out"]) for row in by_month], default=1)
    return render_template("summary.html", by_kind=by_kind, by_month=by_month, largest=largest)


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", message="This page or account does not exist."), 404
