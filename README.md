# Bank Account Simulator

- **Student:** Ismail Essiz
- **Student code:** 1009344
- **Course:** Introduction to Programming, 2026/2027
- **Demo video:** TODO: add link

This README was written with the help of Claude. See `AI_Log.md`.

## What it does

This is a small bank website for students who want to practise using a bank
account. It does not use real money. A user can:

- register, log in and log out
- open, edit and close accounts
- deposit and withdraw money
- send money to another account
- see an account statement, and search, sort, print or download it
- see totals on the summary page

## How to run

```
pip install -r requirements.txt
flask run
```

Then open http://127.0.0.1:5000. The database is created automatically.

## Files

- `app.py`: the pages (routes), form checks and database queries
- `helpers.py`: small functions, such as the login check and merge sort
- `schema.sql`: creates the database tables
- `requirements.txt`: the Python package that is needed
- `templates/`: the HTML pages. `layout.html` has the menu that all pages share
- `static/styles.css`: colours and design, also for mobile screens
- `static/script.js`: live search, balance preview, close confirmation and print button
- `AI_Log.md`: how AI was used

## Design decisions

**Database.** There are three tables: `users`, `accounts` and `transactions`.
One user can have many accounts, and one account can have many transactions.
They are connected with foreign keys. Money is saved in cents, because decimal
numbers can cause small mistakes.

**Transfers.** The app checks the balance first. If there is not enough money,
the transfer is refused. Both accounts are updated together, so money cannot
get lost in the middle.

**Algorithm.** Merge sort is used to sort the statement by date or amount. It
splits the list into halves, sorts them and joins them again in the right order.
It is faster than bubble sort on long lists.

**Security.** Passwords are saved as hashes, not as normal text. SQL queries use
`?` to prevent SQL injection. Users can only open their own accounts.

## Demo video
https://youtu.be/d533p2_rz2Q