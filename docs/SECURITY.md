# What these tools protect, and from what

Use this to decide how careful a change needs to be. `README.md` explains how each tool works.

The tools read a practice's own billing and accounting files. Those files can name patients. The promise is that they never leave the computer they're on, and `main` is the live website, so a mistake here reaches practices as soon as it merges.

## What must never break

| Promise | What holds it |
| --- | --- |
| The pages send nothing anywhere | A Content Security Policy of `default-src 'none'; connect-src 'none'` on every page, and a test for each page that records every request a browser makes |
| The page and the script give the same answer | Tests that require byte-identical files from the same input |
| The de-identifier drops what it doesn't recognize | Unknown columns and free text are dropped by default, and the record names every dropped column |
| The visit-code key, the name key and the pull lists stay at the practice | Separate files, marked in the README tables. The hands-off scrub's tests check its outbox never gets a key |
| The hands-off scrub releases nothing it isn't sure of | It waits for `ARMED`, then a second leak check written separately. A failure moves the file to quarantine |
| Reports and logs never quote a patient | Counts and column headers only, and output names built from a fixed word list |

## What we plan for

- **A helpful change that adds a request.** A font, an analytics tag, an error reporter or a script from another site would each break the first promise.
- **A leak through a side door.** File names, sheet names, error messages, log lines and totals rows have to be treated like cells.
- **An export we haven't seen.** Billing systems name and lay out columns differently. When a rule can't tell, it drops the column or blocks the run, and says so.
- **One mistake made twice.** `deid_watch.py`'s leak check is written apart from `deidentify.py`'s rules on purpose. Sharing code between them would let one bug through both.
- **Real data in a public repo.** Samples and tests are made up. A real export never goes in, even with the names removed.

## Not worth guarding

- Someone who already controls the practice's computer. They have the original files.
- The code being public. Being readable is how a practice's IT person checks the promise.
- A person keeping a column on purpose with `--keep`. They get the name and number checks, and the record says what was kept.
- The website host seeing that a page was opened, as any host does. It never sees a file.

## Limits we state openly

No software can confirm Safe Harbor's second condition, that the practice has no actual knowledge the copy could identify someone (45 CFR 164.514(b)(2)(ii)). A name in lowercase, or in a script without capitals, can still get through a kept text column. The README and the record both say so. A change that makes either warning harder to see is a security change.

## When you're unsure

Drop it, block it or ask. A dropped column costs a practice a rerun. A leaked one can't be taken back.
