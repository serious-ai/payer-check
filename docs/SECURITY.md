# What these tools protect, and from what

Use this to decide how careful a change needs to be. `README.md` explains how each tool works.

The tools read a practice's own billing and accounting files. Those files can name patients. The promise is that they never leave the computer they're on, and `main` is the live website, so a mistake here reaches practices as soon as it merges.

## What must never break

| Promise | What holds it |
| --- | --- |
| The pages send nothing anywhere | A Content Security Policy of `default-src 'none'; connect-src 'none'` on every tool and demo page, and a test for each that records every request a browser makes. The home page is `README.md` in GitHub's theme. It has no policy, loads one outside script and takes no files |
| The page and the script give the same answer | Tests that require byte-identical files from the same input |
| The de-identifier drops what it doesn't recognize | Unknown columns and free text are dropped by default, and the record names every dropped column |
| The visit-code key, the name key and the pull lists stay at the practice | Separate files, marked in the README tables. The hands-off scrub's tests check its outbox never gets a key |
| The hands-off scrub releases nothing it isn't sure of | It waits for `ARMED`, then a second leak check written separately. A failure moves the file to quarantine |
| The hands-off scrub's log and leak-check report never quote a cell | Counts and column headers only, and output names built from a fixed word list |

Known gaps, so don't add to them: P&L input file names reach `pnl-record.txt` and `pnl-line-detail.csv`, and the payer check's rates errors quote headers and cells.

## What we plan for

- **A helpful change that adds a request.** A font, an analytics tag, an error reporter or a script from another site would each break the first promise.
- **A leak through a side door.** File names, sheet names, error messages, log lines and totals rows have to be treated like cells.
- **An export we haven't seen.** Billing systems name and lay out columns differently. When a rule can't tell, it drops the column or blocks the run, and says so.
- **One mistake made twice.** `deid_watch.py`'s leak check has its own rules, written apart from `deidentify.py`'s on purpose. It still uses `deidentify.py` to read the file and its dates, so a mistake there gets through both.
- **A change that skips review.** `main` is the live site, so the required tests and the review have to pass before a merge. Never turn one off to get a change out.
- **Real data in a public repo.** Samples and tests are made up. A real export never goes in, even with the names removed.

## Not worth guarding

- Someone who already controls the practice's computer. They have the original files.
- The code being public. Being readable is how a practice's IT person checks the promise.
- A person keeping a column on purpose with `--keep`. They get the name and number checks, and the record says what was kept.
- The website host seeing that a page was opened, as any host does. It never sees a file.

## Limits we state openly

No software can confirm Safe Harbor's second condition, that the practice has no actual knowledge the copy could identify someone (45 CFR 164.514(b)(2)(ii)). A name in lowercase, or in a script without capitals, can still get through a kept text column. The README and the record both state the first. The README states the second, and the record says only that other names can remain in a column kept by hand. A change that makes either warning harder to see is a security change.

## When you're unsure

Drop it, block it or ask. A dropped column costs a practice a rerun. A leaked one can't be taken back.
