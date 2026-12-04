Verdict: ready
Reviewed: c5417750ede3e396ea9990a8e374d707f3f8a966

# Round 2, December 4, 2026

This round covers only commit `c541775`, which changes `payer_check.py`, `payer-check.html` and `tests/test_page.py`, and checks whether the round 1 Important finding landed. No gate file changed.

## Round 1 Important finding

1. **An off-format date of service stopped the whole run. Fixed.** `source_tag()` (`payer_check.py:619`) and `sourceTag()` (`payer-check.html:643`) now print the dates only when both ends of the period are exactly 8 digits, and print `dates of service unknown` otherwise, so the refusal in `to_csv`/`toCsv` fires only on a missing or wrong tag. I re-ran the round 1 test case on this head: the sample remits with one `DTM*472*260427`. The CLI now writes all three files tagged `dates of service unknown`. The page in Chrome returns the same tag and writes all its CSVs. The no-date case still writes every file on both. The new `tests/test_page.py:240` (`test_a_malformed_date_of_service_still_runs`) really changes the fixture (the period comes out as `20260110` to `260110`), would fail on round 1's code, and requires the page and CLI CSVs to be byte-identical.

## Important

None.

## Nit

1. **One bad date hides the whole date range.** When the earliest or latest date is off-format, every row says `dates of service unknown`, even though thousands of good dates give a range. Building the period from the 8-digit dates only (`payer_check.py:594`, `payer-check.html:625`) would keep the range. That would still need to match on both the page and the CLI.
2. **The new page test doesn't check for network requests.** `tests/test_page.py:249` opens the page and keeps `log`, but unlike the tests next to it, it never asserts `outside(log, url) == []`.

## What was checked

- `.venv/bin/python -m pytest -q` on `c541775`: `487 passed in 56.86s`, matching the count the thread reported.
- The two tag functions still match character for character, and the `SOURCE_TAG` pattern and the Premier text are unchanged.
- Privacy: the commit and its message hold no client or prospect name, private repo name, local path or private email address.

# Round 1, December 4, 2026

Verdict at the time: changes needed, on `64b5e461a3483bcf07624907facbbbccd4715d4a`.

Round 1, December 4, 2026. This round covers the one commit on the branch against main (pull request 37): `payer_check.py`, `payer-check.html`, `README.md` and three test files. No file in `scripts/`, `.github/`, `.claude/agents/reviewer.md`, `REVIEW.md` or `AGENTS.md` changed, so the review gate is untouched. The branch's merge base is main's head (`37b7596`), so nothing from main is missing. Read with `CLAUDE.md`, the project brief and the review rules.

## Important

1. **One off-format date of service now stops the whole run, on the page and in the CLI.** `payer_check.py:616` and `payer-check.html:641` slice the earliest and latest date of service into `YYYY-MM-DD` without checking that the value is eight digits, and `payer_check.py:684` and `payer-check.html:696` then refuse the table because the result doesn't match `SOURCE_TAG` (`payer_check.py:609`, `payer-check.html:639`). The date comes straight from `DTM*472`, `DTM*150` or `DTM*232` element 2 (or the first 8 characters of element 6), with no format check. Reproduced on a copy of the sample remits with one `DTM*472*20260427` changed to `DTM*472*260427` (one line out of thousands):
   - CLI on this branch: traceback, `ValueError: no source tag for these rows: '... dates of service 2026-04-27 to 2604-27-. Cost columns ...'`, and no file written.
   - CLI from main's `payer_check.py` on the same folder: writes all three files.
   - Page on this branch (`window.payerCheck.run` then `toCsv`, in Chrome): throws the same error. In the real page the run handler (`payer-check.html:739`) catches it, so the user sees `Stopped: no source tag for these rows: ...` and no results at all.
   The refusal was meant to stop a table with no tag, and here it fires on a tagged table whose date text is odd. A practice's real 835s from a payer that sends an off-format date would get nothing from the check, where main gave them full results. The fix is to build the period only from dates that are eight digits (a malformed date drops out of the range, or the period reads `unknown`), so the refusal fires only on a missing or wrong tag, and to add a test with one off-format date that runs both surfaces to completion.

## Nit

1. **The scope words name the fee schedule from the remits.** `source_tag()` (`payer_check.py:615` to `619`) decides "made-up 835 files and fee schedule" from the payer names alone. Sample remits run against a practice's own fee schedule would call that fee schedule made-up, and the reverse holds too. A rare mix, but the tag states it as fact.
2. **Anesthesia rows don't name the base units file.** The anesthesia tables and the anesthesia gap inside the `summary-by-payer.csv` cost columns also come from the base units CSV, and the tag names only "835 files and fee schedule".
3. **No test runs a no-date table through `to_csv`.** `tests/test_cli.py:155` checks that `source_tag` returns `dates of service unknown`, and `tests/test_cli.py:149` checks an empty table, but nothing writes rows with the `unknown` tag. It passes today (checked by hand: remits with every `DTM*472` and `DTM*232` removed write all three files, on both surfaces).

## Pre-existing

None found in the lines this change touches.

## What was checked

- **Tests.** `.venv/bin/python -m pytest -q` from the repo root on this head: `486 passed in 57.42s`, matching the description's count. That run includes `tests/test_page.py` (page CSVs byte-identical to CLI CSVs, zero network requests).
- **Page and CLI tags match.** The fixed text, the `SOURCE_TAG` pattern, `WRITEOFF_SOURCE`, the date formatting and the cost sentence are character-for-character the same in both files. The page tests compare `toCsv` against `to_csv` for every table on the default inputs (anesthesia edge cases, so `illustrative` and the Premier text) and on changed inputs (`hourly 45.5`, `writeoff_pct 12.5`, so `your figure`), and both pass. The same off-format and no-date inputs above gave the same result on both surfaces.
- **The Premier citation matches the page and the source.** The page (`payer-check.html:172`) and the README (`README.md:81`) already give the 46% as the rest of Premier's March 21, 2024 figure from hospitals and health systems on 2022 claims (54.3% of private-payer denials eventually paid). The new tag says `Premier, March 21, 2024, national, hospitals and health systems on 2022 claims`, the same source and population. Premier's post (https://premierinc.com/newsroom/blog/trend-alert-private-payers-retain-profits-by-refusing-or-delaying-legitimate-medical-claims, read December 4, 2026) is dated 3/21/24, says 54.3% of denials by private payers were ultimately overturned and paid, covers claims from January 1 to December 31, 2022, and drew 516 hospitals across 36 states, so "national" fits. The tag names the source in the same cell as the figure, as the brief asks of a vendor statistic.
- **No dates of service.** With every service and claim date removed, both surfaces tag `dates of service unknown`, the pattern accepts it, and all files are written.
- **Privacy.** The diff, the commit message, and the pull request title and body hold no client or prospect name, private repo name, local path or email address beyond GitHub and Anthropic no-reply addresses. The sample tag says "made-up practice" on every sample row. This file holds none of those either.
- **The pull request is a draft**, as the brief asks until the review says ready.
