Verdict: changes needed
Reviewed: 5db4dd2e5aa7d5cdb92a5fee2fc064e7a0d7a1ab

Round 2. Every name below is made-up test data. The surname counts come from the public Census Bureau list of 2000 surnames held by 100 or more people.

## Round 1

- The surname route through `bal` and the joining words is fixed for the cells it named: `Bal`, `N Bal`, `In Bal`, `N Y`, `Hold`, `In`, `On` and `Due Past` each drop a status column, and there are tests. The same leak is still open through other words (first finding below).
- The sentence "No name can be made only of those words" is gone. The one that replaced it is false too (second finding).
- The nits on the help text, the version, realistic values, the page sentence and the full word list are in.

## Important

- **`deidentify.py:105` and `deidentify.html:245`: five words on the list "no name uses" are surnames, and each can keep a column alone.** The Census list has Void (367 people), Zero (336), Write (279), Balance (179) and Process (121). None of the other stand-alone status words is on it. Reproduced with a two-row file, a `Patient Name` column of `Balance, Zorvia` and an unrecognized `Client` column of `Balance`:
  - Main drops `Client` as not recognized. This branch keeps it as "status words only, such as Open Balance", and `Balance` is in the de-identified copy on every row.
  - The leak check passes it, and an armed watched-folder run released the copy to the outbox. `Zero`, `Void`, `Write`, `Process`, `In Balance` and `No Zero` pass the same way.
  - What would fix it: move `balance`, `zero`, `void`, `write` and `process` to the joining words (`voided`, `processed`, `writeoff`, `open` and `insurance` still carry Open Balance, Insurance Balance and the like). Then add the cells that need them as whole phrases, in both copies: `zero balance`, `no balance`, `balance due`, `past due balance`, `in process`, `write off`, `write-off`. Add a test that each of the five alone, and `In Balance`, drops the column.
- **`README.md:170`, `docs/SECURITY.md:13`, `deidentify.html:180`, and the comments and help text at `deidentify.py:33`, `deidentify.py:103` and `deidentify.html:243`: what they say about the rule isn't true, in two ways.** The pull request description repeats both.
  - "At least one word no name uses" is false for the five surnames above.
  - The README lists `no` and `yes` among words that "never stand alone" and says each cell of a status column holds a word no name uses. The code lets `No`, `Yes`, `Y`, `N` and `True` stand alone in a status column (`deidentify.py:115`, `deidentify.html:254`): `No, Open Balance, No` stays, and so do `True, Open Balance` and `Y, N, Paid`. Main dropped all three. No and True are surnames on the same Census list (1,704 and 7,926 people), and Y or N can be an initial. The brief doesn't allow these cells in a status column. Either drop a column that mixes them with status words, or keep them on purpose and say so in each place. A column of flag words alone is main's rule and isn't in question.

## Nit

- `docs/SECURITY.md:13`: "Two narrow kinds stay" now introduces three (flags, status words, codes), and the sentence is hard to follow. Make it three, each on its own.
- `deidentify.py:113-119` and `deidentify.html:250-257`: `On Hold.`, `Past Due.`, `N/A.` and `N / A` drop the column, though `Paid.` keeps it. `None`, `Current`, `Hold`, `Under Review`, `Written Off`, `Rebilled`, `Patient Balance`, `Billed to Patient` and `In Collections` drop it too. All are on the safe side and cost a rerun.
- `tests/test_deidentify.py:785` and `tests/test_deid_watch.py:523,540`: blank lines are uneven around the new tests, and `NEW_CASES` has entries run together on one line.

## Pre-existing

- `deid_watch.py:332-333`: the single-word name check skips words that sit in a kept column, and nothing asks why an unrecognized column was kept, so the leak check can't catch a wrongly kept single surname. This is why the word list has to be right. The description says so plainly.
- A column of `True` or `No` alone stays on main as a flag, and both are surnames.
- A cell holding only a control character still counts as blank in one tool and filled in the other, as round 1 said.

## What was checked

- `python3 -m pytest -q`: 690 passed, none skipped, page tests included. This matches the pull request.
- `python3 scripts/check_reviews.py`: asks for a ready review and nothing else.
- Page against script: 1,500 random files with five unrecognized columns each and six Excel files, no difference. They mixed cases, joiners, periods, invisible, accented, full-width and Cyrillic look-alike letters, hand-kept columns, and the words `constructor`, `toString`, `__proto__` and `hasOwnProperty`. The page's lookups have no prototype, so those words drop the column.
- Excel cells: a number (zero included), a date or `#N/A` drops the column. A true or false cell beside a status word stays, as above.
- Every word on both lists against the 2000 Census surnames, the 1990 Census surnames, and three public lists of given names and surnames. The 2010 Census file couldn't be downloaded.
- The sample rebuilds to the same files as committed. Nothing in `scripts/`, `.github/` or the reviewer file changed.
