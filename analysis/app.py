#!/usr/bin/env python3
"""The analysis tool. Runs only on your computer; documents never leave it.

    python analysis/app.py            opens the upload page in your browser
    python analysis/app.py "SAIL" report1.pdf report2.pdf     the same without a browser
"""
import json
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from fa import checks, excel, store  # noqa: E402
from fa.extract import extract  # noqa: E402

WORKSPACE = HERE / "workspace"
PORT = 8765
MAX_BYTES = 200 * 1024 * 1024


def analyse(company_name, path, file_name):
    """Extract one annual report, check it, store it and rebuild the company's workbook."""
    statements, pages = extract(path)
    if not statements:
        raise ValueError("No balance sheet, profit and loss or cash flow statement was recognised. "
                         "A scanned (image only) report cannot be read yet.")
    results = checks.run(statements)
    company = store.Company(WORKSPACE, company_name)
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


class Handler(BaseHTTPRequestHandler):
    lock = threading.Lock()

    def reply(self, code, body, kind="application/json", extra=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        """Refuse requests that reached this server under another website's name."""
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        url = urlparse(self.path)
        if not self.local():
            return self.reply(403, {"error": "forbidden"})
        if url.path == "/":
            return self.reply(200, (HERE / "ui.html").read_bytes(), "text/html; charset=utf-8")
        if url.path == "/download":
            try:
                name = store.slug(parse_qs(url.query).get("company", [""])[0])
            except ValueError as e:
                return self.reply(400, {"error": str(e)})
            file = WORKSPACE / name / f"{name}.xlsx"
            if not file.exists():
                return self.reply(404, {"error": "No workbook yet for that company."})
            return self.reply(200, file.read_bytes(),
                              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              {"Content-Disposition": f'attachment; filename="{name}.xlsx"'})
        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        url = urlparse(self.path)
        # A custom header cannot be sent by another website without permission this server never gives
        if not self.local() or self.headers.get("X-Analysis-App") != "1" or url.path != "/upload":
            return self.reply(403, {"error": "forbidden"})
        query = parse_qs(url.query)
        company = query.get("company", [""])[0]
        file_name = Path(query.get("file", ["report.pdf"])[0]).name
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= MAX_BYTES:
            return self.reply(413, {"error": "Files up to 200 MB."})
        data = self.rfile.read(length)
        if not data.startswith(b"%PDF"):
            return self.reply(400, {"error": "Phase 1 reads annual report PDFs only."})
        with tempfile.TemporaryDirectory() as folder, self.lock:
            path = Path(folder) / "upload.pdf"
            path.write_bytes(data)
            try:
                return self.reply(200, analyse(company, path, file_name))
            except ValueError as e:
                return self.reply(400, {"error": str(e)})
            except PermissionError:
                return self.reply(400, {"error": "Close the Excel file for this company, then upload again."})
            except Exception as e:  # show the reason on the page rather than a silent failure
                return self.reply(500, {"error": f"{type(e).__name__}: {e}"})

    def log_message(self, *args):
        pass


def main():
    if len(sys.argv) > 2:
        for file in sys.argv[2:]:
            print(json.dumps(analyse(sys.argv[1], file, Path(file).name), indent=1))
        return
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    address = f"http://127.0.0.1:{PORT}/"
    print(f"Open {address}   (press Ctrl+C to stop)")
    threading.Timer(0.5, webbrowser.open, [address]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
