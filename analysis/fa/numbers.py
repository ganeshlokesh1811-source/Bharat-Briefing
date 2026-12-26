"""Amounts, units and period dates as they are printed in Indian filings."""
import re
from datetime import date

AMOUNT = re.compile(r"^[(\-]?\s*(\d{1,3}(,\d{2,3})*|\d+)(\.\d+)?\s*\)?$")
UNITS = {"crore": 1.0, "lakh": 0.01, "million": 0.1, "thousand": 0.0001, "billion": 100.0}  # to ₹ crore
MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}


def is_amount(text):
    return bool(AMOUNT.match(text.strip()))


def parse_amount(text):
    """'(1,234.50)' -> -1234.5. A printed dash means nil. Anything unreadable is None, never zero."""
    text = text.strip()
    if text in ("-", "–", "—"):
        return 0.0
    if not is_amount(text):
        return None
    value = float(re.sub(r"[^\d.]", "", text))
    return -value if text.startswith(("(", "-")) else value


def parse_unit(text):
    """The unit stated on a statement page, or None. Never assumed."""
    match = re.search(r"(?:₹|`|rs\.?|inr|rupees?|amounts?)[^\n]{0,20}?\b(crore|lakh|lac|million|thousand|billion)s?\b",
                      text, re.I) or re.search(r"\bin\s+(crore|lakh|lac|million|thousand|billion)s?\b", text, re.I)
    if not match:
        return None
    unit = match.group(1).lower()
    return "lakh" if unit == "lac" else unit


def parse_periods(text):
    """[current, previous] period end dates from a statement heading, as ISO dates."""
    head = text[:2500]
    month = "|".join(MONTHS)
    found = []
    for match in re.finditer(
            rf"(?:(\d{{1,2}})\s*(?:st|nd|rd|th)?\s*({month})|({month})\s*(\d{{1,2}})\s*(?:st|nd|rd|th)?)\s*,?\s*(\d{{4}})"
            rf"|(\d{{1,2}})[./-](\d{{1,2}})[./-](\d{{4}})", head, re.I):
        d1, m1, m2, d2, y, dd, mm, yy = match.groups()
        try:
            when = date(int(yy), int(mm), int(dd)) if yy else date(int(y), MONTHS[(m1 or m2).lower()], int(d1 or d2))
        except ValueError:
            continue
        if when.isoformat() not in found:
            found.append(when.isoformat())
    found = sorted(found, reverse=True)
    for current in found:
        previous = [p for p in found if p[:4] == str(int(current[:4]) - 1) and p[4:] == current[4:]]
        if previous:
            return [current, previous[0]]
    return [None, None]
