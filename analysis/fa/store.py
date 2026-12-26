"""One SQLite file per company. Values are only ever added, never overwritten, so what was known on a date
can be rebuilt later."""
import hashlib
import json
import re
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .concepts import concept, normalise
from .numbers import UNITS

SCHEMA = """
CREATE TABLE IF NOT EXISTS document(
  id INTEGER PRIMARY KEY, sha256 TEXT UNIQUE, file_name TEXT, stored_path TEXT, pages INTEGER,
  filed_on TEXT, filed_on_source TEXT, uploaded_at TEXT);
CREATE TABLE IF NOT EXISTS fact(
  id INTEGER PRIMARY KEY, document_id INTEGER REFERENCES document(id), kind TEXT, basis TEXT, period_end TEXT,
  line_no INTEGER, label TEXT, line_key TEXT, section TEXT, concept TEXT, raw_text TEXT, value REAL,
  unit TEXT, value_crore REAL, page INTEGER, column_role TEXT, method TEXT);
CREATE TABLE IF NOT EXISTS result(document_id INTEGER REFERENCES document(id), body TEXT);
"""


def slug(company):
    name = re.sub(r"[^a-z0-9]+", "-", company.lower()).strip("-")
    if not name:
        raise ValueError("Enter a company name.")
    return name[:60]


class Company:
    def __init__(self, root, name):
        self.folder = Path(root) / slug(name)
        (self.folder / "documents").mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder / "facts.db")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def add(self, path, file_name, statements, checks, pages):
        """Store one document. Re-uploading the same file replaces nothing and adds nothing."""
        data = Path(path).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if self.db.execute("SELECT 1 FROM document WHERE sha256=?", (digest,)).fetchone():
            return False
        stored = self.folder / "documents" / f"{digest[:12]}.pdf"
        shutil.copyfile(path, stored)
        filed, source = filing_date(file_name)
        with self.db:
            doc = self.db.execute(
                "INSERT INTO document(sha256,file_name,stored_path,pages,filed_on,filed_on_source,uploaded_at)"
                " VALUES(?,?,?,?,?,?,?)", (digest, file_name, str(stored), pages, filed, source,
                                           datetime.now(timezone.utc).isoformat(timespec="seconds"))).lastrowid
            for s in statements:
                seen = {}
                for line_no, row in enumerate(s.rows):
                    # the same wording can appear twice (for example current and non-current borrowings)
                    base = f"{row.section}|{normalise(row.label)}" if row.label else f"{row.section}|subtotal"
                    seen[base] = seen.get(base, 0) + 1
                    key = f"{base}|{seen[base]}"
                    for column in (0, 1):
                        if row.values[column] is None:
                            continue
                        crore = row.values[column] * UNITS[s.unit] if s.unit else None
                        self.db.execute(
                            "INSERT INTO fact(document_id,kind,basis,period_end,line_no,label,line_key,section,concept,"
                            "raw_text,value,unit,value_crore,page,column_role,method) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (doc, s.kind, s.basis, s.periods[column], line_no, row.label, key, row.section,
                             concept(s.kind, row.label), row.raw[column], row.values[column], s.unit, crore, row.page,
                             "current" if column == 0 else "comparative", "pdf text position"))
            self.db.execute("INSERT INTO result VALUES(?,?)", (doc, json.dumps(checks)))
        return True

    def documents(self):
        return [dict(r) for r in self.db.execute("SELECT * FROM document ORDER BY id")]

    def facts(self):
        return [dict(r) for r in self.db.execute(
            "SELECT fact.*, document.file_name, document.filed_on FROM fact JOIN document ON document.id=document_id"
            " ORDER BY fact.id")]

    def checks(self):
        out = []
        for row in self.db.execute("SELECT document_id, file_name, body FROM result JOIN document ON id=document_id"):
            out += [{**c, "file_name": row["file_name"]} for c in json.loads(row["body"])]
        return out


def filing_date(file_name):
    """NSE file names end in a ddmmyyyyHHMMSS stamp. Otherwise the date is not known."""
    match = re.search(r"_(\d{2})(\d{2})(20\d{2})\d{6}\.pdf$", file_name, re.I)
    if match:
        day, month, year = match.groups()
        try:
            return datetime(int(year), int(month), int(day)).date().isoformat(), "exchange file name"
        except ValueError:
            pass
    return None, "not disclosed"


def versions(facts):
    """Group figures by line and period. The latest report wins; earlier different values are restatements."""
    grouped = {}
    for f in facts:
        if f["period_end"]:
            grouped.setdefault((f["kind"], f["basis"], f["line_key"], f["period_end"]), []).append(f)
    for items in grouped.values():
        # an original figure comes from the report where that year was the current one
        items.sort(key=lambda f: (f["column_role"] != "current", f["id"]))
    return grouped
