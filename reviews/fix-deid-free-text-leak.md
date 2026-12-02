Verdict: ready
Reviewed: 4dfdc99c6ef35b53dc82e9ca899399d384b7233a

Round 4, December 2, 2026. This is the confirm-only pass that follows round 3, where the verdict went to the owner, and the owner chose to run it. It checks that the round 3 findings are fixed, raises nothing new and writes the final verdict. Earlier rounds are in the branch history: round 1 at `1960f16`, round 2 at `64fa147` and round 3 at `95405fa`. The brief is `CLAUDE.md` with `reviews/README.md`, and the review rules are the public starter's `REVIEW.md`, as before. Every probe below ran on made-up rows written for this review. Sample data.

No Important finding is open. Round 3's Important is fixed as round 3 defined the fix, and its four nits are fixed. Two limits of the fix are written under it so the record of this branch is complete. Neither blocks the merge.

## What was reviewed

The head commit is `4dfdc99`, the one commit of fixes since `755f94a`, which round 3 read. `git diff --name-only 755f94a 4dfdc99` lists `README.md`, `deidentify.html`, `deidentify.py`, `tests/test_deidentify.py` and this file. The branch changes nothing in `scripts/`, `.github/` or the reviewer file. The updated pull request description was read against the code.

## Round 3 findings, final state

- **Important 1 (the record said the row's patient name became `[name]` when no name column was read). Fixed.** `deidentify.py:343-348`, `deidentify.html:486-489`. A column now feeds the name check only when its header has name, fname or lname, or is made only of person words, such as a bare Patient, Guarantor or Responsible Party. Round 3's file was run again with Enc#, Patient Sex, Payer Name, Paid Amt, Notes and Sv It Desc, and with Notes and Sv It Desc kept by hand. The Notes line says "No patient name column was found to check it against." The patient-name sentence is gone. "zorvia called", "QUELLWRIGHT no show" and a note with the word female in it came through unchanged, and no name was counted. Patient Gender, Patient Language and Last Activity in place of Patient Sex gave the same result, in the script and on the page. Patient Name, Last Name, First, Patient, Pt, Guarantor, Insured and Responsible Party still feed the check, and with each one "zorvia" in a kept note became `[name]`. The other half of that sentence is tighter too. It now reads "where its letters are A to Z or accented Latin letters up to U+024F" (`deidentify.py:550`, `deidentify.html:641`), which is the bound `README.md:168` gives.

  Two limits are left by the fix. Both sit in the path where someone keeps a dropped column by hand, and both belong on the description's "Still open" list.

  - **A header made only of person words counts as a name column, whatever it holds.** With a bare Emergency column of Y as the file's only person column, the Notes line still carried the patient-name sentence and "zorvia paid" came through. This is the rule round 3 named as closing the finding, and a file whose only person column is a bare Emergency, Contact or MI is far rarer than one with Patient Sex.
  - **Fewer columns feed the check than at `755f94a`.** Guarantor 2, Insured 2, Emergency Contact 1, Patient Nm and Patient Full no longer do, since a number or an unknown word fails the only-person-words test. `deidentify.py:346` keeps the digits that `names_only` at line 339 leaves out. With Patient Name beside Guarantor 2, "zorvia paid" in a kept note came through, where `755f94a` wrote "[name] paid". The record stays true in each case tried. With only Guarantor 2, or only Patient Nm, it says no patient name column was found. With Patient Name beside Guarantor 2 it claims the patient's name and nothing more. Guarantor Name 2 is still read. `README.md:168` promises the check for "a guarantor, relative or other person's name column". That holds when the header has the word name or is a bare person word, and it doesn't hold for Guarantor 2. Of 300,000 generated headers, 3,427 stopped feeding the check and none started. That count includes the headers the fix meant to stop, such as Patient Sex.

- **Nit 1 (cd as a code word). Fixed.** `deidentify.py:87`, `deidentify.html:249`. cd is out of the list. Stat Cd and a bare Cd drop as not recognized, as on main. Of 200,000 random headers, none moved toward keep against main. Reason Cd and Remark Cd now drop as not recognized, where main and `755f94a` kept them. That reverses round 2's nit 5 in the safe direction. For Reason Cd, `tests/test_deidentify.py:258` expects it and the description says it. Remark Cd is in neither. Proc Cd, Dx Cd and Adj Reason Cd keep, as on main.
- **Nit 2 (the README's Plan sentence). Fixed.** `README.md:166` now gives the care, treatment and therapy exception, with Primary Care Plan and Care Plan Name as its examples. Both drop, and so do Managed Care Plan Name, Treatment Plan Type and Therapy Plan ID.
- **Nit 3 (a line said "checked for names" when no check ran). Fixed.** `deidentify.py:545-547`, `deidentify.html:638-639`. On a file with no name column, the lines for Sv It Desc and Payer Desc kept by hand read "It would drop by default. No name check ran: no patient name column was found, and it names a payer or code, so its capitalized words stay." The Notes line in the same file still says it was checked, and that is true: "spoke with Tobrin Oskendale" became "spoke with [name]".
- **Nit 4 (sentence order in the description). Fixed.** Under "Still open", "The README and page now say both" follows the two sentences it covers, and the Patient Insurance Name sentence comes after it. `README.md:167-168` and `deidentify.html:179-180` do say both.

## Checks

- The full suite gave 239 passed, none skipped, which matches the description and the thread. The header test has 53 cases, as the description says.
- `classify` gave the same answer on the page and in the script for 90,015 generated headers.
- The page and the script wrote byte-identical files on 160 generated files, each with one to three person columns and one to five columns kept by hand, and on the five files behind the two limits above. The page ran in an installed Chrome 158 through Playwright.
- On `4dfdc99`, `test` and `licenses` passed on both the push run and the pull request run.
- Before this file was written, with the round 3 review in place, `python3 scripts/check_reviews.py` printed `reviews/fix-deid-free-text-leak.md: not 'Verdict: ready'. Fix the Important findings and re-run the reviewer.` and exited 1, which is the design for that verdict.
- With this file in place and not yet committed, it prints `reviews: ok, Fable review ready for 4dfdc99` and exits 0.

## Important

None.

## Nit

Nothing new.

## Pre-existing

None.

## Not verified

- No real export was opened. How often a report carries a bare Emergency column or a numbered guarantor column rests on general knowledge.
- The page ran in Chrome only.
- Columns kept by hand were probed with CSV input only.
- The watcher was not run outside its own tests.
