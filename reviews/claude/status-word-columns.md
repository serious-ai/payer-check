Verdict: ready
Reviewed: 8a8dbfea7c03a119769acb853122a42707fe0837

Round 3, the whole branch read cold. Every name below is made-up test data.

## Rounds 1 and 2

- Fixed: a surname from the list can't keep a column alone. `Balance`, `Zero`, `Void`, `Write`, `Process`, `Bal`, `In Balance`, `No Zero`, `N Bal`, `N Y`, `Hold`, `Due Past` and the rest each drop it, beside a name column or not, and there are tests. The 35 stand-alone words were checked again against the Census surname files of 1990 and 2000 and the 1990 given-name files, and none is on them.
- Fixed: a yes, no, y, n, true or false cell among status cells drops the column, as on main (`No, Open Balance, No`; an Excel true cell beside `Paid`). A column of flags alone stays a flag, unchanged.
- Fixed: the false sentences ("No name can be made only of those words", "a word no name uses") are gone. The README names the lists and years, says which words can be names, and asks for a kept status column to be read before sending.

## Important

None.

## Nit

- `docs/SECURITY.md:13`, `deidentify.html:180`, `deidentify.py:34`: the short versions of the rule are looser than the code. "A yes or no beside them drops the column" is true of a cell that is only yes or no. Inside a cell they're joining words, so `No Insurance` and `Yes - Paid` stay, as the README says. "At least one word that isn't on the US Census name lists" would also cover `None`, `Under` or `Partial` alone, which drop. Suggested wording: "at least one word from the stand-alone list" and "a cell that is only yes or no drops the column".
- The same three places name the Census lists without years. Only 1990 and 2000 were checked. There is a 2010 surname list too, which this review couldn't download in full, so give the years there as the README does.
- `README.md:170`: "any other word, a number, a date or a mark" drops the column, but the README never says that spaces, slashes, ampersands, dashes and one closing period are allowed (`Paid/Closed` stays). It also says a column mixing Yes or No with status words drops, though `Yes, Open` stays as a flag, since Open and Closed are on both lists.
- `tests/test_deidentify.py:754-759` and the pull request description: the description says 35 cells must drop, and the test holds 36. It also says every surname on the joining list is tested. `Current`, `Full`, `Not` and `Off` aren't. They do drop, tried by hand. Add them or change the sentence.
- `deidentify.py:108-110`: `None`, `Current`, `Void`, `Partial`, `Billed to Patient` and an en dash (`Open – Balance`) still drop the column. That's the safe side and costs a rerun.
- `tests/test_deid_watch.py:523` and `tests/test_deidentify.py:807`: blank lines are uneven around the new tests, and `NEW_CASES` still has entries run together on one line.

## Pre-existing

- `deid_watch.py:332-333`: the single-word name check skips words that sit in a kept column, and nothing asks why an unrecognized column was kept. So the leak check wouldn't catch a lone surname wrongly kept in a status column. The description says so.
- A cell holding only U+0085 counts as blank in the script and filled on the page, so the two can disagree on whether a column stays. The yes or no rule has the same gap on main. No name is exposed.

## What was checked

- `python3 -m pytest -q`: 739 passed, none skipped, page tests included. This matches the pull request.
- `python3 scripts/check_reviews.py`: asked only for a ready review, before this file was written.
- Page against script: two runs, each of 2,500 random CSV files with five unrecognized columns and 150 Excel files, compared byte for byte. The first run also mixed in U+0085, and 12 files differed; the five looked at each held a cell of only that character (see Pre-existing). The second run left it out and had no difference. The files mixed cases, spacing, joiners, periods, zero-width, full-width, Cyrillic, dotless i, long s and Kelvin sign letters, columns kept by hand, and the words `constructor`, `toString`, `__proto__`, `hasOwnProperty` and `valueOf`. The page's lookups have no prototype, so those words drop the column. In the second run a separate version of the rule, written for this review, agreed with every column decision in the CSV files.
- Excel cells: a number (zero included), a date, `#N/A`, or a true cell beside a status word drops the column. True and false cells alone stay a flag.
- A patient named `Due, Past` beside a `Client` column of `Past Due`: the full-name rule turns the cell into `[name] [name]`.
- The watched folder in temporary folders passes the sample, blocks the headerless copy with only a report that quotes no cell, and shares visit codes between two copies. The leak check gave the same result on main and on this branch for 28 small files built around these words.
- The page with the sample Excel file at 390 px and 1280 px: no sideways scroll, no request after loading, and Still Open? is listed with its reason.
- The sample rebuilds to the same files as committed. Nothing in `scripts/`, `.github/`, the reviewer file or `deid_watch.py` changed, and no private detail is in the diff.
