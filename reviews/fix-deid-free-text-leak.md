Verdict: changes needed
Reviewed: b7ab23a8d41247bfe33589fde697ca0cf2a17f5b

Round 2, December 2, 2026. This round covers the one commit since round 1 (`b7ab23a`): `deidentify.py`, `deidentify.html`, `README.md`, the two test files and the updated pull request description. The brief is `CLAUDE.md` with `reviews/README.md`, and the severity rules are the public starter's `REVIEW.md`, as in round 1. The commit touches nothing in `scripts/`, `.github/` or the reviewer file. The round 1 review is in the branch history at `1960f16`. Every probe below ran on made-up rows written for this review. Sample data.

One Important finding, in the record line and the copy for a column kept by hand. Both round 1 Important findings are fixed for the cases they reported, and the default path is still sound.

## Round 1 findings

- **Important 1, fixed for the reported shapes.** The patterns at `deidentify.py:109-116` and `deidentify.html:268-275` now read Latin letters with accents up to U+024F. In a Notes column kept by hand, the row's own "Núñez, José" and "Brénnavar, Zoë" leave nothing behind, and "Tobrin Q. Oskendale", "T. Oskendale", "Mrs. Vashmere", "Dr. Marrek", "Mary-Kate O'Tavisholt" and "Doe, Jane" for a person who isn't the row's patient all become `[name]`. The new test at `tests/test_deidentify.py:296` holds the accent and initial cases, in the script and on the page. What is left of this finding is the Important below.
- **Important 2, fixed for 12 of the 13 headers listed.** Primary Plan and Secondary Plan keep by default again. Kept by hand, Plan, Plan Description, Payer Desc, Insurance Description, Fin Class Desc, CPT Description, Proc Desc and Sv It Desc carried a title-case value through unchanged ("Sample Health Gold", "Sample Plan Part B", "Office Visit Established"), and Payer Description and Ins Desc pass the same header test at `deidentify.py:332-336`. The record no longer counts those words as names. Patient Insurance Name is not fixed and is Nit 2.
- **Nit 1, fixed.** Note Code, Comment Code, Message Code and Text Code drop again. Across 200,000 headers built at random from the tool's word lists, no header moves toward keep against main.
- **Nit 2, fixed but for one header.** Reason Code 1, Remark Code 2 and the second of two Reason Code columns keep. Claim Detail ID is a random code again and Payment Detail keeps. Reason Cd and Remark Cd on their own still drop, now as "not recognized", and Adj Reason Cd keeps as an amount. The description's "code, codes or cd" reads as if all three stay.
- **Nit 3, fixed.** `deidentify.html:510`. A column headed `constructor` drops on the page as in the script, and the accent test file carries that header through the page comparison.
- **Nit 4, fixed.** Patient Type and Employer no longer feed the name words, so "new patient, office visit" comes through whole. Nits 2 and 4 below are side effects.
- **Pre-existing 1, partly taken.** Provider Summary, Service Summary, Provider Cmnt, Proc Descrip and Denial Rsn now drop. The description lists the rest as still open.
- **Pre-existing 2, unchanged.** Insurance Guarantor still keeps as payer details, and the description lists it as still open.

## Checked this round

- 233 passed, none skipped, as the description says. The header test has 49 cases, and the description says 50.
- `classify` moved toward drop or stayed put on every one of the 200,000 random headers compared with main.
- The page and the script wrote byte-identical files on four more files, with columns kept by hand. One of them was 400 rows of random text over every letter the new patterns read.

## Important

1. **The record and the copy say the row's patient name became `[name]` where it did not.** One pattern, three places. Each is a plain statement about the row's own patient, with no "such as" in front of it.
   - **No name column was read.** `deidentify.py:533-536`, `deidentify.html:630-631`. The record line for a column kept by hand always says that this row's patient name in it "became [name]". The words come only from columns the tool reads as name columns (`deidentify.py:449-450`, `deidentify.html:563-566`), and a file may have none. On a file shaped like the suite's own NextGen report (Enc#, Payer Name, CPT, Paid Amt, Sv It Desc, Notes, and no patient column), with Notes kept by hand, "zorvia called", "QUELLWRIGHT no show" and "Zorvia rescheduled" all came through unchanged, in the script and on the page. The record said "this row's patient name and any capitalized full name in it became [name]" and, a few lines down, "1. Names: no name column found." The same follows when the patient column has a header the tool doesn't read as a name, such as Client, which drops as not recognized. The record travels with the copy, so this sentence is the one a practice would rely on.
   - **Latin letters past U+024F.** `README.md:168`, `deidentify.html:180`, `deidentify.py:26-27`. The copy says each word of the row's patient name becomes `[name]` "in Latin letters with or without accents". With the row's own patient "Nguyễn, Thị", a kept note "f/u Thị Nguyễn" came out as `f/u [name]ị [name]ễn`, in the script and on the page.
   - **Another alphabet.** `README.md:168`, `deidentify.html:180`, `deidentify.py:29-30`. The last sentence says a name in another alphabet can get through "unless it is the row's patient's". With the row's own patient "Иванов, Иван", a kept note "f/u Иван Иванов" came through whole, in the script and on the page.

   What closes it: the record sentence depends on whether a name column was read for that file, and the copy says the row's patient name is replaced only in the letters the patterns read, U+0041 to U+024F.

## Nit

1. **Some capitalized full names pass whole.** `deidentify.py:110-111`, `deidentify.html:269-270`. A name with a capital inside it ("Sarah McQuellan", "Ian MacTavish", "DeShawn Oskendale") and a name whose first letter sits past U+00DE ("Łukena Šimkovar", "Jana Šimkovar") are not replaced when the person isn't the row's patient. Round 1's patterns passed them too, and round 1 didn't raise them. `README.md:168` now says a capitalized full name becomes `[name]`, so one more clause there would cover it.

2. **Two payer shapes still become `[name]` by hand.** `deidentify.py:332-336`, `deidentify.html:477-480`. Primary Payer Desc has a word outside the payer, code and description lists, so "Sample Health Gold" came out as `[name]`. Patient Insurance Name drops as a name field, and kept by hand "Sample Plan Part B" in it came out as `[name] [name] [name] B`. It is also read as a name column (`deidentify.py:449-450`), so with "Sample Plan Part B" in it, "Sample Health Gold" in a kept Payer Desc came out as `[name] Health Gold`. The record now says what happened to each, which is why this no longer blocks.

3. **A column the content rule dropped can skip the capitalized-name check.** `deidentify.py:411`, `deidentify.html:537`. A Service column of long, mostly different text drops by default as free text. Kept by hand, its header is a code word, so "written by Tobrin Oskendale" stayed on every row. The record says its capitalized words stay. The header test could apply only when the header rule made the drop.

4. **Person columns without a name word no longer feed the name words.** `deidentify.py:77` and `449-450`, `deidentify.html:237` and `563-566`. With "Vashmere, Marrek" in a Responsible Party column, a kept note "aunt marrek vashmere (resp party) called" came through whole. By the same word list, Emergency Contact, Spouse and Mother are out too, and Guarantor is in. Safe Harbor counts the names of relatives and household members (164.514(b)(2)(i)).

5. **Primary Care Plan keeps by default again.** `deidentify.py:75-76`, `deidentify.html:240`. Adding primary, secondary and tertiary beside Plan also keeps Primary Care Plan and Primary Treatment Plan as "payer or plan details", as main did. This is from `classify` alone, with no file run.

## Not verified

- The new pattern at `deidentify.html:274` uses a lookbehind, which Safari before 16.4 doesn't support. It is built when the page loads, so on such a browser the whole page may stop, where a CSV used to work. No such browser was on hand to run it.
- No real export was opened. Which headers billing systems use rests on general knowledge.
- Columns kept by hand were probed with CSV input only.
- The browser tests and probes ran in an installed Chrome through Playwright, since no bundled Chromium is on this machine.
- The watcher was not run outside its own tests.
- `python3 scripts/check_reviews.py`, run with this file in place and not yet committed, printed that the file is not `Verdict: ready` and exited 1, which is the design for this verdict.
