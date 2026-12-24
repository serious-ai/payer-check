Verdict: changes needed
Reviewed: 959ccb6b6575bd94715eb4018d936fa13071e93c

Round 1. Every name below is made-up test data.

## Important

- **`deidentify.py:103` and `deidentify.html:244`: the status word list holds real names, so a patient's surname can now reach the released copy.** `bal` is a common Punjabi surname, and `true`, `in`, `on`, `no`, `hold`, `due` and `past` are surnames or given names too. A cell passes even when every word in it is one of these. Reproduced with four rows, a `Patient Name` column of `Bal, Zorvia` and an unrecognized `Client` column of `Bal`:
  - Main drops `Client` as not recognized. This branch keeps it as "status words only, such as Open Balance", and `Bal` is in the de-identified copy on every row.
  - The watched folder's leak check passes that copy, so the hands-off scrub would release it. Its single-word name check takes the words of kept columns off its list first (`deid_watch.py:332-333`), and its full-name check needs two words.
  - `N Bal`, `In Bal` and `True` pass the same way, and so do initials written `N Y`. A small file or a one-patient statement is the likely way in, since one other name in the column drops it. A lone `True` or `No` already passed on main as a flag. The rest is new.
  - What would fix it: take `bal` out, and keep a column only when each cell is either one of the old flag words alone or holds at least one word that can't be a name (`open`, `closed`, `balance`, `aging`, `paid`, `denied`, `pending` and so on). `in`, `on`, `no`, `not`, `true`, `y`, `n`, `hold`, `full`, `due` and `past` then count only beside one of those. Decide `On Hold` and `Past Due` as whole phrases if they should stay. Add tests for `Bal`, `N Bal`, `In Bal` and `N Y`.
- **`README.md:170`: "No name can be made only of those words" is false**, for the reason above, and it's the reason the README gives a practice for trusting the rule. The comment at `deidentify.py:102` and `deidentify.html:243` ("so no name") says the same. The pull request description repeats it, and also says a status column that wrongly kept a name from elsewhere in the file would still be caught by the leak check. That holds for a full name and not for a single surname. With the rule broken on purpose, a `Client` column of `Quorvel` beside a `Patient Name` of `Quorvel, Priya` passed the leak check. Correct all three once the rule is fixed.

## Nit

- `deidentify.py:31-32`: the module text, which is also what `--help` prints, still says an unrecognized column stays only for yes, no, y, n, true, false, open or closed. It doesn't mention status words.
- `deidentify.py:62` and `deidentify.html:201`: the version stays 0.5.0, so two records that name the same version can follow different rules. The yes or no rule moved the version when it was added.
- `deidentify.py:103`: realistic values that drop the whole column today: `N/A`, `Write-off`, `Adjusted`, `Appeal`, `In Process`, `In Review`, `Zero Balance`, `Processed`, `Resubmitted`, `Partially Paid`, `Completed`, and any cell ending in a period. A drop is the safe side and costs a rerun, so this is only about usefulness. `N/A` is the one most likely to turn up in an otherwise clean column.
- `deidentify.html:180`: the new words are tacked on after the reason for the old rule ("since a flag says nothing about who the patient is, or a few status words from a fixed list"), so the sentence reads as if the reason covers both. Make it a sentence of its own, as the README does.
- `README.md:170`: the list ends "and the like" and leaves out words the rule accepts (`bal`, `aged`, `on`, `unresolved`, `voided`). For a fixed list, say where the full one is.

## Pre-existing

- `deidentify.py:427` and `deidentify.html:521`: a cell holding only a control character (U+0085, U+001C) or a byte order mark counts as blank in one tool and filled in the other, so the two can disagree on whether a column stays. No name is exposed. The yes or no rule had the same gap.
- `deid_watch.py`: nothing in the leak check asks why a column it doesn't recognize was kept, so a wrong keep of single names gets through both checks. The verify skill asks for a separate fix when the leak check wouldn't have caught a mistake alone.

## What was checked

- `python3 -m pytest -q`: 664 passed, none skipped, page tests included. This matches the pull request.
- `python3 scripts/check_reviews.py`: asked for this review and nothing else.
- Page against script: 900 random files and 7 Excel files, no difference once control-character cells were left out. They mixed cases, joiners, hand-kept and hand-dropped columns, and invisible, accented, full-width and Cyrillic look-alike letters.
- Excel cells: a number, a date or an error cell drops the column, a name in a rich-text run drops it, a phonetic guide never comes through, and a column of true or false cells stays as a flag.
- Look-alike letters, zero-width characters, no-break spaces, en dashes, digits and seven words all drop the column.
- A dropped note column whose cells are themselves status words doesn't cause a false block in the leak check.
- The sample rebuilds to the same files as committed. Nothing in `scripts/`, `.github/` or the reviewer file changed.
