Verdict: changes needed
Reviewed: f4cadf3b213794361f2361cb8273ab7d79738280

Round 1, December 23, 2026. The brief is `CLAUDE.md`, the de-identifier and watched-folder sections of `README.md`, and the four points in the review task. The rules are `.claude/agents/reviewer.md` and `reviews/README.md`, since this repo has no `AGENTS.md` or `REVIEW.md`. The diff touches nothing in `scripts/`, `.github/`, the reviewer file or `CLAUDE.md`. Every probe ran on made-up rows, in process or with a temporary root and outbox. Sample data.

## Important

**1. Keeping a reason code column by hand now passes typed names straight through.** `deidentify.py:841` and `:757`, `deidentify.html:825` and `:769`.

- `codes_only` runs only when the column's reason is `CODES_ONLY`. A hand choice changes the reason to `set by hand`, so it's skipped. The column is now kept by default, so `scan` is false too, and the name check that hand-kept columns get is also skipped.
- Reproduced with `Rsn Cds/Remarks` holding `CO-97 per Zorvia Quellwright` and `--keep "Rsn Cds/Remarks"`: the copy holds the name, and the record says only "kept. Set by hand."
- On the page, `run` with the same override also leaves the name in the copy. Setting the column's menu to Drop and back to Keep is enough to set that override.
- This is new on this branch. On main the same `--keep` ran the name check, and the name was replaced.
- Fix: decide `codes_only` from the header's own classification, not from the reason after overrides, in both files, with a test for the hand-kept case.

**2. A Last, First name with a space in the last name gets through both header tests.** `deidentify.py:431`, `deidentify.html:524`, `deid_watch.py:142`.

- Both patterns allow no space before the comma. A headerless first line of `"De La Quorvel, Priya",X1,Jan,Insurance claim,Sample Plan B,Pending` was released by the watched folder, with the patient's name in the outbox record as a column name.
- The same happens with `Quorvel Zorvia, Priya`, `Quorvel Jr., Priya`, `Quorvel , Priya` and a curly apostrophe (`O’Quorvel, Priya`). Two-word last names are common.
- `Price, Priya` also gets through both, because `price` counts as a column word. `Day, Priya` gets through the page and the script, and only the leak check stops it.
- The README's known gap covers a first line that trips "nothing else on that list", and a Last, First name is on that list, so this isn't the documented gap.
- It takes a first line with no recognized date, no five-digit number and no value repeated below it, so it's most likely in a short file.

**3. The page and the script miss common date formats in the header test.** `deidentify.py:452` (`data_like`), `deidentify.html:534` (`dataLike`).

- The test uses `parse_date`, which reads only 3/14/2026, 3-14-26 and 2026-03-14 shapes, and only when the date fills the cell. `14-Mar-26`, `Mar 14, 2026`, `2026/03/14` and `DOB 3/14/62` all pass it.
- Reproduced on the page: a first line of `Quorvel Priya,X1,14-Mar-26,Insurance claim,...` ran, and the record held the name and the full date.
- The leak check stops those four, but the page has no leak check. `3.14.2026` gets through both.
- `DATES_IN_TEXT` in the same file already matches the first four.

**4. The leak check blocks ordinary exports with real headers.** `deid_watch.py:126` (`HEADER_TERM`) and `:131` (`header_faults`).

- The headers are lowercased and matched on `\b`, which doesn't split at an underscore or a capital letter. So `encounter_id,date_of_service,patient_name,cpt_code,payer_name,billed_amount,paid_amount` counts as naming no column, and the run is blocked. So are the same headers in capitals (`CLAIM_ID,SERVICE_DATE,...`) and in camel case (`EncounterId,DateOfService,...`).
- The de-identifier passes all three, and main's leak check passed the first. Every such file would now go to quarantine with a report saying its header row is a line of data.
- A real `City, State Zip` header blocks too, because it reads as a Last, First name and the list has no city, state or zip.
- `header_words` in the same file already splits at underscores and capitals.

**5. The standard name for these codes, Claim Adjustment Reason Code, is now dropped.** `deidentify.py:226`, `deidentify.html:331`.

- The new rule steps aside for any ID or amount word, and the next line then drops the column as free text. `claim` is an ID word, so `Claim Adjustment Reason Code`, `Claim Adj Reason Codes` and `Claim Reason Code` drop. `Payment Reason Code` drops on its amount word.
- Main kept `Claim Adjustment Reason Code`, `Claim Adj Reason Code`, `Claim Reason Code` and `Payment Reason Code`, so this is a regression, and it's the opposite of what the change is for.
- The README says a header with such a word "follows those rules instead". These don't. They fall to the free-text rule.

**6. An age over 89 stays in a reason code column.** `deidentify.py:102` (`CODE_TOKEN`), `deidentify.html:244`, `deid_watch.py:85` (`REASON_CODE`).

- Both patterns allow a letter after the digits, so `CO-45 pt 94F` becomes `CO-45 94F` and `CO-45 pt 94y` becomes `CO-45 94Y`. The leak check passes and the copy is released. Ages over 89 are a Safe Harbor identifier.
- The branch's own test covers `pt is 94 yo`, which is one keystroke away.
- None of the code shapes the README lists (CO-16, PR 1, N290, MA130) ends in a letter, so dropping the trailing `[A-Z]?` from both patterns closes it.

## Nit

- `deidentify.py:424`: `HEADER_WORDS` has no charges, payments, adjustments, dates, payers or visit. `Month,Charges,Payments,Adjustments` and `Visit,Dates,Patients,Procedures,Payers,Charges,Payments` both stop as having no header row.
- `deid_watch.py:141`: month columns (`Jan 26,Feb 26,Mar 26`) read as dates and block the run.
- `deid_watch.py:136`: a header that really ends in a number in parentheses, such as `CPT (1)`, loses it, so a header reprinted on page two no longer matches and the run is blocked.
- `deidentify.py:515`: `CO-16 3 14 62`, with no other word in the cell, keeps `3 14 62`. That follows the rule as written, since bare numbers can be codes, but the README could say so.
- `deidentify.py:841`: the date scrub runs before `codes_only`, so `CO-16/45` and `16/45` come out blank. The codes are lost, though the record counts the removals.
- `deid_watch.py:529` and `README.md`: the link is on the first coded column, whatever it is. Two files led by `MRN` were linked by patient, and the report still called them visit codes. Two practices' files dropped together would also be linked wherever their numbers happen to match. Say so, and say to drop one practice's files at a time.
- `deidentify.py:30`: one docstring line runs far past the file's line length.

## Pre-existing

- `deidentify.py:763` and `deid_watch.py:542`: the shuffle behind every code, shared or not, comes from a 32-bit seed. Someone who could recognize the raw row order could in principle try every seed and recover that order, though not the visit numbers. I didn't attempt it. A shuffle from `secrets` would remove the question in the watched folder.

## Checked and fine

- `python3 -m pytest -q`: 520 passed in 77 seconds, none skipped, the page tests included. That matches the pull request.
- `python3 scripts/check_reviews.py` said this review was missing before it was written, as it should. It can't print ok while the verdict is changes needed.
- The stop message is fixed text and quotes no cell, on the page and in the script. The branch's tests check that the blocked report quotes none either.
- `header_faults` runs before any other leak check and stops without quoting a header. The branch's tests cover short rows, and they pass.
- Shared codes: two linked files were both released, no raw visit number reached the outbox or the log, each key held only its own 24 rows at mode 600, and both records and reports said the codes are shared. The codes come from a shuffled order, not from the numbers.
- Six other made-up header rows in common billing styles (title case, run together, and short forms like `Enc Nbr` and `Svc Dt`) passed both tests.
