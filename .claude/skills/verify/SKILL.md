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

A skip isn't a pass. It means a package from `requirements-dev.txt` isn't installed. A missing browser shows as an error.

## 2. Use the page you changed

Open the file itself in a browser, choose its sample files and run it. Many agent browsers won't open a file from disk, so use the Playwright in `.venv`:

| Page | Sample files | Answer key |
| --- | --- | --- |
| `payer-check.html` | `sample-data/835` and `sample-data/fee-schedule.csv` | `sample-data/answer-key.json` |
| `payer-check.html`, anesthesia | `sample-data/anesthesia/835`, `fee-schedule.csv` and `base-units.csv` beside it | `sample-data/anesthesia/answer-key.json` |
| `deidentify.html` | `sample-data/deid/sample-cpt-payment-report.xlsx`, and `sample-data/deid/sample-remit.835` for an 835 change | None. Read the record file |
| `pnl-normalizer.html` | Every CSV in `sample-data/pnl`, with NPs and PAs set to 5.5 and family name `Samplefam` | `sample-data/pnl/answer-key.json` |

- The payer check's results show the Sample data label. The other two tools don't have one.
- The Network panel stays empty from the click to the last save.
- The page reads well at 390px wide and at desktop width.
- Give it a wrong file once. The message never quotes a patient. The payer check's rates errors quote headers and cells today, so report that as known and don't add another.
- For the de-identifier, also give it the sample CSV with its first four lines (two title lines, a blank line and the header row) taken off, as `tail -n +5` leaves it. It has to stop with the fixed message about column names, quoting nothing.

For a demo, open it and press every button. For the hands-off scrub, run it in a temporary folder and read all three files it leaves:

```bash
T=$(mktemp -d) && mkdir -p "$T/root/inbox" && echo test > "$T/root/ARMED" && cp sample-data/deid/sample-cpt-payment-report.csv "$T/root/inbox/" && python3 deid_watch.py run-once --root "$T/root" --outbox "$T/outbox" --settle 0 && ls "$T/outbox"
```

For an 835 change, run it once more with `sample-data/deid/sample-remit.835` in the inbox: it must pass, with four `remittance file` checks in the report. Then run it twice more in fresh folders: once with that headerless copy in the inbox, which must leave only a `-BLOCKED.txt` that names the header problem, and once with two copies of the sample under different names moved in together, whose leak-check reports must both say the visit codes are shared.

Always pass `--root` and `--outbox`, and never run the installer to test a change.

## 3. Changed a rule? Change both copies

Each tool's page and script share one logic (the demos have no script). Change them together, then add a row that the old rule got wrong in the matching `tools/make_*.py`, and rebuild the sample and its answer key. For the de-identifier, also check whether the leak check in `deid_watch.py` would have caught the mistake alone. If not, fix that separately and don't share any more code between them.

## Done means

- Every test file ran with nothing skipped, and its summary line is pasted.
- The changed page was used by hand with its sample.
- `docs/threat-model.md` still tells the truth.
- Anything you couldn't check is named, with why.
