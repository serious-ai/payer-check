Verdict: changes needed
Reviewed: c5fd2bda54b2ca0e17219047a3d97ea1acc37c46

Docs only. Three claims in `docs/SECURITY.md` say more than the code does, and the brief counts that as Important. Each is a wording fix. All test data below is made up.

## Important

1. `docs/SECURITY.md:35`: `--keep` doesn't always bring "the name and number checks". They run only on a column that would have dropped by default (`'scan': auto == 'drop' and action == 'keep'`, `deidentify.py:784`). Columns coded, cut to a year or age-capped by default don't get them.
   - `--keep "Account Number"` on made-up five-digit account numbers left every one in the copy. The record said "Kept. Set by hand." and "no ... long numbers found". The leak check, called directly on that copy, passed it.
   - The same column holding `A-1002 Jane Roe` kept the name and the number.
   - `--keep "Age"` left an age of 91 as is.
   - The README limits this promise to columns dropped by default (`README.md:173`). This line should too, and should say that keeping an identifier or age column by hand turns its protection off. As written it tells a maintainer this path is already covered.

2. `docs/SECURITY.md:14`: a name doesn't stop a file with no header row unless its cell has a comma or semicolon, or the value repeats below. The row lists "a name ... shape" with no limit, and says the script, page and leak check each test for the list.
   - A headerless file starting `Zorvia Quill,Aetna Insurance,Open Claim,Alpha` passed the hands-off scrub and was released, with that name printed in the outbox record as a column header.
   - The known gap at line 19 covers files that trip "none of the header tests", but a reader of line 14 would think a name trips one. The README says it outright ("a name with no comma", `README.md:165`). Say the same here.
   - The leak check's own list is also narrower than the script's. Called alone, `header_faults` finds nothing in a header cell of `3/14` or `12 Oak Loop`. The script stops both, so nothing got out this way.

3. `docs/SECURITY.md:26`: files with the same visit or claim number header share codes only when that header is the first coded column in each file (`deidentify.py:716`, `deid_watch.py:558-578`). Two files that both began `MRN,Enc#` got separate codes, though both hold `Enc#`. The README says files that "lead with" the header (`README.md:202`). This errs on the safe side, so the stakes are low, and adding "lead with" fixes it.

## Nit

None.

## Pre-existing

None raised. The behavior behind findings 1 and 2 was there before this branch. This branch only describes it.

## What was checked

- **Tests**, using the skill's setup and three commands, run side by side in a fresh clone: 35, 556 and 59 passed, none skipped.
- **Hands-off scrub, sample CSV**: passed, with three files in the outbox and the key only in `keys-for-practice`.
- **Hands-off scrub, headerless copy (`tail -n +5`)**: blocked. The outbox held only a `-BLOCKED.txt` with the fixed column-names message and no cell. `deidentify.py` stopped with the same text.
- **Hands-off scrub, two copies moved in together**: both passed, and both reports say "shared with 1 other file(s)".
- **Pages**: the de-identifier page stopped on the headerless copy and quoted no visit number from it. The three tool pages and both demos had no sideways overflow at 390px and 1280px on load. The full sample runs, answer keys and no-network checks were covered by the tests, not repeated by hand.
- **Other claims that hold**:
  - The policy is on all five pages, each with a request-recording test.
  - The live home page loads one outside script.
  - The kept yes/no and code columns, the second-date rule and the shared codes' random source match the code.
  - P&L input file names reach the two files named, and the rates errors quote headers.
  - The leak check borrows the reader, header finder and date reader.
  - Neither script tested the header row before #40.
  - Main requires `test`, `licenses` and `review`, with `review` tied to the review App.
- **`_config.yml`**: adds only `docs`. No other root file or folder starts with that name, and nothing on the site links to it. Jekyll wasn't available, so the site wasn't built. `reviews/`, excluded by the same list, returns 404 on the live site.
- **`CLAUDE.md`**: the new line adds steps and leaves the review rule unchanged.
- **Gate files**: nothing in `scripts/`, `.github/` or the reviewer file changed. Before this file existed, `python3 scripts/check_reviews.py` reported the review missing and exited 1, as `reviews/README.md` describes.
