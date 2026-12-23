---
name: verify
description: Prove a change to the payer check, de-identifier, P&L normalizer, hands-off scrub or demos works before calling it done. Use after any change to a page, a script, sample data or tools, and before opening or updating a pull request.
---

# Verify the tools

Use the sample data only. Never open, list or test with a real export, and stay out of `~/PHI-Work`.

## 1. Run the tests

Once per checkout:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m playwright install chromium
```

The files don't depend on each other. Run these side by side:

```bash
.venv/bin/python -m pytest -q tests/test_page.py tests/test_cli.py tests/test_anesthesia.py
```

```bash
.venv/bin/python -m pytest -q tests/test_deidentify.py tests/test_deid_watch.py
```

```bash
.venv/bin/python -m pytest -q tests/test_pnl_normalizer.py
```

A skipped page test isn't a pass. It means the browser isn't installed.

## 2. Use the page you changed

Open the file itself in a browser, choose its sample files and run it:

| Page | Sample files | Answer key |
| --- | --- | --- |
| `payer-check.html` | `sample-data/835` and `sample-data/fee-schedule.csv` | `sample-data/answer-key.json` |
| `payer-check.html`, anesthesia | `sample-data/anesthesia/835`, `fee-schedule.csv` and `base-units.csv` beside it | `sample-data/anesthesia/answer-key.json` |
| `deidentify.html` | `sample-data/deid/sample-cpt-payment-report.xlsx` | None. Read the record file |
| `pnl-normalizer.html` | Every CSV in `sample-data/pnl` | `sample-data/pnl/answer-key.json` |

- The Sample data label shows wherever that tool prints one.
- The Network panel stays empty from the click to the last save.
- The page reads well at 390px wide and at desktop width.
- Give it a wrong file once. The message says what to do next and quotes nothing from the file.

## 3. Changed a rule? Change both copies

Each page and its script share one logic. Change them together, then add a sample row that the old rule got wrong. For the de-identifier, also check whether the leak check in `deid_watch.py` would have caught the mistake alone. If not, fix that separately and don't share code between them.

## Done means

- Every test file ran with nothing skipped, and its summary line is pasted.
- The changed page was used by hand with its sample.
- `docs/SECURITY.md` still tells the truth.
- Anything you couldn't check is named, with why.
