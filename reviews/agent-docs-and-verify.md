Verdict: ready
Reviewed: 6dcdf86bae06bebc2122933c250cc73923efad1a

Round 2 covers only the change to `docs/SECURITY.md` since round 1 (`c5fd2bda54b2ca0e17219047a3d97ea1acc37c46`). All three Important findings are fixed. All test data below is made up.

## Important

None.

## Nit

1. `docs/SECURITY.md:35`: "dates and numbers of six or more digits replaced" is a little too broad. In a service date column kept by hand, `3 14 2026` and `2026.03.14` came through whole, as `14MAR2026` did in a payment date column, and the leak check passed both copies. An account number with a letter against its digits, `A1234567`, stayed too. This is a Nit because the same line ends by saying that keeping an identifier, date or age column turns most of its protection off, so nobody is told these are covered. "Dates in common written forms, and standalone numbers of six or more digits" would be exact.
2. `docs/SECURITY.md:35`: the same bracket leaves out other checks every kept column gets: phones, emails, links, labeled names, and two words of one row's name side by side. A full name typed in a kept Age cell became `[name] [name]` because the file had a name column. "A name ... stays" is true only when those checks miss it. This errs on the safe side.
3. `docs/SECURITY.md:14`: the leak check's list is shorter in places, but it also catches two shapes the script doesn't, a web link and an IP address. "A list of its own, narrower in places" would be exact.

## Pre-existing

- `README.md:172` says dates typed inside kept columns are replaced, with the same missing limit as Nit 1. This branch doesn't change it.

## Round 1 findings, re-tested

1. **`--keep` (line 35): fixed.** The line now separates a column that would have dropped from one that would have been coded, cut to a year or capped. In the runs, a kept Account Number column still held `12345` and `A-1002 Jane Roe`, and a kept Age column still held 91 and 95. A kept unrecognized column got the name and short-number checks. All as the line says.
2. **Header test (lines 14 and 19): fixed.** Each shape was put in the first cell of a headerless file whose other cells held header words:
   - The script stopped on a full date, `3/14`, five digits, a phone, an email, a Social Security number, two street addresses, and a name with a comma or a semicolon. No message quoted the cell.
   - A name with no comma and an age of 91 got through, as the gap at line 19 now says.
   - The leak check alone missed `3/14` and `12 Oak Loop`, which fits "a shorter list".
   - The page's header test was read against the script's, and has the same rules.
3. **Linking (line 26): fixed.** In temporary folders, pairs that led with the same Enc#, Claim Number or Invoice Number header shared codes. Pairs that led with MRN, Account Number or Member ID didn't, and neither did two files that both began `MRN,Enc#`.

## What was checked

- **Tests**: `tests/test_deidentify.py` and `tests/test_deid_watch.py`, 556 passed and none skipped. The other test files weren't re-run, since only this document changed after round 1, when they passed.
- **Scope**: the only files changed since round 1 are `docs/SECURITY.md` and this review.
- **Private details**: none found in the new wording or the two commit messages since round 1.
