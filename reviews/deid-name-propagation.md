Verdict: changes needed
Reviewed: 71d9b21f5d00a09b0262a45dfec9c74a169a5015

Round 2, December 2, 2026. Round 1 read `941dd34`, and its text is in the branch history at `7603c5f`. This round covers the one commit since, `71d9b21`. Outside `reviews/` it touches `README.md`, `deid_watch.py`, `deidentify.html`, `deidentify.py`, `tests/test_deid_watch.py` and `tests/test_deidentify.py`, and nothing in `scripts/`, `.github/` or the reviewer file. The brief and the review rules are the ones round 1 read. Every probe ran on made-up rows, in process or with a temporary root and outbox. Sample data.

All six round 1 findings were acted on, and four are closed outright. Two of the fixes opened something new, and both block the merge. The first follows a fix line this review wrote in round 1, and that line was wrong.

## Round 1 findings, state now

- **Important 1, separate first and last name columns. Fixed.** The split-column file gives `[name] [name]` as the payer and `Dr. [name] [name]` as the referring provider. Under the system Python 3.9.6 with a temporary root the watcher released it with "4 names checked", and the outbox held none of the planted names. `Zorvia Marie Quellwright` becomes `[name] Marie [name]`, and the watcher now fails on two words of one row's names anywhere in a cell.
- **Important 2, clean copies blocked by the watcher. Fixed for the files round 1 named.** The `Patient City` and `Patient Type` files pass, and so do the four probes where a removed note says address, phone, number or email. The new header rule that did this misses many columns of names, which is the second finding below.
- **Important 3, name pairs taking payer names. Fixed for employer columns, disclosed for organizations as the builder chose.** `Sample Health of Texas` and `Clinica De La Sample` stay. A `Responsible Party` that holds a plan still turns the payer cells into `[name] [name] [name]`, and `README.md:171` and the record now say so. The joining word part went too far, which is the first finding below.
- **Important 4, the street rule taking codes and provider cells. Fixed for short street words.** `76497 UNLISTED CT PROCEDURE`, `38792 SENTINEL LN INJECTION`, `1042 SAMPLE PROVIDER DR` and `100 Sample St Office` stay, and the file with a dash after the code passes the watcher. One Nit is left, below.
- **Important 5, labeled names leaving the surname. Fixed.** Every round 1 cell now gives `[name]` alone: the initial with no space, the lowercase joining word, the space before the comma, the fifth word and the no-break space. A seventh word stays, and the README and the record say so.
- **Important 6, the address wording. Fixed.** The README, the page and the record name the house number and street word the rule needs, where it runs, and what stays. `1234-B Elm St`, `1234 1/2 Elm St`, `12 Oak Loop`, `Post Office Box 4471` and `Apt. 4B` are now replaced in a payer cell.
- **Nits.** The key test now fails when a blocked run writes the key to the outbox under another name. The two docstrings, the three points in the description and the README sentence order are fixed. The label rule replacing a non-name is disclosed in the README and under "Still open".

## Important

1. **A person whose name is or holds a joining word gets no full-name protection, and the watcher passes it.** `deidentify.py:678`, `deidentify.py:520`, `deidentify.html:721`, `deidentify.html:593`, `deid_watch.py:262-265`.
   - The fix for round 1's third finding leaves every word in `CONNECTORS` (`deidentify.py:106`) out of the pairs, and the watcher subtracts the same 19 words. Several are ordinary surnames and given names: Das, Le, Van, De, La, Du, Da, Di, Dos.
   - One `Patient Name` column, with another row's referring provider cell holding the name:
     - patient `Das, Zorvia`, cell `ZORVIA DAS`: stays.
     - patient `Le, Van`, cell `VAN LE`: stays.
     - patient `Le, Zorvia`, cell `LE ZORVIA`: stays.
     - patient `De, Zorvia`, cell `Dr. Zorvia De`: stays.
   - The watcher passes each file. The round 1 head replaced all four.
   - With `First Name` of `Zorvia` and `Last Name` of `Das`, a payer cell of `DAS ZORVIA` stays and the watcher passes.
   - The record for these files says a full name "became [name] in every kept column" (`deidentify.py:804`, `deidentify.html:819`). `README.md:171` says a joining word never makes a pair, and doesn't say whose names that leaves in the copy.
   - Where it came from: round 1 said to stop a joining word from making a hit on its own and to let joining words sit between the matched words. The commit did that. The line should have been narrower.
   - A rule that holds, tried in a scratch copy of the script and the watcher:
     - Keep joining words as name words. Make every pair of one row's name words except a pair of two joining words. When a row's names are nothing but joining words (`Le, Van`), pair those too.
     - In `full_names`, read a joining word like any other word.
     - In the watcher, fail a cell that holds two words of one row's names when at least one isn't a joining word, or when that row's names are all joining words.
   - Guard cells, each checked with that rule in place:
     - Replaced: `ZORVIA DAS`, `VAN LE`, `LE ZORVIA`, `Dr. Zorvia De`, and `QUENNA DE LA ZORVIA` for a patient named `De La Zorvia, Quenna`. The last becomes four `[name]`, so the case at `tests/test_deidentify.py:1036` that expects `[name] DE LA [name]` changes.
     - Kept: `Clinica De La Sample` for that same patient, `Sample Health of Texas` beside an employer of `State of Texas`, and `SAMPLE BLUE CROSS PLAN` beside a patient named Cross.
     - With the de-identifier's name rule switched off, the watcher blocked every cell in the first list and passed every cell in the second.
     - The other 284 script and watcher tests passed with it. The page needs the same change, and the guards belong in the script tests, the parity cases and the watcher tests.

2. **The watcher's new header rule reads no names from many columns of names, five of which the round 1 head checked.** `deid_watch.py:58-61`, `deid_watch.py:266`.
   - The check reports "0 names checked" and passes for each of these headers:
     - split columns: `first_name` and `last_name`, `PatientFirstName` and `PatientLastName`, `FName` and `LName`, `Pt First` and `Pt Last`, `First` and `Last`.
     - single columns: `Member Name`, `patient_name`, `PatientName`, `Pat Name`, `Client Name`.
   - Nothing leaks from these files today. The de-identifier reads every one of these headers as a name column and replaces the full name in the payer cell. Only the second check is blind.
   - The evidence is the suite's own method: with the de-identifier's name rule switched off, `QUELLWRIGHT ZORVIA` in a payer cell passes the watcher under each header above. Under `First Name` and `Last Name`, `Patient Name`, `Patient` and `Insured Name` it blocks.
   - The round 1 head's check blocked the five single-column headers, so the fix for round 1's second finding took that away. `README.md:199` says the check covers "a raw column of names".
   - Why: the rule's word boundaries don't split at an underscore or between a lowercase and a capital letter, its person words lack member, client and pat, and its list of bare headers lacks first, last, fname and lname.
   - To fix: split the header into words the way the de-identifier's `tokens` does (`deidentify.py:200`), then match on the words, and widen the two lists.
   - Guards: each header above gives "4 names checked" on a four-patient file and blocks with the name rule switched off. `Patient City`, `Patient Type` and `Employer Name` still feed nothing, and the four clean files at `tests/test_deid_watch.py:412` still pass.

## Nit

1. **A place or provider cell with a street word written out in full stops the run.** `deid_watch.py:52-55`, `README.md:171`. A `Location` of `100 Sample Street Office`, a `Facility` of `2000 Sample Parkway` and a referring provider cell ending `12 Elm Avenue` are left as typed by the de-identifier, by design, and the watcher then blocks each file. `100 Sample St Office` passes, and main passes all four. This was graded Important in round 1 and isn't here: the builder made the choice and stated it, the README's watcher paragraph and the description name the check, and it fails closed. `README.md:171` says only that such an address is "not caught, so they need a look". Either say there that the hands-off scrub stops on it, or leave the watcher's street check off in the columns the de-identifier leaves alone.
2. **The README names fewer columns than the rule leaves.** `README.md:171` says an address in "a code, provider or place column" isn't caught. The rule runs only in payer columns and text kept by hand, so a `Claim Status` cell of `1234 Elm St Apt 4` also stays, and the watcher passes it. The record's "other kept columns" is the exact wording.

## Pre-existing

- **A bare `Surname` header isn't read as a name column.** `deidentify.py:82`. It drops as "not recognized", so with `Given Name` and `Surname` columns no pair is made, a payer cell of `QUELLWRIGHT ZORVIA` stays, and the watcher passes. The record for that file says "1. Names: dropped: Given Name" and that a full name became `[name]`. Main reads the header the same way. `NAME_HEAD` and `NAME_ONLY` (`deidentify.py:102-103`) already list surname, so adding it to `NAME` would close it.

## Checks

- `python -m pytest -q tests/` gave `399 passed`, which matches the description. `test` and `licenses` pass on the head commit.
- Red first: the 25 tests added for round 1, run against the round 1 head's code, gave `24 failed, 1 passed`, which matches the description.
- Page against script at this commit: 450 generated files were byte-identical in an installed Chrome. They held labels, joining words, split and single name columns, organizations in name columns and street shapes, under three sets of column choices.
- Under the system Python 3.9.6 with a temporary root and outbox, the sample, the across-rows file, the split-column file and the `Patient City` file all passed. The outbox held none of the planted names and no key.
- The script gave the same output under Python 3.9.6 and 3.14 on 93 label, address and code cells, with the street rule on and off.
- A 20,000-row file with split name columns took about a second to de-identify and four to five seconds to check, under both Pythons.
- The rewritten README sentence about lines left out still matches the watcher: three lines with only a visit number, a payer and a code were left out and passed, and three with only a date, an amount and a source were blocked.
- The changed lines of the README and the page, and the description, have no em dash, en dash or semicolon in prose. The commit message and the description name no product and no local path.
- `python3 scripts/check_reviews.py` prints the not-ready message with this file in place.
