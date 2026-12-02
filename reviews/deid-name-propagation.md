Verdict: changes needed
Reviewed: 941dd3449e0a6b55cf760de2f880d9a561ebafa8

Round 1, December 2, 2026. The brief is `CLAUDE.md` with `reviews/README.md`, and the review rules are the public starter's `REVIEW.md`. Both were read. The diff against main is one commit. It touches `README.md`, `deid_watch.py`, `deidentify.html`, `deidentify.py`, `tests/test_deid_watch.py` and `tests/test_deidentify.py`, and nothing in `scripts/`, `.github/` or the reviewer file. Every probe ran on made-up rows, in process or with a temporary root and outbox. Sample data.

What holds: a name from another row is hidden in text kept by hand, a full name from a single name column is hidden in payer and provider cells, the planted traps in the audit are replaced, the page and the script write the same bytes, and the key stays out of the outbox on a passing run. Six findings block the merge. Two are leaks that the watcher passes, two take payer, code or provider values out of ordinary cells, one blocks clean files that main passes, and one is wording in the README, page and record.

## Important

1. **A file with separate first and last name columns gets no full-name protection, and the watcher releases it.** `deidentify.py:661-665`, `deidentify.html:711-716`, `deid_watch.py:255-261`.
   - The file: headers `Enc#,First Name,Last Name,Payer Name,Enc Referring,DOS,Pay Amt`, 24 rows, four made-up patients. One patient's rows have `QUELLWRIGHT ZORVIA` as the payer, and another's have `Dr. Ambrel Tavisholt` as the referring provider. Both are patients on other rows.
   - The copy keeps `QUELLWRIGHT ZORVIA` and `Dr. Ambrel Tavisholt` as typed. With one `Patient Name` column the same rows give `[name] [name]` and `Dr. [name] [name]`.
   - Under the system Python 3.9.6, with a temporary root and outbox, the watcher passed the file and put the copy in the outbox. Its report read `PASS  names: no full name from a raw name column appears anywhere in the copy (0 names checked)`.
   - The record for that run says "A full name from the file's name columns, two of its words side by side, became [name] in every kept column" (`deidentify.py:790`, `deidentify.html:812`). `README.md:171` and the page (`deidentify.html:180`) say the same of any file with a column of names.
   - Why: the pairs are built from the words of one cell. A cell holding one word gives no pair, and the watcher skips any name cell with fewer than two distinct words.
   - To fix: pair the words across one row's name columns, in the script, the page and the watcher, and add a split-column file to the tests and the parity cases.
   - Related, and stated in the README as "side by side": with a word between that the name column doesn't hold (`Zorvia Marie Quellwright` in a payer cell), the cell stays and the watcher passes. The watcher could fail on two words of one name anywhere in a cell.

2. **The watcher's new name check blocks clean copies that main passes.** `deid_watch.py:235-236`, `deid_watch.py:255-261`.
   - The new check takes its pairs from every removed column whose header has patient, guarantor, insured, subscriber, holder, responsible or name in it, and subtracts nothing. Many of those columns hold no names.
   - `Patient City` holding `Sample Springs`, beside a kept `Location` of `Sample Springs Clinic`: FAIL on all 24 rows, and the run is blocked under Python 3.9. The copy holds no name.
   - `Patient Type` holding `New Patient`, beside a kept `Visit Type` of `New Patient Visit`: blocked the same way.
   - Main's watcher passes both files. The report line and `README.md:199` call the source "a raw name column", and neither the README nor the description names this cost.
   - To fix: feed the check only from columns of names (a name word in the header, or cells that read as names), and keep city, address, type, status and similar person columns out of it.
   - A narrower block of the same kind: when a removed column holds the word address (a dropped note that says `address on file`) and a kept cell held a street address, the raw-value check (`deid_watch.py:160-175`) fails on the `[address]` the de-identifier wrote. The same probe with phone, number or email in the note and a phone number, a long number or an email in the kept cell fails the same way on this branch and on main, so those three are Pre-existing. Leaving the replacement words out of that check would close all four.

3. **The name pairs take payer, plan and facility names out of every row when a name column holds an organization or a joining word.** `deidentify.py:661-665`, `deidentify.py:686-687`, `deidentify.html:711-716`, `deidentify.html:732`.
   - A pair is any two words of one name cell, in either order, joining words included.
   - `Employer Name` holding `State of Texas` on any row: the README's own payer example `Sample Health of Texas` becomes `Sample Health [name] [name]` on every row.
   - `Responsible Party` holding `SAMPLE HEALTH PLAN` on some rows: every `Payer Name` cell in the file becomes `[name] [name] [name]`.
   - `Guarantor Name` holding `WORKERS COMP` on some rows: `SAMPLE WORKERS COMP FUND` becomes `SAMPLE [name] [name] FUND`.
   - A patient named `De La Zorvia, Quenna`: a facility of `Clinica De La Sample` becomes `Clinica [name] [name] Sample`.
   - The watcher passes all four, and main kept these cells whole. It errs on the safe side, so this is about what a payer check needs, not a leak. `README.md:171` says only that a single word of a name stays.
   - To fix, three parts:
     - Build no pairs from employer columns. `deidentify.py:97` already sets employer aside, but `name_header` lets `Employer Name` feed through its name-word branch at `deidentify.py:421`.
     - Stop a joining word from `CONNECTORS` (`deidentify.py:105`) from making a hit on its own, and let joining words sit between the two matched words, as initials do, in the script, the page and the watcher. Dropping the connector pairs alone would open a leak: today `QUENNA DE LA ZORVIA` in a payer cell becomes `[name] [name] [name] [name]` only because each neighbouring pair hits, and it has to keep doing so.
     - Say in the README and the record that an organization typed into a name column hides its words in payer cells.

4. **The street rule replaces a procedure code and its description, and a provider cell, when a short street word follows.** `deidentify.py:135-138`, `deidentify.py:144`, `deidentify.html:284-285`.
   - The rule reads a number, one to four words and a street word in any case, and `ct`, `ln`, `dr`, `st`, `pl` and `way` are street words.
   - In a `Procedure` column, kept by default: `76497 UNLISTED CT PROCEDURE` becomes `[address] PROCEDURE`. At the cell level, `71271 LOW DOSE CT LUNG SCREEN`, `78815 PET CT SKULL TO THIGH`, `75571 CARDIAC CT CALCIUM SCORE` and `38792 SENTINEL LN INJECTION` lose the code the same way. `77014 CT SCAN FOR THERAPY GUIDE` stays, since CT follows the number directly, and so does a code with a dash after it.
   - In a `Rendering Provider` column: `1042 SAMPLE PROVIDER DR` becomes `[address]`.
   - In a `Location` column: `100 Sample St Office` and `200 Sample Ave Office` both become `[address] Office`, so two sites read as one.
   - The watcher passes each of those three files. The record counts the street addresses replaced and says nothing else.
   - The watcher's own street pattern (`deid_watch.py:50-52`) matches the same raw cells, and more. With a dash after the code (`76497 - UNLISTED CT PROCEDURE`, `71271 - LOW DOSE CT LUNG SCREEN`) the de-identifier leaves the cell as typed, and the watcher fails 12 of 24 rows on its street check and blocks the run. Main passes that file.
   - To fix, one of: leave the rule off in columns whose header names a code or procedure, require a capital and lowercase shape or an address ending for the two- and three-letter street words, or don't read a number that opens a cell in a code column as a house number. Change the watcher's pattern with it. Narrowing the de-identifier alone would leave these cells in the copy for the watcher to block. Add the cells above as guards on both sides.

5. **A labeled name can leave the surname in the copy, and the watcher passes it.** `deidentify.py:183-185`, `deidentify.html:301-303`.
   - In a `Payer Name` cell, full run, watcher PASS on each:
     - `Signature: Z.Quellwright` becomes `Signature: [name]Quellwright`, and `Signature: Zorvia M.Quellwright` gives the same. An initial's period with no space after it ends the match.
     - `Patient: Zorvia de la Quellwright` becomes `Patient: [name] de la Quellwright`. A lowercase joining word ends the match.
     - `Name: Quellwright , Zorvia` becomes `Name: [name] , Zorvia`. A space before the comma ends the match.
     - `Patient: Zorvia Maria Ilse Quenna Quellwright` becomes `Patient: [name] Quellwright`. The README states the four-word limit, and the record doesn't.
   - With a no-break space after the colon the label rule replaces nothing, so a labeled name that isn't in the file's name columns stays.
   - The record says "Capitalized words after a person label (Patient:, Name:, Signature: and the like) became [name] in every kept column" (`deidentify.py:792`, `deidentify.html:813`). In a column kept by hand the capital-word rule catches the leftover word (a kept `Notes` gives `Signature: [name][name]`), unless the column is named for a payer or a code, where that rule is off (a kept `Payer Desc` gives `Signature: [name]Pirrowyn` and `Patient: [name] de la Pirrowyn`). In a column kept by default nothing does.
   - To fix: let a word follow an initial's period directly, allow the `CONNECTORS` words between capitalized words, allow spaces before the comma, read a no-break space as a space, and have the record state the limit that remains.

6. **The README, the page and the record say street addresses are replaced, and many are not.** `README.md:171`, `deidentify.html:180`, `deidentify.py:799`, `deidentify.html:817`.
   - Every record now says "Street addresses and PO boxes typed inside kept text are replaced." The README says "street addresses with a house number", and the page says "street address".
   - The rule needs one of 27 street words after one to four plain-letter words. These stay as typed, and the watcher passes them: `500 Broadway`, `12 Oak Loop`, `88 Sample Plaza`, `4500 Highway 6`, `1234 Avenue of the Samples`, `1234-B Elm St` and `Post Office Box 4471`.
   - These are cut short: `1234 Elm Street, Sampleton, TX 78000` becomes `[address], Sampleton, TX 78000`, with the city and ZIP left in a column kept by default. `1234 Elm Street Apt. 4B` becomes `[address] Apt. 4B`, and `1234 1/2 Elm St` becomes `1234 1/[address]`.
   - A street name with an accent (`1234 Peña Street`) stays in the copy, and there the watcher blocks the run.
   - The description's "Still open" says an address with no street word isn't caught. The README, the page and the record don't.
   - To fix: say in all three that the rule needs a house number and a street word such as Street, Ave or Rd, that a city, state and ZIP after it stay, and that other addresses need a look before sending.

## Nit

1. **The key test checks a blocked run by file name only.** `tests/test_deid_watch.py:388`. With the watcher changed, in a scratch copy, to write the key into the outbox on a blocked run under a name without "key" in it, the test passes. The same change on a passing run fails the test, as it should. Give the blocked half the same content check.
2. **The label rule replaces words that aren't names.** `deidentify.py:184`. `Plan Name: Sample Gold PPO` becomes `Plan Name: [name]`, `PT: Therapeutic Exercise` becomes `PT: [name]`, `Insured: Self` becomes `Insured: [name]` and `Patient: Paid in full` becomes `Patient: [name] in full`. The guard test covers the lowercase `Patient: paid in full` only. It errs on the safe side, and the README could say so.
3. **Two docstrings still describe the old rule.** `deidentify.py:410` and `deidentify.py:530-531` say a column kept by hand loses the row's patient name. It now loses every name in the file's name columns.
4. **Three points in the description.** The 28 new tests give `15 failed, 13 passed` against main's code, not 14 passed. "The key kept out of the outbox" is listed under "each red first", and that test passes on main, which already kept the key out. The evidence line names a billing product, where the task behind this change asks for every case to be described generically.
5. **A sentence in the README now points at the wrong one before it.** `README.md:165`. "A narrow file whose footer fills half its columns is stopped the same way" now follows the sentence about a line left out with the run passing. Move it up beside the sentence about the check stopping the run.

## Pre-existing

- **The Unicode tables differ between the system Python and the page.** `deidentify.py:172`. A capital letter added to Unicode after version 13 isn't a capital to Python 3.9.6: `Patient: Ꟁorvia Quellwright` is unchanged there and becomes `Patient: [name]` on the page and under Python 3.14. The script's own docstring names this gap for letters (`deidentify.py:158-160`), and it now reaches the new capitals class, so the installed watcher and the page can differ on such a name.
- **A single word of a name in a kept payer or provider cell passes the watcher**, since its older name check subtracts every word that a kept column holds. `deid_watch.py:241-242`. The description lists it under "Still open".

## Checks

- `python -m pytest -q tests/` gave `372 passed`, which matches the description. `test` and `licenses` pass on the head commit.
- Red first: the new tests against main's code gave `15 failed, 13 passed` (the fourth Nit). The 15 failures are the tests for the new rules. The 13 that pass are the traps main already covered, the two guards and the key test.
- The rewritten README sentence about lines left out (`README.md:165`) matches the check at `deid_watch.py:285-288`. With 30 full rows under ten headers, three lines holding only a visit number, a payer and a code were left out and the watcher passed. Three lines holding only a date, an amount and a source were left out and the watcher blocked the run.
- Page against script at this commit: 360 generated files, with labels, addresses, initials, particles, Cyrillic, decomposed accents and three sets of column choices, were byte-identical in an installed Chrome.
- Under the system Python 3.9.6 with a temporary root and outbox, four files went through the watcher, and no key reached the outbox:
  - The sample and the description's across-rows file passed.
  - The split-column file passed, which is the first Important finding.
  - The `Patient City` file was blocked, which is the second.
- The script gave the same output under Python 3.9.6 and 3.14 on 69 label, address and code cells.
- The changed lines of the README and the page, and the description, have no em dash, en dash or semicolon in prose.
- `python3 scripts/check_reviews.py` printed the missing-review message before this file was written, and prints the not-ready message with it in place.
