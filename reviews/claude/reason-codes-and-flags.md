Verdict: ready
Reviewed: c43a72c94e0d922225438338ac8f9bde7e222ca8

# Round 3, December 23, 2026

No Important findings. This round re-tests every Important finding from rounds 1 and 2 and reads the whole branch again. The brief and rules are the same as before: `CLAUDE.md`, the de-identifier and watched-folder sections of `README.md`, the four points in the review task, `.claude/agents/reviewer.md` and `reviews/README.md`. The diff touches nothing in `scripts/`, `.github/`, the reviewer file or `CLAUDE.md`. Every probe ran on made-up rows.

## Important

None.

## Nit

- `deidentify.py:104`, `README.md:170`: an age written `M94` stays, even beside typed words (`CO-45 pt M94` becomes `CO-45 M94`), and the leak check passes it. It has the shape of a real remark code, so the pattern can't tell them apart. The README says `94F` and `F94` go, and it should say `M94` stays. Dropping a bare M code of 90 or more from a cell that had other words removed would close it, at the cost of a few real codes.
- `deidentify.py:441`, `deid_watch.py:144`: a month and year (`03/1962`) doesn't stop either header test, so a headerless first line of `03/1962,Quorvel Priya,Jan,Insurance claim,Sample Plan B,Pending` is released. The README's list of date shapes doesn't include it, and the line falls in the gap the README describes (a name with no comma beside a word like claim). One more pattern for one or two digits, a separator and a 19xx or 20xx year would catch it.
- `deid_watch.py:135`: some real headers with a comma block the watched folder though the de-identifier passes them: `Modifier 1, Modifier 2`, `Diagnosis, Primary`, `Payer, Group`, `Provider, Rendering`, `Amount, Billed`, `Location, Facility`, `CPT, Mod`. `Dx1, Dx2` and `Patient Name (Last, First M.)` stop both. This is what's left of round 2's second nit. It fails safe.
- `deid_watch.py:46`: headers such as `Ins 1 Marital Status` and `Ins 1 Decision` read as a day and a month (1 Mar, 1 Dec) and block the watched folder. It fails safe.
- `deidentify.py:428`: a productivity export headed `Resource,Appointments,No Shows,Cancellations,New Pts,Est Pts,Collections` stops as naming no column. A few more words (appointments, pts, collections, resource) would fix it.
- `deidentify.py:437`, `deid_watch.py:142`: the leak check's street test misses `12-B Elm St`, `12 Oak Sq` and `12 Oak Loop`, which the de-identifier's catches. The other way round, the page and the script don't stop on a web link or an IP address in a header, and the leak check does.
- `deid_watch.py:133` and `:139`, `deidentify.py:103`: comments left over from earlier rounds. One says the same thing twice, and the date comment sits above the street pattern.

## Round 2's Important findings

- 1, the installer's own test: fixed. The inbox is aged with the file, and a new test runs the script's `--test` steps as written and gets a released copy.
- 2, names with a second comma, parentheses, quotes or another alphabet: fixed. Every shape listed now stops both header tests, and so do a semicolon, a backtick apostrophe and a no-break space. Through the watched folder, the shapes I ran were blocked and no part of the name reached the outbox or the log.
- 3, more full date shapes: fixed. All eight listed shapes stop both header tests, and so do `1962-Mar-14`, `1962MAR14`, `March the 14th, 1962` and dates with an en dash.

## Round 1's Important findings

All six are still fixed: a code column kept by hand is cleaned, two-word last names and suffixes stop the run, so do the other date formats, underscored and capitalized headers pass, Claim Adjustment Reason Code stays, and `94F` goes.

## Checked and fine

- `python3 -m pytest -q`: 650 passed in 79 seconds, none skipped, the page tests included. That matches the pull request.
- Page against script: 1,500 random made-up files with odd headers, code cells and hand choices. 526 ran and 974 stopped, with no difference in any output file or message. An earlier pass with invisible control characters in the cells (a next-line mark, a byte-order mark mid-row) differed on 21 files, only in whether that character was trimmed. That trimming is older than this branch.
- The leak check raised on none of the files it was run on.
- 29 made-up header rows in the style of common billing and practice systems, 24 rows each. 27 passed the whole run. One stopped (the fifth nit). One was blocked for a `Pt Resp` column by a leak-check rule this branch doesn't change.
- Shared codes: `Enc#`, `Enc #` and `ENC#` linked and `Encounter #` didn't. No raw visit number or typed name reached the outbox or the log. Each key held only its own rows at mode 600. When one of two files had no header row, it was blocked and the other kept codes of its own. The codes come from a shuffle by the system's random source, so nothing in a code points back to a visit number.
- A report with its header printed again and a printed-by footer passed, and neither the name in the footer nor its raw visit numbers came out.
- About 1,000 reason and remark header combinations are kept now that main dropped or coded, all cleaned to codes only. The ones that went from kept to dropped have an amount, ID or subscriber word beside the code word, as the README says.
- The header messages are fixed text and quote no cell.
- The diff and the commit messages hold no client names, private repo names, local paths or email addresses apart from the no-reply address in the attribution lines.

# Round 2, on 260682614359efbff0dfc14531abdabe55eb2df1 (changes needed)

This round covers what changed since f4cadf3, and re-tests round 1's six Important findings. The brief and rules are the same as in round 1. The diff still touches nothing in `scripts/`, `.github/`, the reviewer file or `CLAUDE.md`. Every probe ran on made-up rows.

### Important

**1. The installer's own test now fails.** `deid_watch.py:532`, `tools/install-deid-watch.sh:62`.

- `run_once` now returns early until the inbox folder has been unchanged for 20 seconds. `install-deid-watch.sh --test` makes a new inbox, copies the sample in, backdates only the file, and runs once. So nothing runs.
- Reproduced with the script's own `--test` steps on Linux: the outbox is empty, the last `cat` finds no report, and the script exits 1 before it deletes its temporary folder. main's watcher passes on the same folder.
- The README tells people to install with `--test`, and this change needs a reinstall, so the first thing the owner sees is a failure and no proof that the scrub works.
- Fix: backdate `$T/root/inbox` too, after the copy, or pass `--settle 0`. Add a test that runs those steps.

**2. Last, First names with a second comma, parentheses or quotes still get through both header tests.** `deidentify.py:433` (`COMMA_NAME`), `deidentify.html:525`, `deid_watch.py:133` (`COMMA_SHAPE`).

- Both patterns allow one comma and no parentheses or quotes. `Quorvel, Jr., Priya`, `Quorvel, Priya, Jr`, `Quorvel, Priya (Pri)` and `Quorvel, Priya "Pri"` pass both. So do `Quorvel; Priya`, ``O`Quorvel, Priya``, a no-break space after the comma, and names in another alphabet (`tokens` and `header_words` keep only a to z, so no word is left to test).
- Reproduced through the watched folder: a headerless first line of `"Quorvel, Jr., Priya",X1,Jan,Insurance claim,Sample Plan B,Pending` was released, with the name in the outbox. The second and third shapes did the same.
- This is the rest of round 1's finding 2, with the same narrow conditions. A suffix between commas is a normal way to print a name.
- Fix: drop the shape. Stop on any cell that has a comma or semicolon and a word no header rule knows, and count a word outside a to z as unknown. `Patient Name (Last, First)`, `Last, First, MI` and `City, State, Zip` have no unknown word, so they still pass.

**3. Some full dates still get through both header tests, and the README says any written shape stops.** `deidentify.py:435` (`HEADER_DATE`), `deidentify.html:527`, `deid_watch.py:46` and `:134`, `README.md:165`.

- `14MAR1962`, `14Mar62`, `14/Mar/1962`, `14.Mar.1962`, `Mar-14-1962`, `14th March 1962`, `1962.03.14` and `3 14 1962` all pass both.
- Reproduced through the watched folder: first lines holding `14MAR1962`, `14/Mar/1962` and `Mar-14-1962` were each released, with the full date and the name in the outbox.
- Round 1's shapes are fixed, but the brief, the README and the page all say "any written shape".
- Fix: match a month word next to a digit with any or no punctuation between them, and three groups of digits with any separator between them. Do it in all three files, since the leak check misses the same ones.

### Nit

- `deidentify.py:103`, `deid_watch.py:86`: an age written sex first still reads as a code. `CO-45 pt F94` keeps `F94`, and the leak check passes it. Real codes start with only a few letters (M, MA and N for remarks; A, B, D, P, W and Y for adjustments), so listing those would close it, except `M94`, which is a code shape. The same list would drop initials and an age, such as `JD94`.
- `deid_watch.py:132`: real headers with a comma block the watched folder though the de-identifier passes them: `Charges, Total`, `Date, Posted`, `Address, City`, `Diagnosis, Primary`, `Modifier 1, Modifier 2`, `Payer, Group`. A few more words in `COMMA_WORDS` would fix it (total, posted, address, diagnosis, modifier, group, paid, billed, allowed).
- `deidentify.py:477`: a headerless file whose lines are mostly numbers and dates never gets to the header test. It stops with "couldn't find the row of column headers", and the blocked report says only `stopped (ValueError)`. Nothing leaks, but the pull request says the report names the header problem in plain words, and this is a common shape.
- `deidentify.py:103`: `CO- 16` and `CO-16*` come out blank, and `CO -16` comes out as `CO`. The record counts the loss.
- `deidentify.py:435`: `Dx 1/2` and `Bal 12/31/2025` as headers now stop the scrub. That's safe, and the message mentions a date. The README names only month columns.
- `deid_watch.py:46`: the leak check's own test misses `3/14` and `3/14/'62`, which the de-identifier's test catches.

### Round 1's Important findings

- 1, a code column kept by hand: fixed. It's cleaned to codes only on the page and in the script, and the record says so.
- 2, a Last, First name with a space, suffix, curly apostrophe or header word: the listed shapes are fixed. Finding 2 above is what's left.
- 3, other date formats: the listed shapes are fixed. Finding 3 above is what's left.
- 4, ordinary headers blocked: fixed for underscores, capitals, camel case, `City, State Zip` and a reprinted numbered header.
- 5, Claim Adjustment Reason Code dropped: fixed, with `Claim Adj Reason Codes`, `Claim Reason Code` and `Payment Reason Code`.
- 6, an age over 89 in a code column: fixed for a letter after the number. The first nit is the sex-first form.

### Checked and fine

- `python3 -m pytest -q`: 577 passed in 79 seconds, none skipped, the page tests included. That matches the pull request.
- `python3 scripts/check_reviews.py` printed not ready, as it should while the verdict is changes needed.
- Page against script: 1,500 random made-up files with odd headers, code cells and hand choices. 852 ran and 648 stopped, and every output file and every message was the same. The leak check raised on none of the 852.
- Linked runs through the watched folder: `Enc#` and `Enc #` linked, no raw visit number reached the outbox or the log, and each key held only its own rows at mode 600. Two files led by `Claim Member #` weren't linked. When one of two files had no header row, it was blocked and the other kept codes of its own.
- A report with its header printed again on page two passes the whole run.
- The header messages are fixed text and quote no cell.
- The diff, the review and the commit messages hold no client names, private repo names, local paths or email addresses.

# Round 1, on f4cadf3b213794361f2361cb8273ab7d79738280 (changes needed)

Round 1, December 23, 2026. The brief is `CLAUDE.md`, the de-identifier and watched-folder sections of `README.md`, and the four points in the review task. The rules are `.claude/agents/reviewer.md` and `reviews/README.md`, since this repo has no `AGENTS.md` or `REVIEW.md`. The diff touches nothing in `scripts/`, `.github/`, the reviewer file or `CLAUDE.md`. Every probe ran on made-up rows, in process or with a temporary root and outbox. Sample data.

### Important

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

### Nit

- `deidentify.py:424`: `HEADER_WORDS` has no charges, payments, adjustments, dates, payers or visit. `Month,Charges,Payments,Adjustments` and `Visit,Dates,Patients,Procedures,Payers,Charges,Payments` both stop as having no header row.
- `deid_watch.py:141`: month columns (`Jan 26,Feb 26,Mar 26`) read as dates and block the run.
- `deid_watch.py:136`: a header that really ends in a number in parentheses, such as `CPT (1)`, loses it, so a header reprinted on page two no longer matches and the run is blocked.
- `deidentify.py:515`: `CO-16 3 14 62`, with no other word in the cell, keeps `3 14 62`. That follows the rule as written, since bare numbers can be codes, but the README could say so.
- `deidentify.py:841`: the date scrub runs before `codes_only`, so `CO-16/45` and `16/45` come out blank. The codes are lost, though the record counts the removals.
- `deid_watch.py:529` and `README.md`: the link is on the first coded column, whatever it is. Two files led by `MRN` were linked by patient, and the report still called them visit codes. Two practices' files dropped together would also be linked wherever their numbers happen to match. Say so, and say to drop one practice's files at a time.
- `deidentify.py:30`: one docstring line runs far past the file's line length.

### Pre-existing

- `deidentify.py:763` and `deid_watch.py:542`: the shuffle behind every code, shared or not, comes from a 32-bit seed. Someone who could recognize the raw row order could in principle try every seed and recover that order, though not the visit numbers. I didn't attempt it. A shuffle from `secrets` would remove the question in the watched folder.

### Checked and fine

- `python3 -m pytest -q`: 520 passed in 77 seconds, none skipped, the page tests included. That matches the pull request.
- `python3 scripts/check_reviews.py` said this review was missing before it was written, as it should. It can't print ok while the verdict is changes needed.
- The stop message is fixed text and quotes no cell, on the page and in the script. The branch's tests check that the blocked report quotes none either.
- `header_faults` runs before any other leak check and stops without quoting a header. The branch's tests cover short rows, and they pass.
- Shared codes: two linked files were both released, no raw visit number reached the outbox or the log, each key held only its own 24 rows at mode 600, and both records and reports said the codes are shared. The codes come from a shuffled order, not from the numbers.
- Six other made-up header rows in common billing styles (title case, run together, and short forms like `Enc Nbr` and `Svc Dt`) passed both tests.
