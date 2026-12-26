# Company analysis (Phase 1)

On the website, open **Analyse**: the code below runs inside your browser and nothing needs installing.
The instructions here are for running it on your computer instead.

Reads annual report PDFs on your own computer, extracts the balance sheet, profit and loss and cash flow
statements (standalone and consolidated), checks that they add up and writes an Excel file that gives the
page of every figure. No AI model is used and nothing is uploaded anywhere.

## Set up once

```bash
py -m pip install -r analysis/requirements.txt
```

## Use

```bash
py analysis/app.py
```

A page opens in your browser. Enter the company name, choose one or more annual report PDFs and press Analyse.
Press Ctrl+C in the terminal to stop.

Upload several years under the **same company name** to line the years up and list restatements.
Extracted data and copies of the PDFs are kept in `analysis/workspace/`, which is not committed to Git.

## Reading the result

- **Reconciled**: every check that could be run passed. It is not a guarantee: a check cannot catch two
  errors that cancel out, or a wrong label beside a right number.
- **BLOCKED**: a check failed. Open the Reconciliation sheet and the pages it names. The cause can be the
  extraction or the report itself.
- **NOT EXTRACTED**: the statement was not found.

## What it cannot do yet

- Scanned (image only) reports
- Quarterly results, XBRL, segments, notes, related parties, pay
- Ratios and analysis (Phase 2 onwards)
- Lines worded differently between years appear as separate rows
- Banks and insurers have not been tested

## Tests

```bash
py -m unittest discover analysis/tests
```

```bash
py analysis/tests/accuracy.py path/to/SAIL-annual-report-2025-26.pdf
```
