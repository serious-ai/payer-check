Verdict: changes needed
Reviewed: f5fe57353a7a72187880cea30e016e03bc09e91f

Round 2, covering only what changed since 50939804ed7e98af6c25dcfb21a801ed7261aa56. Made-up data only.

## Important

- `deidentify.py:776` (read at `deidentify.py:342`), `deidentify.html:420` (read at `deidentify.html:412`), `deid_watch.py:150`: a CSV saved in the Windows character set is read as Latin-1, so its typographic punctuation lands in the control range this commit now deletes. The words on either side run together, in the name column or in a kept cell, and the name rules no longer match. The leak check deletes the same characters, so it misses it too. A made-up file run through the watched folder on this commit was released with a patient's name in a kept cell. On main and at round 1's commit the same file had the name replaced. Read those bytes as the punctuation they are, in the page and the script, so they still separate words, and add tests in that encoding with the punctuation in the name column and in a payer cell.
- `deid_watch.py:141`: the leak check's cleaning can join two words. A character it removes may be the only thing between them, and the full-name check then sees one word and passes. For control, private-use and unassigned characters, round 1's commit and main both stopped these files. For some format characters main stopped them and round 1's commit already didn't. For private-use and unassigned characters the scrub doesn't clean them either, so the copy still holds both words. Have the leak check test names both ways, with such a character removed and with it read as a space, and fail on either. The scrub joins words the same way (`deidentify.py:783`, `deidentify.html:422`) and needs the same care. The tests only cover these characters inside a word, so add them between words.

## Nit

- `deid_watch.py:138`: the leak check's list of ignorable marks leaves out the supplementary variation selectors (240 characters), which the page and the script do remove. If the scrub's cleaning failed, the leak check alone would miss a name split by one. Add the range and a case to `HIDDEN` (`tests/test_deidentify.py:1632`).
- `deid_watch.py:58`, `deid_watch.py:59`: the leak check's month rule takes any digit beside a month word, and the scrub's takes only a day or a year. A procedure code just before the word "may" in a kept cell is left alone by the scrub and now fails the leak check, where round 1's commit passed it. It fails safe, but it blocks a correct copy.
- `deidentify.py:171`, `deidentify.html:302`: a month word followed by a three to five digit number now becomes [date], so some codes and plan numbers after a word such as Oct (also a scan) or May go from a kept cell. Nothing leaks. Require the digits after the month to be a day from 1 to 31, or a year.
- `deidentify.html:182`: the page says any date typed inside kept text is replaced. The README now says other ways of writing a date may not be caught, and the page should say so too.

## Round 1's findings

- Dates: fixed. Every listed shape goes from the script and the page, and the leak check catches each one alone.
- Check 12: fixed, and round 1's file is a test.
- Characters that show nothing: the class is covered inside a word, except for the first nit, but the fix brought in the two Important findings above.
- Both nits and the pre-existing line-fit wording: fixed.

## Checked

- Tests: `tests/test_deidentify.py tests/test_deid_watch.py` 779 passed; `tests/test_page.py tests/test_cli.py tests/test_anesthesia.py` 35 passed; `tests/test_pnl_normalizer.py` 59 passed. Nothing skipped.
- Page and script: 300 made-up files (mixed dates, names, codes and odd characters, in UTF-8, UTF-16 and the Windows set) gave the same files. The two cleaning lists treat every code point outside the surrogate range alike.
- Kept values: CO-16 N290, NDC numbers, ICD codes, bare code lists and one-digit version numbers stay as written, and an IP address still reads as one number. A dotted number with a two-digit end can now read as a date.
- Page at 1280 and 390 px: the sample workbook ran with both dated payer cells replaced, no sideways scroll and no request but the page itself. The headerless sample, a damaged workbook and a wrong workbook stopped with the fixed messages.
- Watched folder in temporary folders: the sample passed as CSV and as a workbook, the headerless copy left only a blocked report naming the header problem, and two copies moved in together both said the visit codes are shared.
- The sample rebuilds to the committed files. The diff touches nothing in `scripts/`, `.github/` or the review rules.
