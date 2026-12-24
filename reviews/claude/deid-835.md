Verdict: changes needed
Reviewed: 9a8520c40437b9b973cbefd6ca5b844be59ebc43

Round 1. Every value below is made-up test data. No input tried put a patient's name, a full date or an identifier in a released copy. The findings are about copies that come out wrong and files that block or pass when they shouldn't.

## Important

- `deidentify.py:422`, `deidentify.html:515`, `deid_watch.py:243`: an 835 hard-wrapped at a fixed width (a line break every 80 characters, a known way X12 files are sent, with `~` as the terminator) is misread, and the scrub releases it. A break inside a segment stays in its element, so a split `SVC` or `CLP` isn't recognized. The tests' small 835 gives three rows as is and two when wrapped at 80. The 99214 line is gone, its CO-45 and PR-3 adjustments are counted as the claim's own (`Claim Adj Amt` 95.00, not 15.00), and one `Place Of Serv` cell holds a line break. Check 13 splits the same way, so it counts two rows as well and passes. The watched folder then deletes the raw file. Take line breaks out of the text when the terminator isn't one, or stop with a message, in both readers, each in its own code. Add a wrapped test to the parity list and the watcher tests.
- `deidentify.py:467`, `deid_watch.py:242-250`, `deid_watch.py:916`: a file that starts with an ISA but isn't fully read as an 835 passes, and its raw file is deleted.
  - An 837 saved as `.edi`, an extension the folder used to skip, is released as a copy with a header row and no lines.
  - Two 835s joined in one file, the second with another element separator or segment terminator, release only the first one's claims. With another component separator, the second one's procedure codes come out blank.
  - Nothing looks at ST01, at whether any claim was read, or at a second ISA's separators. Stop on a transaction set that isn't 835, and either read each ISA with its own separators or stop when they differ. In the watched folder, hold a file with no claim lines instead of deleting it.
- `deid_watch.py:261-262` and `:793`: check 13 blocks correct copies of ordinary 835s because middle initials count as name words. With patient `VANTREE, OSWIN A` and rendering provider `PROVA, OSWIN A`, or patient `PROVA, MAREN A` and the same provider, the provider cell shares two "words" with the patient (one is the letter A), and the run fails with "no two words of one patient's or insured's name share a cell". The same files pass without the shared initial. A common first name and initial is enough, so a larger remittance is likely to hit it. Check 8b already needs two letters or more. Do the same here, and test it.
- `deid_watch.py:276-282`: check 13 also blocks when a REF value is a word or phrase of the payer's name. REF\*CE carries a contract or plan name, not a number (Cigna's 835 companion guide says it sends "OPEN ACCESS PLUS" there). `REF*CE*MEDICARE` with the payer `SAMPLE MEDICARE PLAN`, or `REF*CE*SAMPLE HEALTH` with the payer `SAMPLE HEALTH`, blocks a correct copy. The REF values are compared with `kept_vals` but never with the payer and provider words the copy may hold (`kept_words`). Leave out a REF value with no digit whose words are all in `kept_words`, or skip REF\*CE, and test it.

## Nit

- `deid_watch.py:282`: a five-digit claim number equal to the whole-dollar part of a charge (claim `12345`, charge `12345.50`) blocks a correct copy. It's rare and on the safe side.
- `docs/threat-model.md:35`: it says a reader mistake that put "a name or a number" in a kept column is caught. Check 13 doesn't look at N3 or N4, so a planted town and ZIP code in `Modifiers` passed. Either add those segments or say names and reference numbers.
- `deidentify.html:1173-1181`: a claim number of `__proto__` gets no code on the page and one in the script. This was the one difference in the cell values across 1,500 altered files. The map code isn't new here.
- `deidentify.py:376`: a separator outside the basic Unicode plane stops both tools, with different messages. No real file has one.
- `deidentify.py` (`v` in `read_835`): only the first component of a plain element is read, so two claim numbers that differ after a component separator would share a code. X12 doesn't allow that separator in data.
- SVC05 left out means one unit in the 835 guide. The copy leaves `Units` blank. The README could say so.

## Pre-existing

- `deid_watch.py:632`: check 6 reads five-digit CPT codes as account numbers. A correct copy with 20 or more lines blocks when at least half are five-digit codes and at least 30% of those are distinct: 24 lines with 8 different codes did, as an 835 here and as a CSV on main. The 835 path makes this much easier to meet, since a small everyday remittance looks like that. The sample has only five codes, so it doesn't show. Worth fixing with this branch or right after it.
- `payer_check.py:125` splits segments the same way, so it likely misreads a wrapped 835 too. Not run.

## What was checked

- **Tests:** 946 passed (`test_deidentify.py`, `test_deid_watch.py`), 35 passed (`test_page.py`, `test_cli.py`, `test_anesthesia.py`) and 59 passed (`test_pnl_normalizer.py`), nothing skipped. These match the description.
- **Scrub runs:** the CSV sample passed, its headerless copy blocked with the header message, the 835 sample passed with four remittance checks (32 rows), and two CSVs together and two 835s together each said the codes are shared.
- **Page by hand:** the 835 sample at 1280 and 390 pixels saved all three files, with no outside request and no sideways scroll. A damaged 835 showed the fixed message and quoted nothing.
- **Layout:** the CLP, CAS, NM1 (QC, 82), MIA, SVC, AMT\*B6, LQ\*HE, TRN02 and DTM 405 positions or codes agree with published payer and CMS companion guides for 005010X221A1, as far as each names them. The guide itself is sold by X12 and wasn't opened, so NM1 74 and GB, MOA03 to 07, SVC06 and DTM 050, 150, 232 and 472 rest on the reviewer's knowledge of it. Claim adjustments land once, on the first line, and the PR share is the line's own.
- **Never read:** REF, N3, N4, PER, PLB, the BPR bank fields and the ISA and GS sender ids have no path into a column. None of the sample's values for them reached the copy or the record.
- **Page and script:** 1,505 files (altered 835s, odd numbers, hidden and non-Latin characters, UTF-16) gave two differences, both listed as nits.
- **CSV and Excel:** both samples give the same three files as main apart from the version line, and `tools/make_deid_sample.py` rebuilds every sample byte for byte.
- **Independence of check 13:** it has its own decoding, splitting and row count. Planted reader bugs that put a patient's name, a claim or check number or a bank account in a kept column were all caught. It passes when both readers misread a file the same way, as in the first two findings.
- **Versions:** 0.5.3 and 0.4.3. Nothing under `scripts/`, `.github/` or the reviewer file changed.
