"""One upload, from PDF to stored facts and workbook. Used by the website and by the desktop app."""
from . import checks, excel, store
from .extract import extract


def analyse(workspace, company_name, path, file_name, raw_pages=None, progress=None):
    """Extract one annual report, check it, store it and rebuild the company's workbook."""
    statements, pages = extract(path, progress, raw_pages)
    if not statements:
        raise ValueError("No balance sheet, profit and loss or cash flow statement was recognised. "
                         "A scanned (image only) report cannot be read yet.")
    results = checks.run(statements)
    company = store.Company(workspace, company_name)
    try:
        added = company.add(path, file_name, statements, results, pages)
        workbook = excel.build(company_name, company, company.folder / f"{store.slug(company_name)}.xlsx")
    finally:
        company.close()
    return {
        "file": file_name, "pages": pages, "added": added,
        "statements": [{"kind": excel.NAMES[s.kind], "basis": s.basis, "pages": s.pages, "lines": len(s.rows),
                        "unit": s.unit or "not disclosed", "periods": [p or "not extracted" for p in s.periods]}
                       for s in statements],
        "counts": {k: sum(c["status"] == k for c in results) for k in ("PASS", "FAIL", "REVIEW", "NOT CHECKED")},
        "problems": [f"{c['status']}: {c['basis']} {excel.NAMES[c['kind']].lower()}, {c['period']}: {c['check']}"
                     for c in results if c["status"] in ("FAIL", "REVIEW")],
        "workbook": str(workbook),
    }
