"""Which printed line is which standard item. Edit here when a company words a line differently."""
import re


def normalise(label):
    label = label.lower().replace("&", "and")
    label = re.sub(r"^\s*(\(?[a-z]\s*\)|\(?[ivx]{1,4}\s*\)|[ivx]{1,4}\.|\d{1,2}\.|[a-h]\.)\s*", "", label)
    label = re.sub(r"^[a-h]\s+(?=(net|cash)\b)", "", label)  # "D Net change in cash"
    return re.sub(r"\s+", " ", label).strip(" :-–")


PATTERNS = {
    "BS": {
        "total_assets": r"^total assets$",
        "total_equity_liabilities": r"^total (equity and liabilities|liabilities and equity)$",
        "equity_share_capital": r"^(equity )?share capital$",
        "other_equity": r"^other equity$",
        "total_equity": r"^total equity$",
        "ppe": r"^property,? plant (and )?equipment",
        "cwip": r"^capital work[- ]in[- ]progress",
        "goodwill": r"^goodwill",
        "intangibles": r"^(other )?intangible assets$",
        "inventories": r"^inventories",
        "trade_receivables": r"^trade receivables",
        "cash": r"^cash and cash equivalents",
        "borrowings": r"^borrowings",
        "lease_liabilities": r"^lease liabilit",
    },
    "PL": {
        "revenue": r"^(total )?revenue from operations",
        "other_income": r"^other (operating )?income$",
        "total_income": r"^total (income|revenue)\b",
        "total_expenses": r"^total expenses?\b",
        "materials": r"^cost of (raw )?materials? consumed",
        "employee": r"^employees?'? benefits? expense",
        "finance_costs": r"^finance costs?",
        "depreciation": r"^depreciation",
        "other_expenses": r"^other expenses",
        "profit_before_exceptional": r"^(profit|loss).{0,30}before exceptional",
        "exceptional": r"^exceptional items",
        "pbt": r"^(profit|loss|\(loss\)).{0,30}before (income )?tax",
        "tax": r"^(total )?(income )?tax expenses?( \(net\))?$",
        "pat": r"^(net )?(profit|loss|\(loss\)).{0,30}(for the (year|period)|after tax)",
        "tci": r"^total comprehensive (income|loss)",
    },
    "CF": {
        "cfo": r"(net )?cash.{0,60}operating activit",
        "cfi": r"(net )?cash.{0,60}investing activit",
        "cff": r"(net )?cash.{0,60}financing activit",
        "net_change": r"^net (\(?(increase|decrease)\)?|change).{0,60}cash",
        "fx_on_cash": r"exchange.{0,40}cash and cash",
        "opening_cash": r"(opening|beginning).{0,40}|cash.{0,40}(at the (beginning|start)|opening)",
        "closing_cash": r"cash.{0,60}(at the (end|close)|closing)|^closing.{0,30}cash",
        "pbt": r"^(net )?(profit|loss).{0,30}before tax",
        "capex": r"(purchase|acquisition|addition)s?.{0,40}(property|fixed assets|capital work)|^capital expenditure",
    },
}
# Lines that are only subtotals inside cash flows must not be read as the section total
NOT_TOTAL = {"cfo": r"before", "cfi": r"$^", "cff": r"$^"}


def concept(kind, label):
    text = normalise(label)
    for name, pattern in PATTERNS[kind].items():
        if re.search(pattern, text) and not (name in NOT_TOTAL and re.search(NOT_TOTAL[name], text)):
            return name
    return None
