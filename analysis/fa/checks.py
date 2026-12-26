"""Do the extracted statements add up? Each check is PASS, FAIL or NOT CHECKED, with the figures used."""
from .concepts import concept, normalise


def tolerance(statement):
    """Printed totals can differ from the sum of rounded lines by a few units in the last place."""
    decimals = any("." in raw for row in statement.rows for raw in row.raw)
    return 0.06 if decimals else 2.0


def pick(statement, name, column, last=False):
    hits = [r for r in statement.rows if concept(statement.kind, r.label) == name and r.values[column] is not None]
    return (hits[-1] if last else hits[0]) if hits else None


def result(statement, column, name, left, right, tol, note=""):
    period = statement.periods[column] or f"column {column + 1}"
    if left is None or right is None:
        status, diff = "NOT CHECKED", None
        note = note or "a figure needed for this check was not extracted"
    else:
        diff = round(left - right, 4)
        status = "PASS" if abs(diff) <= tol else "FAIL"
    return {"basis": statement.basis, "kind": statement.kind, "period": period, "check": name, "status": status,
            "left": left, "right": right, "difference": diff, "pages": statement.pages, "note": note}


def value(row, column):
    return None if row is None else row.values[column]


def balance_sheet(s, column):
    tol = tolerance(s)
    out = [result(s, column, "Total assets = total equity and liabilities",
                  value(pick(s, "total_assets", column), column),
                  value(pick(s, "total_equity_liabilities", column), column), tol)]
    # Every printed subtotal must equal an unbroken run of the lines just above it (subtotals can nest),
    # and a grand total must equal everything since the previous one. A missed or misread line breaks this.
    stack, count = [], 0
    for row in s.rows:
        v = row.values[column]
        if v is None:
            continue
        label = normalise(row.label)
        grand = label in ("total assets", "total equity and liabilities", "total liabilities and equity", "total")
        subtotal = label == "" or (label.startswith(("total ", "sub-total", "subtotal"))
                                   and not label.startswith("total outstanding"))  # trade payables are ordinary lines
        if grand and abs(sum(stack) - v) <= tol:
            out.append(result(s, column, f"Lines add up to {label}", round(sum(stack), 4), v, tol))
            stack = []
        elif grand or subtotal:
            count += 1
            name = f"Lines add up to {label or f'subtotal {count}'}"
            start = next((i for i in range(len(stack) - 1, -1, -1) if abs(sum(stack[i:]) - v) <= tol), None)
            if start is None:
                out.append(result(s, column, name, round(sum(stack), 4), v, tol,
                                  "no run of the lines above gives this figure"))
                # keep the lines and ignore the printed figure, so the next total still tests the lines themselves
                if grand:
                    stack = []
                continue
            out.append(result(s, column, name, round(sum(stack[start:]), 4), v, tol))
            stack = [] if grand else stack[:start] + [v]
        else:
            stack.append(v)
    return out


def profit_and_loss(s, column):
    tol = tolerance(s)
    v = lambda name, last=False: value(pick(s, name, column, last), column)
    add = lambda a, b: None if a is None or b is None else round(a + b, 4)
    sub = lambda a, b: None if a is None or b is None else round(a - b, 4)
    revenue, income, expenses = v("revenue", last=True), v("total_income"), v("total_expenses")
    out = [result(s, column, "Revenue + other income = total income", add(revenue, v("other_income")), income, tol)]
    rows = [r for r in s.rows if r.values[column] is not None]
    names = [concept("PL", r.label) for r in rows]
    lines = None
    if "total_income" in names and "total_expenses" in names:
        start, end = names.index("total_income"), names.index("total_expenses")
        lines = round(sum(r.values[column] for r in rows[start + 1:end]), 4)
    out.append(result(s, column, "Expense lines = total expenses", lines, expenses, tol))
    before = v("profit_before_exceptional")
    expected, note = sub(income, expenses), ""
    if "total_expenses" in names:
        end = names.index("total_expenses")
        if before is not None and "profit_before_exceptional" in names:
            # lines printed between the two, such as a share of joint venture profit, belong in the identity
            between = [r.values[column] for r in rows[end + 1:names.index("profit_before_exceptional")] if r.label]
            expected = None if expected is None else round(expected + sum(between), 4)
        elif end + 1 < len(rows):
            # otherwise the line straight after total expenses is the profit they leave, whatever it is called
            before, note = rows[end + 1].values[column], f"compared with: {rows[end + 1].label[:80] or 'the next line'}"
    out.append(result(s, column, "Total income - total expenses = the profit line that follows",
                      expected, before, tol, note))
    out.append(result(s, column, "Profit before tax - tax = profit after tax",
                      sub(v("pbt", last=True), v("tax")), v("pat"), tol))
    return out


def cash_flow(s, column):
    tol = tolerance(s)
    v = lambda name, last=True: value(pick(s, name, column, last), column)
    parts = [v("cfo"), v("cfi"), v("cff")]
    total = None if None in parts else round(sum(parts), 4)
    change, fx = v("net_change"), v("fx_on_cash") or 0
    out = [result(s, column, "Operating + investing + financing = net change in cash",
                  None if total is None else round(total + fx, 4), change, tol)]
    opening, closing = v("opening_cash", last=False), v("closing_cash")
    moved = change if change is not None else total
    out.append(result(s, column, "Opening cash + change = closing cash",
                      None if opening is None or moved is None else round(opening + moved, 4), closing, tol))
    return out


def across(statements):
    """Figures that two statements both print should agree."""
    by = {(s.basis, s.kind): s for s in statements}
    out = []
    for basis in ("standalone", "consolidated"):
        pl, cf, bs = (by.get((basis, k)) for k in ("PL", "CF", "BS"))
        for column in (0, 1):
            if pl and cf:
                out.append(result(cf, column, "Profit before tax agrees with the profit and loss statement",
                                  value(pick(cf, "pbt", column), column), value(pick(pl, "pbt", column, last=True), column),
                                  max(tolerance(cf), tolerance(pl))))
            if bs and cf:
                check = result(cf, column, "Closing cash agrees with the balance sheet",
                               value(pick(cf, "closing_cash", column, last=True), column),
                               value(pick(bs, "cash", column), column), max(tolerance(cf), tolerance(bs)))
                if check["status"] == "FAIL":  # often bank overdrafts or restricted balances
                    check["status"], check["note"] = "REVIEW", "can differ for overdrafts or restricted cash"
                out.append(check)
    return out


def run(statements):
    out = []
    for s in statements:
        for column in (0, 1):
            out += {"BS": balance_sheet, "PL": profit_and_loss, "CF": cash_flow}[s.kind](s, column)
    return out + across(statements)
