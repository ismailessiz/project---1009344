"""Helper functions used by app.py."""

import re
import secrets
from datetime import datetime
from functools import wraps

from flask import redirect, session, url_for


def login_required(view):
    """Decorator: send visitors who are not logged in to the login page."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


def money(cents):
    """Format cents for display, for example 123456 -> €1,234.56."""
    return f"€{cents / 100:,.2f}"


def parse_amount(text):
    """Convert text such as "12.50" to 1250 cents. Return None if it is invalid."""
    text = (text or "").strip()
    # 1 to 7 digits, optionally followed by a dot and 1 or 2 decimals
    if not re.fullmatch(r"[0-9]{1,7}(\.[0-9]{1,2})?", text):
        return None
    euros, _, decimals = text.partition(".")
    cents = int(euros) * 100 + int(decimals.ljust(2, "0"))
    return cents if cents > 0 else None


def parse_date(text):
    """Return the date as YYYY-MM-DD, or None if it is not a real date."""
    try:
        return datetime.strptime(text, "%Y-%m-%d").strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return None


def generate_account_number():
    """Create a random account number, for example IBU40718265."""
    digits = ""
    for _ in range(8):
        digits += str(secrets.randbelow(10))
    return "IBU" + digits


def merge_sort(items, key, descending=False):
    """Return a new list of dictionaries sorted by the given key.

    The list is split in half until each part has at most one item, then the
    sorted halves are merged. Running time: O(n log n).
    """
    if len(items) <= 1:
        return items[:]

    middle = len(items) // 2
    left = merge_sort(items[:middle], key, descending)
    right = merge_sort(items[middle:], key, descending)

    merged = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        if descending:
            take_left = left[i][key] >= right[j][key]
        else:
            take_left = left[i][key] <= right[j][key]

        if take_left:
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1

    # One half is finished; the rest of the other half is already sorted
    return merged + left[i:] + right[j:]
