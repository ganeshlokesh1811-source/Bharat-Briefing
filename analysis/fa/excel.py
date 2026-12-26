"""The downloadable workbook. Historical figures are values linked to their source; checks are live formulas."""
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .store import versions

NAMES = {"BS": "Balance sheet", "PL": "Profit and loss", "CF": "Cash flow"}
BOLD = Font(bold=True)
HEAD = PatternFill("solid", fgColor="DDE7F3")
BAD = PatternFill("solid", fgColor="F8D7D7")
WARN = PatternFill("solid", fgColor="FCEFC7")
NOT_YET = [
    "Quarterly results and integrated filings (XBRL)", "Segment tables and segment reconciliation",
    "Profit after tax to equity movement (statement of changes in equity)", "Notes: ageing, debt, related parties, pay",
    "Ratios, balance sheet and cash flow analysis (Phase 2)", "Forensic tests (Phase 3)",
    "Statistics and valuation (Phase 4)",
]


def safe(value):
    """Text from a PDF must never be run by Excel as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def table(sheet, header, rows, widths):
    sheet.append(header)
    for cell in sheet[1]:
        cell.font, cell.fill = BOLD, HEAD
    for row in rows:
        sheet.append([safe(v) for v in row])
    for i, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(i)].width = width
    sheet.freeze_panes = "A2"


def build(company_name, store, path):
    facts, checks, documents = store.facts(), store.checks(), store.documents()
    book = Workbook()
    summary = book.active
    summary.title = "Summary"

    failed = sorted({(c["basis"], c["kind"]) for c in checks if c["status"] == "FAIL"})
    present = sorted({(f["basis"], f["kind"]) for f in facts})
    status = []
    for basis in ("standalone", "consolidated"):
        for kind, name in NAMES.items():
            if (basis, kind) not in present:
                status.append([basis, name, "NOT EXTRACTED"])
            else:
                status.append([basis, name, "BLOCKED: a check failed" if (basis, kind) in failed else "Reconciled"])
    table(summary, ["Basis", "Statement", "Status"], status, [24, 22, 34])
    for row in summary.iter_rows(min_row=2):
        if row[2].value != "Reconciled":
            row[2].fill = BAD if row[2].value.startswith("BLOCKED") else WARN
    counts = {s: sum(c["status"] == s for c in checks) for s in ("PASS", "FAIL", "REVIEW", "NOT CHECKED")}
    for line in [[], ["Company", company_name], ["Amounts", "₹ crore, converted from the unit each report states"],
                 ["Checks", ", ".join(f"{v} {k}" for k, v in counts.items())],
                 ["Documents", len(documents)],
                 ["How to read", "Figures are FACT as printed. Differences are CALCULATION. A blank means not extracted."]]:
        summary.append([safe(v) for v in line])

    # Sources first, so statement cells can link to their row
    sources = book.create_sheet("Sources")
    source_row = {f["id"]: i for i, f in enumerate(facts, 2)}
    table(sources, ["File", "Page", "Filed on", "Statement", "Basis", "Period end", "Line as printed", "Text as printed",
                    "Value", "Unit", "₹ crore", "Original or comparative", "Method"],
          [[f["file_name"], f["page"], f["filed_on"] or "not disclosed", NAMES[f["kind"]], f["basis"],
            f["period_end"] or "not extracted", f["label"] or "(subtotal)", str(f["raw_text"]), f["value"],
            f["unit"] or "not disclosed", f["value_crore"], f["column_role"], f["method"]] for f in facts],
          [34, 6, 12, 16, 13, 12, 60, 16, 14, 8, 14, 14, 18])

    grouped = versions(facts)
    for basis in ("standalone", "consolidated"):
        for kind, name in NAMES.items():
            keys = [k for k in grouped if k[0] == kind and k[1] == basis]
            if not keys:
                continue
            sheet = book.create_sheet(f"{kind} {basis}")
            periods = sorted({k[3] for k in keys})
            latest = max(periods)
            # keep the order of the most recent report, then anything only older reports had
            order = {}
            for k in sorted(keys, key=lambda k: (k[3] != latest, grouped[k][0]["line_no"])):
                order.setdefault(k[2], grouped[k][-1])
            lines = sorted(order, key=lambda key: order[key]["line_no"])
            rows = [[order[key]["label"] or "(subtotal)", "FACT"] + [None] * len(periods) for key in lines]
            table(sheet, ["Line as printed", "Type"] + [f"FY ending {p}" for p in periods], rows,
                  [62, 8] + [20] * len(periods))
            for r, key in enumerate(lines, 2):
                for c, period in enumerate(periods, 3):
                    items = grouped.get((kind, basis, key, period))
                    if not items:
                        continue
                    chosen = items[-1]
                    cell = sheet.cell(r, c, chosen["value_crore"])
                    cell.number_format = "#,##0.00;(#,##0.00)"
                    cell.hyperlink = f"#Sources!A{source_row[chosen['id']]}"
                    if chosen["value_crore"] is None:
                        cell.value, cell.fill = "unit not disclosed", WARN
                if (order[key]["label"] or "").lower().startswith("total") or not order[key]["label"]:
                    for cell in sheet[r]:
                        cell.font = BOLD
            if kind == "BS":
                labels = {order[k]["concept"]: i for i, k in enumerate(lines, 2) if order[k]["concept"]}
                if {"total_assets", "total_equity_liabilities"} <= labels.keys():
                    r = len(lines) + 3
                    sheet.cell(r, 1, "Check: total assets less total equity and liabilities").font = BOLD
                    sheet.cell(r, 2, "CALC")
                    for c in range(3, 3 + len(periods)):
                        letter = get_column_letter(c)
                        sheet.cell(r, c, f'=IF(COUNT({letter}{labels["total_assets"]},{letter}{labels["total_equity_liabilities"]})=2,'
                                         f'ROUND({letter}{labels["total_assets"]}-{letter}{labels["total_equity_liabilities"]},2),"not checked")')

    reconciliation = book.create_sheet("Reconciliation")
    table(reconciliation, ["Status", "Check", "Statement", "Basis", "Period", "Calculated or first figure",
                           "Printed or second figure", "Difference", "Pages", "File", "Note"],
          [[c["status"], c["check"], NAMES[c["kind"]], c["basis"], c["period"], c["left"], c["right"], c["difference"],
            ", ".join(map(str, c["pages"])), c["file_name"], c["note"]] for c in
           sorted(checks, key=lambda c: ["FAIL", "REVIEW", "NOT CHECKED", "PASS"].index(c["status"]))],
          [13, 66, 16, 13, 12, 24, 22, 12, 9, 34, 50])
    for row in reconciliation.iter_rows(min_row=2):
        if row[0].value in ("FAIL", "REVIEW", "NOT CHECKED"):
            row[0].fill = BAD if row[0].value == "FAIL" else WARN

    restated = []
    for (kind, basis, key, period), items in grouped.items():
        values = [i for i in items if i["value_crore"] is not None]
        if len(values) > 1 and abs(values[0]["value_crore"] - values[-1]["value_crore"]) > 0.05:
            restated.append([NAMES[kind], basis, values[-1]["label"] or "(subtotal)", period, values[0]["value_crore"],
                             values[0]["file_name"], values[-1]["value_crore"], values[-1]["file_name"],
                             round(values[-1]["value_crore"] - values[0]["value_crore"], 2)])
    table(book.create_sheet("Restatements"), ["Statement", "Basis", "Line", "Period end", "Earlier ₹ crore", "Earlier file",
                                              "Later ₹ crore", "Later file", "Change"], restated,
          [16, 13, 60, 12, 16, 34, 16, 34, 12])

    gaps = [["NOT EXTRACTED", f"{basis} {name.lower()}"] for basis, name, s in status if s == "NOT EXTRACTED"]
    gaps += [["NOT DISCLOSED", f"Filing date of {d['file_name']}"] for d in documents if not d["filed_on"]]
    gaps += [["NOT EXTRACTED", f"Period dates on page {p}"] for p in sorted({f["page"] for f in facts if not f["period_end"]})]
    gaps += [["NOT DISCLOSED", f"Unit on page {p}"] for p in sorted({f["page"] for f in facts if not f["unit"]})]
    gaps += [["NOT BUILT YET", item] for item in NOT_YET]
    table(book.create_sheet("Data gaps"), ["Status", "Item"], gaps, [18, 90])
    for sheet in book.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                cell.alignment = Alignment(vertical="top")
    book.save(path)
    return path
