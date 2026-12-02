Verdict: changes needed (round 3, owner decides)
Reviewed: 755f94ad1820d8eeaeef26c4e314a61c3ce5edd7

Round 3, December 2, 2026, the last round. It covers the one commit since round 2 (`755f94a`): `deidentify.py`, `deidentify.html`, `README.md`, `tests/test_deidentify.py` and the updated pull request description. The brief is `CLAUDE.md` with `reviews/README.md`, and the severity rules are the public starter's `REVIEW.md`, as before. The commit touches nothing in `scripts/`, `.github/` or the reviewer file. The round 2 review is in the branch history at `64fa147`. Every probe below ran on made-up rows written for this review. Sample data.

One Important finding is left, and it is the remainder of round 2's. It sits in one sentence of the record line for a column kept by hand. The default path is sound: free text drops, the named payer columns stay, and the page and the script agree. This is round 3, so the owner decides whether that sentence is fixed before the merge or after it.

## Round 2 findings

- **Important 1, partly fixed.** With no person column in the file, and with the patient column headed Client, the record now says "No patient name column was found to check it against." `README.md:168`, `deidentify.html:180` and `deidentify.py:26-32` now bound the patient name check to A to Z and accented Latin letters up to U+024F, and say a Vietnamese or Cyrillic name can come through. What is left is a file with a person column that holds no names, which is the Important below.
- **Nit 1, fixed.** "Sarah McQuellan", "DeShawn Oskendale", "Ian MacTavish", "Łukena Šimkovar" and "Jana Šimkovar" all became `[name]` in a kept note.
- **Nit 2, unchanged by design.** Primary Payer Desc and Patient Insurance Name still become `[name]` when kept by hand, and the description now lists Patient Insurance Name as open.
- **Nit 3, fixed.** `deidentify.py:422`, `deidentify.html:545`. A Service column that the content rule dropped gets the capitalized check when kept, and "written by Tobrin Oskendale" became "written by [name]".
- **Nit 4, fixed.** With "Vashmere, Marrek" in Responsible Party, "aunt marrek vashmere (resp party) called" came out as "aunt [name] [name] (resp party) called".
- **Nit 5, fixed.** Primary Care Plan and Primary Treatment Plan drop. Reason Cd and Remark Cd keep.
- **The lookbehind is gone.** `deidentify.py:119`, `deidentify.html:277`. Both files now capture the character in front of a name and put it back. No lookbehind is left in either file.

## Checked this round

- 238 passed, none skipped, and the header test has 52 cases. Both match the description.
- `classify` gave the same answer on the page and in the script for 111,832 generated headers.
- The page and the script wrote byte-identical files on seven more files with columns kept by hand. One was 400 rows of random text over every letter the patterns read.
- The new patterns took under half a second on each of the most awkward texts tried, 4,600 to 9,600 characters long.

## Important

1. **The record still says the row's patient name became `[name]` when no name column was read.** `deidentify.py:519` and `545`, `deidentify.html:618` and `637`. The sentence now depends on `name_source` (`deidentify.py:343-346`, `deidentify.html:485-488`), and that test passes for any dropped column whose header has a person word, whether or not the column holds names. Patient Sex, Patient Gender, Patient Language and Last Activity all pass it. On a file with Enc#, Patient Sex, Payer Name, Paid Amt and Notes, and no name column, with Notes kept by hand, "zorvia called", "QUELLWRIGHT no show" and "Zorvia rescheduled" all came through unchanged, in the script and on the page. The record said "This row's patient name, where written in Latin letters, became [name]." With Patient Gender in place of Patient Sex the notes came through the same way, the word "female" in each note became `[name]`, and the record counted 24 names replaced. A report run without names but with the patient's sex or language is a likely thing to share, and the record travels with the copy.

   What closes it: the sentence appears only when a column that holds names was read, for example one whose header has name, first or last, or is a bare Patient, Guarantor or Responsible Party.

   Also in that sentence, and not blocking: "where written in Latin letters" is looser than the bound the README now gives. Vietnamese is written in Latin letters, and with the row's own "Nguyễn, Thị" a kept note still came out as `f/u [name]ị [name]ễn` under that sentence.

## Nit

1. **A header with cd now keeps, where main dropped it.** `deidentify.py:87`, `deidentify.html:249`. Adding cd to the code words keeps Reason Cd, and it also keeps any header whose only known word is cd. A made-up name typed into a Stat Cd column was in the default copy on this branch and was dropped on main. Of 200,000 random headers, 233 moved from drop to keep against main, all through cd, so round 2's line that no header moves toward keep no longer holds. County Code and its like already kept on main, so cd only catches up with code.

2. **The README's Plan sentence misses the new exception.** `README.md:166`, `deidentify.py:142`, `deidentify.html:291`. It says Plan stays when a name, type or ID word sits beside it. Care Plan Name, Managed Care Plan Name and Treatment Plan Type now drop, and Therapy Plan ID drops where it was a random code. The description says so and the README doesn't. The error is in the safe direction.

3. **The record says a column "was checked for names" when no check ran.** `deidentify.py:544-548`, `deidentify.html:636-639`. On a file with no person column, the line for Sv It Desc kept by hand read "It would drop by default, so it was checked for names. No patient name column was found to check it against. It names a payer or code, so its capitalized words stay." Every fact after the first sentence is right, and the first sentence isn't.

4. **A sentence in the description points at the wrong thing.** Under "Still open", "The README and page now say both" now follows the sentence about Patient Insurance Name, which neither the README nor the page mentions.

## Not verified

- The page was not run in Safari before 16.4. The lookbehind that would have stopped it there is gone, and nothing else in the new patterns is newer than the rest of the page.
- No real export was opened. Which headers a report without names would carry rests on general knowledge.
- Columns kept by hand were probed with CSV input only.
- The browser tests and probes ran in an installed Chrome through Playwright, since no bundled Chromium is on this machine.
- The watcher was not run outside its own tests.
- `python3 scripts/check_reviews.py`, run with this file in place and not yet committed, printed that the file is not `Verdict: ready` and exited 1, which is the design for this verdict.
