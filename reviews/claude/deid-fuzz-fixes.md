Verdict: changes needed (round 3, owner decides)
Reviewed: ee766ea392dc59cf3cf934a05077ddd9603f865f

Round 3, covering only what changed since f5fe57353a7a72187880cea30e016e03bc09e91f. Made-up data only.

## Important

- `deidentify.py:889` with `deidentify.py:1126`, `deidentify.html:427` with `deidentify.html:1010`, `deid_watch.py:411`: the new both-ways reading covers only the names taken from the file's name columns. The date, phone, Social Security number and person-label rules still read a kept cell one way, with characters that show nothing taken out, so what stood on either side is joined and those rules can miss. The leak check's pattern tests read the copy, where the join is already made, so they miss it too. Five made-up files run through the watched folder were released with a full date, a phone number, a Social Security number shape or a labeled name in a payer cell, and the page gave the same copies. Main replaced the value in all five. The joining came in earlier on this branch and rounds 1 and 2 did not report this part of it, but it is still a step back from main. Have every rule for kept cells look at both readings, have the leak check's pattern tests do the same from the raw cell, and add tests with such characters beside digits and labels.
- `deidentify.py:1126`, `deidentify.html:1010`: new in this commit. `hidden_names` puts [name] into the cell before the person-label rule runs. That rule expects a capitalized word after the label, so it no longer matches, and any further part of the name that isn't in the file's name columns stays. The leak check passes the copy. Round 2's commit replaced the whole labeled name in the same made-up file. Run the label rule first, or let it carry on past [name], and add a test.

## Nit

- `deidentify.py:171`, `deidentify.html:302`, `deid_watch.py:59`: the narrower month rule, which round 2 asked for, also lets go of a few real month-and-year and run-together date shapes that round 2's commit replaced. The leak check passes them. Main left the ones tried here too, so this is no worse than the live site, and the page now says not every way of writing a date is caught. One related shape is left by the scrub and stopped by the leak check, which fails safe but blocks the file.
- `deidentify.py:787`, `deidentify.html:819`: `name_reading` copies its list of offsets at every step, so its work grows with about the cube of the number of such characters inside one word. One made-up cell with 3,000 of them took the script 12 seconds. Keep a pointer back to the earlier step instead, or cap the count.
- `README.md:153`: true for names from the name columns, but it should say the other rules read one way for as long as they do.
- `deidentify.html:785`: the comment describing `readings` sits above `readAt`, and the one on `nameReading` leaves out its `most` option.

## Round 2's findings

- Windows character set: fixed. The table matches Windows-1252 for all 256 bytes, with the five unused ones left as control characters, in the script and the page.
- Characters between two words: fixed for names from the file's name columns, in the scrub and in the leak check alone. The other rules are the first Important finding above.
- Variation selectors, the leak check's month rule, codes after a month word and the page's date wording: fixed, apart from the month shapes in the first nit.

## Checked

- Tests: `tests/test_deidentify.py tests/test_deid_watch.py` 887 passed; `tests/test_page.py tests/test_cli.py tests/test_anesthesia.py` 35 passed; `tests/test_pnl_normalizer.py` 59 passed. Nothing skipped.
- Page and script: 400 made-up files, in UTF-8 and the Windows set, with and without such characters, accents and letters outside the basic range, gave the same files every time, with no request.
- Correct copies: 200 made-up payment and denial files without such characters, half with a name column, gave the same files as round 2's commit and all passed the leak check. In the 400-file run, no file without a name column was blocked, and 4 heavily sprinkled files with one were.
- Speed: 50,000 lines took about 4 seconds to scrub and 33 to check, against 4 and 31 at round 2. With such characters in every name and payer cell, 7 and 36.
- Page at 1280 and 390 px: no sideways scroll and no request to any other address. The sample workbook's copy holds both new payer rows as expected, and the headerless sample stopped with the fixed message. Damaged and wrong files were checked through the tests only.
- Watched folder in temporary folders: the sample passed, the headerless copy left only a blocked report naming the header problem, and two copies moved in together both said the visit codes are shared.
- The sample rebuilds to the committed files. The diff touches nothing in `scripts/`, `.github/` or the review rules.
