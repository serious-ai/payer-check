Verdict: changes needed
Reviewed: 50939804ed7e98af6c25dcfb21a801ed7261aa56

Round 1. Made-up data only.

## Important

- `README.md:173` (rule: `deidentify.py:169`, `deidentify.html:301`): the README says a date typed inside kept text is replaced "in any of the shapes the header-row check reads". It isn't. The header-row check reads more written date shapes than the text rule does, so some dates that would stop a header row stay in a kept cell. The leak check's own date rule (`deid_watch.py:48`) misses several of the same shapes, so the watched folder releases the copy. These shapes got through before this branch too, but the promise is new. Bring the text rule (page and script) and, separately, the leak check up to the header check's shapes, with a test that runs one list of shapes through all three, or narrow the sentence to what the rule does.
- `deid_watch.py:268`, used by check 12 at `deid_watch.py:456`: a gate got looser. The whole-word amount rule is right where being an amount column excuses a cell from a check. Check 12 uses the same list the other way round, to find real payment lines wrongly left out as footers. An amount header the word splitter can't split no longer counts, so a left-out line with a date and an amount under such a header passes. The same made-up file fails check 12 on main and passes on this branch. Give check 12 a broad amount test of its own, and add that file as a test.
- `README.md:153`, `deidentify.html:133` (rule: `deidentify.py:763`, `deidentify.html:411`, `deid_watch.py:123`): both texts say characters that show nothing come out of every cell, and the page adds "so they can't hide a name". The rule is a fixed list, and other characters that show nothing aren't on it. With one of those inside a name in a kept cell, the name stays, and the leak check passes it because its list has the same gap. Cover the class (control, format and default-ignorable characters) in the page and script, and separately in the leak check, or say plainly that only listed characters are removed.

## Nit

- `deidentify.py:499`: the header word list has allowed but not billed, paid, total, writeoff or deductible. A made-up header row built mostly from those ran on main and now stops. It fails safe, but the message tells the user to add a header row they already have. Adding words loosens the rule, so either choose them with care or have the message mention unusual column names.
- `README.md:153`: "a whole number another program saved as 99214.0 reads as 99214" holds for Excel files only. In a CSV, a kept 99214.0 stays as written, and only coded columns drop the .0.

## Pre-existing

- `deidentify.py:791`, `deid_watch.py:134`: the new wide-line check catches most CSV lines shifted by an unquoted comma, but not every one, and the leak check uses the same test. A shifted line it misses can put text under the wrong header and still pass. Main has no such check, so this branch improves it. `README.md:166` and `deidentify.html:176` should say the check can't catch every shifted line, and `docs/SECURITY.md` should list it under known gaps.

## Checked

- Tests: `tests/test_deidentify.py tests/test_deid_watch.py` 710 passed; `tests/test_page.py tests/test_cli.py tests/test_anesthesia.py` 35 passed; `tests/test_pnl_normalizer.py` 59 passed. Nothing skipped.
- Page and script: 510 made-up files (odd CSV cells, UTF-8 and UTF-16, cut-off files, altered workbook cells, damaged workbooks) gave the same files or the same stop message every time.
- Page at 1280 and 390 px: the sample workbook ran, the headerless sample and a damaged file stopped with the fixed messages, there was no sideways scroll, and the only request was the page itself.
- Watched folder in temporary folders: the sample passed, the headerless copy left only a blocked report naming the header problem, and the CSV and workbook pair both said the visit codes are shared.
- Coding a number without its trailing .0 hid nothing from the leak check in the cases tried. Both NextGen-style header shapes pass in the tests.
- The sample rebuilds to the committed files. Versions 0.5.2 (page and script) and 0.4.1 are consistent, with no old version left behind.
- The diff touches nothing in `scripts/`, `.github/` or the review rules.
