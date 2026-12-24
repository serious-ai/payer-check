# What these tools protect, and from whom

Use this to decide how careful a change needs to be. `README.md` explains how each tool works, and `CLAUDE.md` wins wherever the two disagree. Keep it to one page.

Owner: Serious AI Partners. Last checked against the code: December 24, 2026.

The tools read a practice's own billing and accounting files. Those files can name patients. The promise is that they never leave the computer they're on, and `main` is the live website, so a mistake here reaches practices as soon as it merges.

## What matters most

1. A practice's files stay on the computer they're opened on, and no tool or demo page sends anything anywhere (owner, November 23, 2026).
2. A copy the de-identifier calls shareable is de-identified under Safe Harbor (owner, November 23, 2026).
3. The hands-off scrub runs without AI on the computer it's installed on, and releases only a copy that passed its leak check (owner, November 24, 2026).

## What must never break

| Promise | What holds it |
| --- | --- |
| The pages send nothing anywhere | A Content Security Policy of `default-src 'none'; connect-src 'none'` on every tool and demo page, and a test for each that records every request a browser makes. The home page is `README.md` in GitHub's theme. It has no policy, loads one outside script and takes no files |
| The page and the script give the same answer | Tests that require byte-identical files from the same input |
| The de-identifier drops what it doesn't recognize | Unknown columns and free text are dropped by default, and the record names every dropped column. Three narrow kinds stay: a column whose filled cells are all yes, no, y, n, true, false, open or closed; a status column whose every cell is one to six words with no digit, either a fixed phrase (On Hold, Past Due, N/A, Zero Balance) or made only of words from two fixed lists with at least one from the stand-alone list (Open Balance, Not in Ins Aging). No stand-alone word is on the US Census surname lists (1990 and 2000) or given-name list (1990). The other list holds joining words, some of which can be names (In, Due, Balance, Zero), so its words never make a cell alone, and a cell that is only yes, no, y, n, true or false drops a status column; and a reason or remark code column, cut to its codes (CO-16, N290) with every other word removed and counted |
| A file with no header row stops | The script and the page stop when the row taken as the headers reads like a patient's line: a date, five or more digits, a phone, email, Social Security number or street address shape, a Last, First name (a comma or semicolon beside a word no header uses), a value that turns up again in its column below, or fewer than two cells, or fewer than half of those with a letter, holding a word that names a column. The leak check tests that row too, before anything else, with a list of its own, narrower in places. The message quotes no cell. See the limits below |
| The visit-code key, the name key and the pull lists stay at the practice | Separate files, marked in the README tables. The hands-off scrub's tests check its outbox never gets a key |
| The hands-off scrub releases nothing it isn't sure of | It waits for `ARMED`, then a second leak check written separately. A failure moves the file to quarantine |
| The hands-off scrub's log and leak-check report never quote a cell | Counts and column headers only, and output names built from a fixed word list. A header row that reads like a line of data stops the run before any header is quoted |

Gaps we know of, beyond the limits below and the ones the README and the verify skill name for users and testers, are tracked privately because this repo is public. Ask the owner for that list before changing how a file is read, what a column keeps or what a message or log line says, so a change doesn't widen one. A change that closes one ships its fix and its test together, worded neutrally.

## What we plan for

- **A helpful change that adds a request.** A font, an analytics tag, an error reporter or a script from another site would each break the first promise.
- **A leak through a side door.** File names, sheet names, error messages, log lines and totals rows have to be treated like cells.
- **An export we haven't seen.** Billing systems name and lay out columns differently. When a rule can't tell, it drops the column or blocks the run, and says so.
- **Files linked on purpose.** Files moved into the watched folder together share visit codes when each one leads with the same visit or claim number header (its first coded column), so the copies match visit by visit. MRN, account and member numbers never link, and a file whose first coded column is one of those keeps codes of its own. The shared codes come from the system's random source, not from the visit numbers, and each file's key stays at the practice. Linking is for one practice's files at a time, since two practices' visit numbers could match by chance.
- **One mistake made twice.** `deid_watch.py`'s leak check has its own rules, written apart from `deidentify.py`'s on purpose. It still uses `deidentify.py` to read the file, find its header row and read its dates, so a mistake there can get through both. An 835 is the exception in part: the leak check also reads its raw segments with a reader of its own, so a mistake in the de-identifier's 835 reader that put a patient's name or a claim, member, check or reference number in a kept column, dropped a line, or read a file that isn't one 835 the same way throughout, is caught there. It takes characters that show nothing out of the cells by rules of its own, not the de-identifier's. Both once took the first line of a file with no header row as its headers, which is why the leak check now tests that row with its own rules before anything else.
- **A change that skips review.** `main` is the live site, so the required tests and the review have to pass before a merge. Never turn one off to get a change out.
- **Real data in a public repo.** Samples and tests are made up. A real export never goes in, even with the names removed.

## Not worth guarding today

Effort here slows the work and protects nobody yet. Each line says what would change the answer.

- Someone who already controls the computer a tool runs on: the practice's, or the encrypted laptop of a business associate that de-identifies for it. They have the original files, and the hands-off scrub's quarantine and keys stay on that same computer. That changes if a tool ever keeps a copy on any other computer or online.
- The code being public. Being readable is how a practice's IT person checks the promise. That changes if a tool ever needs a secret to run.
- A person keeping a column on purpose with `--keep`, and the record says what was kept. A column that would have been dropped then gets the name and number checks. One that would have been coded, cut to a year or capped at 90+ gets only what every kept column gets (emails, links, phone and Social Security numbers, IP addresses, dates in common written forms, standalone numbers of six or more digits, names after a label like Patient:, and two words of one row's names side by side, all replaced), so a shorter number, a name written any other way or an age over 89 stays. Keeping an identifier, date or age column by hand turns most of its protection off. That changes if an identifier, date or age column is ever kept whole without a person choosing it.
- The website host seeing that a page was opened, as any host does. It never sees a file. That changes if a page ever loads anything after it opens, which the first promise rules out.
- The made-up people and practices in the samples and tests. That changes if anyone proposes a real export as test data, which isn't allowed.

A law, a contract term or a signed agreement goes here only after someone has checked that it doesn't apply yet, with who checked, the date, and what would make it apply. If nobody has checked, it goes to the owner as a question.

## Limits we state openly

No software can confirm Safe Harbor's second condition, that the practice has no actual knowledge the copy could identify someone (45 CFR 164.514(b)(2)(ii)). The README and the record both say so. The header tests can't promise to catch every line of data taken as headers, so the README and the page say to export with the header row on. The checks for names, dates and numbers typed into kept columns, and for files laid out in ways we haven't seen, can't promise to catch every one, so a person should read every kept text column and the record's counts before a copy is shared, a hands-off copy included. The README says where to look. The record says that other names can remain in a column kept by hand that would otherwise drop, and marks every column kept by hand as set by hand. A change that makes either warning harder to see is a security change.

## When you're unsure

Drop it, block it or ask. A dropped column costs a practice a rerun. A leaked one can't be taken back.
