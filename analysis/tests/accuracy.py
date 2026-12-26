"""Field-by-field accuracy against a hand-typed answer sheet.

    python analysis/tests/accuracy.py path/to/SAIL-annual-report-2025-26.pdf
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from fa.extract import extract  # noqa: E402


def main(pdf):
    answers = json.loads((HERE / "answers_sail.json").read_text(encoding="utf-8"))
    statements = {(s.kind, s.basis): s for s in extract(pdf)[0]}
    right = total = 0
    for page in answers["pages"]:
        rows = [r for r in statements[(page["kind"], page["basis"])].rows if r.page == page["page"] and r.label]
        position = 0
        for wanted, *values in page["rows"]:  # answers are in page order, so search forward
            match = next((i for i in range(position, len(rows)) if wanted.lower() in rows[i].label.lower()), None)
            total += 2
            if match is None:
                print("MISSING", page["page"], wanted)
                continue
            position = match + 1
            for got, value in zip(rows[match].values, values):
                if got is not None and abs(got - value) < 0.005:
                    right += 1
                else:
                    print("WRONG", page["page"], wanted, "expected", value, "got", got)
    print(f"{right} of {total} fields correct")
    return right == total


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1]) else 1)
