"""Read the balance sheet, profit and loss and cash flow statements out of an annual report PDF.

No model and no guessing: a value is taken only when it sits in a recognised amount column of a titled
statement page. Anything else is left out and shows up as a data gap or a failed check.
"""
import re
from dataclasses import dataclass, field

import pdfplumber

from .numbers import is_amount, parse_amount, parse_periods, parse_unit

KINDS = {
    "BS": (r"\bbalance\s+sheet\b", r"total\s+assets|equity\s+and\s+liabilities"),
    "PL": (r"statement\s+of\s+profit\s*(and|&)\s*loss|profit\s*(and|&)\s*loss\s+(account|statement)",
           r"revenue\s+from\s+operations|total\s+income|interest\s+earned"),
    "CF": (r"cash\s*flows?\s+statement|statement\s+of\s+(standalone\s+|consolidated\s+)?cash\s*flows?",
           r"operating\s+activities"),
}
# Words that show a statement has reached its last page
END = {
    "BS": r"total\s+equity\s+and\s+liabilities|total\s+liabilities\s+and\s+equity|total\s+equity\s*&\s*liabilities",
    "PL": r"total\s+comprehensive\s+(income|loss)|earnings\s+per",
    "CF": r"(at|as at)\s+the\s+(end|close)\s+of|closing\s+(balance|cash)",
}
NOT_A_STATEMENT = r"notes?\s+(to|on|forming)|abstract|extract|summar|highlights|aoc-?1|significant accounting"
NOTE_REF = re.compile(r"^\(?(\d{1,2}(\.\d{1,2})?[a-z]?|[ivx]+)\)?[,&]?$", re.I)


@dataclass
class Row:
    label: str
    values: list          # [current, previous]; None where the cell is blank
    raw: list
    page: int
    section: str = ""


@dataclass
class Statement:
    kind: str             # BS, PL or CF
    basis: str            # standalone or consolidated
    pages: list
    unit: str | None
    periods: list         # [current period end, previous period end] as ISO dates, or None
    rows: list = field(default_factory=list)


def title_lines(text, limit=12):
    return [line.strip() for line in text.split("\n") if line.strip()][:limit]


def classify(text, top=""):
    """(kind, basis) if the page opens a financial statement, else None.

    top is the text printed in the upper part of the page: PDFs do not always store the title first.
    """
    head = [line for line in title_lines(top, 60) + title_lines(text) if len(line) < 130]
    joined = " ".join(head).lower()
    if len(re.findall(r"\d[\d,]*\.\d\d|\d{1,3}(?:,\d\d)*,\d{3}", text)) < 10:
        return None
    for kind, (title, body) in KINDS.items():
        titled = [line for line in head if re.search(title, line, re.I) and not re.search(NOT_A_STATEMENT, line, re.I)]
        if titled and re.search(body, text, re.I):
            return kind, "consolidated" if "consolidated" in joined else "standalone"
    return None


def lines_of(words, tolerance=3.0):
    lines = []
    for word in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if lines and abs(word["top"] - lines[-1][0]["top"]) <= tolerance:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def amount_columns(lines):
    """Right edges of the two amount columns: the rightmost places where numbers repeatedly line up."""
    edges = sorted(w["x1"] for line in lines for w in line if is_amount(w["text"]))
    clusters = []
    for x in edges:
        if clusters and x - clusters[-1][-1] <= 6:
            clusters[-1].append(x)
        else:
            clusters.append([x])
    solid = [c for c in clusters if len(c) >= 4]
    return [sorted(c)[len(c) // 2] for c in solid[-2:]] if len(solid) >= 2 else None


def parse_rows(words, page):
    """Turn positioned words into labelled rows. Returns (rows, columns)."""
    lines = lines_of(words)
    columns = amount_columns(lines)
    if not columns:
        return [], None
    width = columns[1] - columns[0]
    start = columns[0] - min(width, 90)  # anything left of this belongs to the label or note number
    rows, pending, headings = [], "", []
    for line in lines:
        cells, raw, label = [None, None], ["", ""], []
        for word in line:
            text = word["text"]
            if word["x1"] > start + 8 and (is_amount(text) or text in ("-", "–", "—")):
                nearest = min((0, 1), key=lambda i: abs(columns[i] - word["x1"]))
                if abs(columns[nearest] - word["x1"]) <= 28:
                    cells[nearest], raw[nearest] = parse_amount(text), text
                    continue
            if word["x0"] < start + 8:
                label.append(word)
        # drop a note number sitting between the label and the figures
        while label and NOTE_REF.match(label[-1]["text"]) and label[-1]["x0"] > columns[0] - width * 1.6 \
                and len(label) > 1 and label[-1]["x0"] - label[-2]["x1"] > 8:
            label.pop()
        if len(label) == 1 and NOTE_REF.match(label[0]["text"]) and label[0]["x0"] > columns[0] - width * 1.6:
            label = []
        text = " ".join(w["text"] for w in label).strip()
        if cells == [None, None]:
            # a heading, or the first part of a label that wraps onto the next line
            if text:
                pending = text
                headings.append(text)
            continue
        if text and pending and (text[0].islower() or re.match(r"^(and|of|or)\b", text)):
            text = f"{pending} {text}"
        heading, pending = " | ".join(headings), ""
        headings = []
        if all(re.fullmatch(r"(19|20)\d\d", r) for r in raw if r):  # the line that names the years
            continue
        if not text and None in cells:  # a lone number with no label is a page number or a stray
            continue
        if re.match(r"(dated|place)\b", text, re.I) or (None in cells and re.search(r"annual report", text, re.I)):
            continue
        rows.append(Row(text, cells, raw, page, section=heading))
    return rows, columns


def with_sections(rows):
    """Record which part of the balance sheet each row belongs to."""
    current = ""
    for row in rows:
        for heading in row.section.lower().split(" | "):
            text = re.sub(r"[^a-z]+", " ", heading).strip()
            found = re.search(r"\b(non ?)?current (assets|liabilities)\b", text)
            if found:
                current = f"{'non-current' if found.group(1) else 'current'} {found.group(2)}"
            elif re.fullmatch(r"(shareholders? )?(funds? )?equity", text):
                current = "equity"
        row.section = current
        if re.match(r"total (assets|equity and liabilities)", row.label.lower()):
            row.section, current = "", ""
    return rows


def is_spread(words, width, height):
    """Two portrait pages printed side by side: each half has its own line labels."""
    if width < height * 1.2:
        return False
    for half in ([w for w in words if w["x1"] <= width / 2 + 5], [w for w in words if w["x0"] >= width / 2 - 5]):
        if len(half) < 40 or sum(w["text"].isalpha() for w in half) < len(half) * 0.25:
            return False
    return True


def logical_pages(path):
    """(page index, crop box or None, text, text at the top) for every page, splitting two-page spreads."""
    import pypdfium2  # not available in the browser, which uses pages_from_items instead

    out = []
    document = pypdfium2.PdfDocument(str(path))
    for index, page in enumerate(document):
        textpage = page.get_textpage()
        width, height = page.get_size()
        boxes = [(0, width)]
        if width >= height * 1.2:
            words = []
            count = textpage.count_rects()
            for i in range(count):
                left, bottom, right, top = textpage.get_rect(i)
                for piece in textpage.get_text_bounded(left, bottom, right, top).split():
                    words.append({"x0": left, "x1": right, "text": piece})
            if is_spread(words, width, height):
                boxes = [(0, width / 2), (width / 2, width)]
        for left, right in boxes:
            bounded = lambda bottom: textpage.get_text_bounded(left=left, bottom=bottom, right=right, top=height).replace("\r", "")
            whole = textpage.get_text_range().replace("\r", "") if len(boxes) == 1 else bounded(0)
            out.append((index, None if len(boxes) == 1 else (left, right), whole, bounded(height * 0.78)))
        textpage.close()
        page.close()
    total = len(document)
    document.close()
    return out, total


def pages_from_items(raw):
    """The same list as logical_pages, from text positions read in the browser.

    raw holds one {"width", "height", "items": [[x0, x1, top, text], ...]} per page, top measured downwards.
    """
    out = []
    for index, page in enumerate(raw):
        width, height = page["width"], page["height"]
        words = [{"x0": x0, "x1": x1, "top": top, "text": piece}
                 for x0, x1, top, text in page["items"] for piece in text.split()]
        halves = [(0, width)]
        if is_spread(words, width, height):
            halves = [(0, width / 2), (width / 2, width)]
        for left, right in halves:
            inside = words if len(halves) == 1 else [w for w in words if left <= (w["x0"] + w["x1"]) / 2 < right]
            lines = lines_of(inside)
            text = "\n".join(" ".join(w["text"] for w in line) for line in lines)
            top = "\n".join(" ".join(w["text"] for w in line) for line in lines if line[0]["top"] <= height * 0.22)
            out.append((index, None if len(halves) == 1 else (left, right), text, top))
    return out, len(raw)


def extract(path, progress=None, raw_pages=None):
    """All statements found in the PDF. raw_pages: text positions, when pypdfium2 is not available."""
    pages, total = logical_pages(path) if raw_pages is None else pages_from_items(raw_pages)
    found = []
    with pdfplumber.open(path) as pdf:
        used = set()
        for index, (_, _, text, top) in enumerate(pages):
            kind_basis = classify(text, top)
            if not kind_basis or index in used:
                continue
            kind, basis = kind_basis
            statement = Statement(kind, basis, [], None, [None, None])
            for offset in range(3):
                position_in_book = index + offset
                if position_in_book >= len(pages):
                    break
                number, box, text, top = pages[position_in_book]
                if offset:
                    following = classify(text, top)
                    if following and following != kind_basis:
                        break
                page = pdf.pages[number]
                part = page.crop((box[0], 0, box[1], page.height), strict=False) if box else page
                words = part.extract_words(keep_blank_chars=False, x_tolerance=1.5)
                rows, columns = parse_rows(words, number + 1)
                page.close()
                if not rows:
                    break
                for position, row in enumerate(rows):  # nothing after the closing line belongs to it
                    if kind == "BS" and re.search(END[kind], row.label, re.I):
                        rows = rows[:position + 1]
                        break
                statement.rows += rows
                if number + 1 not in statement.pages:
                    statement.pages.append(number + 1)
                used.add(position_in_book)
                statement.unit = statement.unit or parse_unit(text)
                if statement.periods == [None, None]:
                    statement.periods = parse_periods(text)
                if re.search(END[kind], text, re.I):
                    break
            if len(statement.rows) >= 8:
                if kind == "BS":
                    with_sections(statement.rows)
                found.append(statement)
            if progress:
                progress(index + 1, len(pages))
    # The same statement can be reprinted (for example in the board's report): keep the fullest one
    best = {}
    for statement in found:
        key = (statement.kind, statement.basis)
        if key not in best or len(statement.rows) > len(best[key].rows):
            best[key] = statement
    return list(best.values()), total
