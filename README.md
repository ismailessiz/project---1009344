# Bank Account Simulator

- **Student:** Ismail Essiz
- **Student code:** 1009344
- **Course:** Introduction to Programming, 2026/2027
- **Demonstration video:** TODO: add link (maximum three minutes)

## What it does

This web application simulates a small bank, for students and beginners who want
to practise managing money without using real money. After registering, a user can:

- open, view, edit and close bank accounts;
- deposit and withdraw money;
- transfer money to any account in the simulator, if the balance is high enough;
- see a statement for any period with opening balance, money in, money out and
  closing balance, then sort, search, print or download it as CSV;
- see monthly totals and statistics on the summary page.

## How to run

```
pip install -r requirements.txt
flask run
```

Open http://127.0.0.1:5000. The database file `bank.db` is created automatically.
To try transfers, open two accounts and copy the number of one of them.
Setting a `SECRET_KEY` environment variable is optional; without it, users must
log in again after a server restart.

## Files

| File | Purpose |
|---|---|
| `app.py` | Flask application: database connection, routes and form validation |
| `helpers.py` | Login decorator, money and date functions, account numbers, merge sort |
| `schema.sql` | `CREATE TABLE` statements |
| `requirements.txt` | Python packages |
| `templates/layout.html` | Shared page layout and navigation bar |
| `templates/register.html`, `login.html` | Registration and login |
| `templates/index.html` | Account list, total balance and recent activity |
| `templates/account_form.html` | Form to open or edit an account |
| `templates/cash.html` | Deposits and withdrawals |
| `templates/transfer.html` | Transfers |
| `templates/statement.html` | Account statement |
| `templates/summary.html` | Statistics |
| `templates/error.html` | Page for error 404 |
| `static/styles.css` | Design, mobile layout and print layout |
| `static/script.js` | Live search, balance preview, confirmation and printing |
| `AI_Log.md` | Record of AI use |

## Design decisions

**Database.** One user has many accounts, and one account has many transactions.

- `users`: id, username, hash
- `accounts`: id, user_id → users, number, name, type, balance, created_at
- `transactions`: id, account_id → accounts, other_account_id → accounts, kind,
  amount, balance_after, description, created_at

Money is stored as whole cents because decimal numbers such as 0.1 are not exact
in a computer. A transfer writes two transactions, one for each account.

**Transfers.** The `UPDATE` query only changes the balance if the result is not
negative. Both sides of the transfer are saved with one commit, so money cannot
leave one account without arriving in the other.

**Closing accounts.** Only an account with a zero balance can be closed.

**Algorithm.** The statement is sorted with a hand-written merge sort in `helpers.py`, by
date or amount. It splits the list in half, sorts both halves and merges them. It
takes O(n log n) time, which is faster than bubble or selection sort, O(n²), on
long statements.

**Security.** Passwords are stored as hashes, all queries use `?` placeholders,
and every account query checks that the account belongs to the logged-in user.
