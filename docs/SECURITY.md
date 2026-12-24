# What these tools protect, and from what

Use this to decide how careful a change needs to be. `README.md` explains how each tool works.

The tools read a practice's own billing and accounting files. Those files can name patients. The promise is that they never leave the computer they're on, and `main` is the live website, so a mistake here reaches practices as soon as it merges.

## What must never break

| Promise | What holds it |
| --- | --- |
| The pages send nothing anywhere | A Content Security Policy of `default-src 'none'; connect-src 'none'` on every tool and demo page, and a test for each that records every request a browser makes. The home page is `README.md` in GitHub's theme. It has no policy, loads one outside script and takes no files |
| The page and the script give the same answer | Tests that require byte-identical files from the same input |
| The de-identifier drops what it doesn't recognize | Unknown columns and free text are dropped by default, and the record names every dropped column. Three narrow kinds stay: a column whose filled cells are all yes, no, y, n, true, false, open or closed; a status column whose every cell is one to six words with no digit from a fixed list holding at least one word that isn't on the US Census name lists (Open Balance, Not in Ins Aging; words that can be names, like In, Due, Balance or Zero, never make a cell alone, and a yes or no beside them drops the column), or a fixed phrase (On Hold, Past Due, N/A, Zero Balance); and a reason or remark code column, cut to its codes (CO-16, N290) with every other word removed and counted |
| A file with no header row stops | The script and the page stop when the row taken as the headers reads like a patient's line: a date, five or more digits, a phone, email, Social Security number or street address shape, a Last, First name (a comma or semicolon beside a word no header uses), a value that turns up again in its column below, or fewer than two cells, or fewer than half of those with a letter, holding a word that names a column. The leak check tests that row too, before anything else, with a shorter list of its own. The message quotes no cell. See the gaps below |
| The visit-code key, the name key and the pull lists stay at the practice | Separate files, marked in the README tables. The hands-off scrub's tests check its outbox never gets a key |
| The hands-off scrub releases nothing it isn't sure of | It waits for `ARMED`, then a second leak check written separately. A failure moves the file to quarantine |
| The hands-off scrub's log and leak-check report never quote a cell | Counts and column headers only, and output names built from a fixed word list. A header row that reads like a line of data stops the run before any header is quoted |

Known gaps, so don't add to them: P&L input file names reach `pnl-record.txt` and `pnl-line-detail.csv`, the payer check's rates errors quote headers and cells, the header tests can't promise to catch every line of data taken as headers (the README and the page say to export with the header row on), and the check that every CSV line fits under the header row can't catch every line a stray comma shifts.

## What we plan for

- **A helpful change that adds a request.** A font, an analytics tag, an error reporter or a script from another site would each break the first promise.
- **A leak through a side door.** File names, sheet names, error messages, log lines and totals rows have to be treated like cells.
- **An export we haven't seen.** Billing systems name and lay out columns differently. When a rule can't tell, it drops the column or blocks the run, and says so.
- **Files linked on purpose.** Files moved into the watched folder together share visit codes when each one leads with the same visit or claim number header (its first coded column), so the copies match visit by visit. MRN, account and member numbers never link, and a file whose first coded column is one of those keeps codes of its own. The shared codes come from the system's random source, not from the visit numbers, and each file's key stays at the practice. Linking is for one practice's files at a time, since two practices' visit numbers could match by chance.
- **One mistake made twice.** `deid_watch.py`'s leak check has its own rules, written apart from `deidentify.py`'s on purpose. It still uses `deidentify.py` to read the file, find its header row and read its dates, so a mistake there can get through both. It takes characters that show nothing out of the cells by rules of its own, not the de-identifier's. Both once took the first line of a file with no header row as its headers, which is why the leak check now tests that row with its own rules before anything else.
- **A change that skips review.** `main` is the live site, so the required tests and the review have to pass before a merge. Never turn one off to get a change out.
- **Real data in a public repo.** Samples and tests are made up. A real export never goes in, even with the names removed.

## Not worth guarding

- Someone who already controls the practice's computer. They have the original files.
- The code being public. Being readable is how a practice's IT person checks the promise.
- A person keeping a column on purpose with `--keep`, and the record says what was kept. A column that would have been dropped then gets the name and number checks. One that would have been coded, cut to a year or capped at 90+ gets only what every kept column gets (dates and numbers of six or more digits replaced), so a shorter number, a name or an age over 89 stays. Keeping an identifier, date or age column by hand turns most of its protection off.
- The website host seeing that a page was opened, as any host does. It never sees a file.

## Limits we state openly

No software can confirm Safe Harbor's second condition, that the practice has no actual knowledge the copy could identify someone (45 CFR 164.514(b)(2)(ii)). A name in lowercase, or in a script without capitals, can still get through a kept text column. The README and the record both state the first. The README states the second, and the record says only that other names can remain in a column kept by hand. A change that makes either warning harder to see is a security change.

## When you're unsure

Drop it, block it or ask. A dropped column costs a practice a rerun. A leaked one can't be taken back.
