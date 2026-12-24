Verdict: changes needed (round 4, owner decides)
Reviewed: 6448603f091f704873c35af43533a6d4b0b11c9d

Round 4, the last, covering only what changed since ee766ea392dc59cf3cf934a05077ddd9603f865f: the fix commit f2d9366 and the merge of main, 6448603. Made-up data only.

## Important

- `deidentify.py:893`, `deidentify.html:912`, `deid_watch.py:477`: the test that lets a plain amount through unscrubbed still reads the cell one way, with characters that show nothing already taken out, and it runs before the rules that now read both ways. The new check 4b skips amounts by the same one-way test. In a made-up file, an identifier-length number in a payer cell stayed in the copy, run together with the digits beside it, and the leak check passed. Main replaced the number. An amount column does the same. This is the remaining part of round 3's first finding. It came in earlier on this branch, and rounds 1 to 3 didn't report it. It is narrow: the whole cell has to read as one amount once joined, and main already lets a number that long through when it is written as an amount. Let a cell that held such characters skip the rules only when every reading is an amount, do the same in check 4b by its own code, and add a test to each.

## Nit

- `deid_watch.py:213`, `deid_watch.py:495`, `README.md:201`: the check's label says "read every way" and the README says "in any reading", but past four such characters in a cell the leak check tries only some of the combinations, and the scrub (`deidentify.py:768`, `deidentify.html:813`) only two. A few heavily sprinkled made-up cells kept a value and passed. Main's scrub left the same ones, so this is no step back, but the wording promises more than the code does. Say that it tries a set of readings, or stop a cell with more than it can read in full.
- `deid_watch.py:491`: every value found is looked for in every row, so check 4b's time grows with the square of the rows when most rows hold a different value beside such a character: 5 seconds at 5,000 rows, 21 at 10,000, 83 at 20,000. It releases nothing early, but a large file of that kind would run for a long time. Files without such characters aren't affected.
- `deidentify.py:897`: with the label rule first, a labeled name whose parts such a character joins is now treated as if a normal space were there. A lowercase last part can then stay where round 3's commit and main replaced it. Main leaves the same part when the space is an ordinary one, and the README says a lowercase name can get through, so this only matches that limit.

## Round 3's findings

- The other rules reading one way: fixed for the date, phone, Social Security number, email, link, address, long-number, person-label and short-number rules, and for self pay. The amount test above is what is left.
- The label rule after [name]: fixed. The whole capitalized name after a label goes.
- Nits: the cost of `name_reading` is capped, a cell or name past the cap stops the leak check, and the page comments are right. The README line now covers every rule, apart from the amount test. The month shapes are unchanged, as main leaves them too.

## Checked

- Tests: `tests/test_deidentify.py tests/test_deid_watch.py` 900 passed; `tests/test_page.py tests/test_cli.py tests/test_anesthesia.py` 35 passed; `tests/test_pnl_normalizer.py` 59 passed. Nothing skipped.
- Against main: 44,000 made-up payer cells with such characters beside or inside a value. In 14 a value main replaced stayed and the leak check passed, all of them the amount case above.
- Page and script: 400 made-up files, with accents and letters outside the basic range beside such characters and half with a column kept by hand, gave the same files every time, with no request.
- Files without such characters: 300, half with a name column, gave the same files as round 3's commit.
- Correct copies: of 200 made-up files with such characters beside values, half with a name column, 197 passed the leak check and check 4b stopped 3. Of 200 with them inside values too, it stopped 68, which fails safe.
- Caps: a kept cell and a name cell with 3,000 such characters each scrubbed in under half a second and stopped the run.
- Page at 1280 and 390 px with the sample workbook: no sideways scroll, no request, and the new payer cell shows `REF 7[date]`. The headerless sample, a damaged workbook and a wrong file stopped with the fixed messages.
- Watched folder in temporary folders: the sample passed, the headerless copy left only a blocked report naming the header problem, and two copies moved in together both said the visit codes are shared.
- The sample rebuilds to the committed files, and only encounter 29's three rows changed.
- The merge: main's wording is kept in `docs/threat-model.md` with this branch's header row rule, header limit and leak check line, and all three match the code. The diff from main touches nothing in `scripts/`, `.github/`, `.claude/` or `CLAUDE.md`.
