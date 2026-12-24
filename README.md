# Payer check

See what each insurance company really costs your practice, from your own payment files and your contracted rates. Free to use.

**[Open the payer check](https://check.seriousai.partners/payer-check.html)** in any web browser. There's nothing to install and no sign-up.

**Your files never leave your computer.** The page works like a calculator inside your browser. Nothing is uploaded, not to us and not to anyone else, and it works with your internet turned off. Your IT team can verify that in a few minutes (steps below).

You'll need two things your billing team already has: the insurance payment files (835s, also called ERAs) from the last 90 days or so, and a spreadsheet of your contracted rates. The page has a template for the rates.

The rest of this page is for whoever checks the tool on your behalf.

For each payer: claims, dollars paid, denied claims (valued at your contract rate), visits paid at a lower code than billed, lines paid short of contract, reversals, days to pay, the staff time all of that takes, and one number that pulls it together, the cost for every $100 the payer paid you.

Anesthesia groups get the same check priced the way anesthesia is paid: base units plus time units, times each payer's conversion factor, times the share the modifier pays. Every line paid short is put down to its reason: a conversion factor below contract, base units short, time cut, or a medical direction cut.

## Your files never leave your computer

The check runs on your machine, in a browser tab or in a Python script. Nothing is uploaded, and neither one has any code that talks to the internet.

How a practice's IT person can verify it:

1. **Run it offline.** Download `payer-check.html`, turn off Wi-Fi (or unplug the network cable), open the file and run it. It works the same.
2. **Watch the network.** Open the browser's developer tools, go to the Network panel, and run a check. The list stays empty.
3. **Read the policy.** The page's first lines carry a Content Security Policy (`default-src 'none'; connect-src 'none'`) that tells the browser to block every fetch, upload and outside file the page could ask for. The policy doesn't cover the page sending the tab somewhere else, so the page has no links or code that open another site, and the test below watches for that too.
4. **Read the code.** The page is one file, about 770 lines, with nothing loaded from anywhere. The Python script uses only the standard library.
5. **Check the test.** `tests/test_page.py` opens the page, runs the sample remits (the GI sample and the anesthesia sample) through it, saves every output, waits a few seconds, and records every request the browser makes and every window it opens. Any request or new window fails the build, and it runs on every push.

The patient's name in the 835 (the NM1\*QC segment) is never read.

## Use it in a browser

1. Open `payer-check.html` (double-click it, no install).
2. Choose the folder your clearinghouse saves remits to, or pick the files.
3. Choose your fee schedule CSV. For anesthesia, also choose a base units CSV.
4. Click Run the check, then save the results.

## Use it from the command line

Python 3.9 or newer, nothing to install.

```bash
python3 payer_check.py path/to/835-folder path/to/fee-schedule.csv --out payer-check-output
```

For anesthesia, add `--base-units path/to/base-units.csv`.

Options: `--hourly 30.00` (staff cost an hour), `--writeoff-pct 46.0` (share of denied dollars never recovered), `--slow-days 30`.

The page and the script share one logic, and the tests require them to write byte-identical files from the same input.

## What goes in

- **835 files.** Every file under the folder (subfolders included) with an `.835`, `.txt`, `.edi`, `.x12`, `.era` or `.rmt` extension that starts with an ISA segment.
- **A fee schedule CSV** with the columns `payer`, `cpt` and `contracted_allowed`, plus an optional `effective` date (YYYY-MM-DD) for rates that change partway through. Extra columns are ignored. The payer name has to match the payer name in the 835 (the N1\*PR segment), case aside. A payer with no rows is named in the results and left unpriced. Anesthesia contracts use the extra columns under [Anesthesia](#anesthesia).
- **A base units CSV** (anesthesia only) with a code column (`cpt`, `code` or `hcpcs`) and a column with "base" in its name. See [Anesthesia](#anesthesia) for where the numbers come from.

## What comes out

| File | What's in it | Patient-level fields |
|---|---|---|
| `summary-by-payer.csv` | One row per payer | None |
| `summary-by-payer-and-code.csv` | One row per payer and billed code | None |
| `chart-pull-list.csv` | Every flagged line (paid at a lower code, paid short, denied) with the patient account number, so your team can pull the chart | Yes. Keep it on your computer. |
| `anesthesia-by-payer.csv` | Written when the remits hold anesthesia codes. One row per payer: lines checked, contract and paid dollars per unit, and the gap by reason | None |
| `anesthesia-pull-list.csv` | Written when the remits hold anesthesia codes. Every anesthesia line paid short, with its minutes, units, modifiers, conversion factors and the gap by reason | Yes. Keep it on your computer. |

Every row starts with a `source` column that says where its numbers came from: the files they were read from, the scope (this practice only) and the dates of service. In `summary-by-payer.csv` it also names each outside assumption behind the cost columns and its scope, such as the 46% write-off share (Premier, March 21, 2024, a national figure). Files built from the sample remits say "Sample data" and "made-up practice" on every row. A table with no source tag stops the run instead of being written, and `tests/test_cli.py` holds that check.

## How it decides

- **Denied:** the line paid nothing and allowed nothing.
- **Paid at a lower code:** an office visit (99201 to 99205, 99211 to 99215, 99241 to 99245) paid at a lower level than billed. The gap is your contract rate for the billed code minus what was allowed.
- **Paid short:** paid at the code billed, with the allowed amount more than 50 cents under your contract rate for that date of service.
- **Reversal:** a claim the payer took back (claim status 22). The line counts once, at its last version.
- **Days to pay:** from the date the payer received the claim (DTM\*050) to its first payment. Claims without a received date are left out of the days, and the summary says how many were counted.

**Cost per $100 paid** adds the dollars paid short (lower codes and short pays), the share of denied dollars never recovered, and staff time, then sets it against what the payer paid. The inputs are assumptions you can change:

- Staff minutes each time a claim needs handling again: 20 to work a denial, 15 to review a visit paid at a lower code, 5 for a short pay, 10 to re-post a reversal, 6 for a status check on a claim unpaid after 30 days. These and the $30 hourly cost are illustrative.
- 46% of denied dollars never recovered. That's the rest of Premier's figure from its survey of hospitals and health systems on 2022 claims (March 21, 2024: 54.3% of claims private payers first denied were eventually paid). It's a hospital figure, and the 54.3% counts claims that were worked, so put in your own rate if you track it.

What a remit can't show stays out: prior authorization hours, records requests, portal and phone time, credentialing.

## Anesthesia

Codes 00100 to 01999 from a payer with a `conversion_factor` row are priced as anesthesia:

(base units + time units + physical status units) × conversion factor × the modifier's share

The rules come from Medicare's Claims Processing Manual, chapter 12, section 50 (the copy issued May 7, 2026). Time units are anesthesia minutes divided by 15, rounded to one decimal place. QK, QX and QY pay the medically directed rate of 50%. AD pays 3 base units, and 01996 gets no time units. Commercial contracts differ, so each of these is a column you can set per payer.

| Column | What it holds | When blank |
|---|---|---|
| `conversion_factor` | Dollars per unit, up to four decimals (for example 62.00). This is what makes a row an anesthesia row. Leave `cpt` blank for every anesthesia code, or name one code for a different rate. | Not an anesthesia row |
| `time_unit_minutes` | Minutes in one time unit | 15 |
| `time_rounding` | `tenth` (one decimal place), `up` (every started unit counts) or `down` (whole units only) | `tenth` |
| `modifier_pct` | The share each modifier pays, such as `QZ=85` | AA, AD and QZ 100, QK, QX and QY 50 |
| `physical_status_units` | Units the contract adds for physical status, such as `P3=1 P4=2 P5=3` | None, as Medicare pays |
| `max_minutes` | A cap on time for a code, such as `01967=435` | No cap |
| `base_units` | This payer's base units for the code on this row, when they differ from the base units file | The base units file |

A row for one code carries its own terms, so fill in every column that applies there too. UnitedHealthcare's commercial anesthesia policy (2026R0032A, February 15, 2026 version) is one example of why the columns exist: its modifier table pays QZ at 85%, it uses the ASA's base values, and its Obstetric Anesthesia Services section caps labor epidurals (01967) at 435 minutes. Payers carve out exceptions by state and plan, so price from the contract and policy that apply to your practice.

**Base units.** CMS posts its base units on the [Anesthesiologists Center](https://www.cms.gov/medicare/payment/fee-schedules/physician/anesthesiologists-center) page. As of November 2026 the newest file there is the 2022 one, and the page says the base units are unchanged for 2026 and 2027. Save it as a CSV with a code column and a base units column. A payer that uses the ASA's values instead needs those in its `base_units` rows. This repo ships no base units table. The sample's file covers only its ten codes and isn't meant as a reference.

**Medicare's conversion factor.** For dates of service from January 1, 2027, CMS's final rule puts the national anesthesia conversion factor at $20.1056 for clinicians who aren't qualifying APM participants and $20.3068 for those who are (CMS-1848-F, 91 FR 70992, November 9, 2026, page 71653). For 2026 dates of service it's $20.4976 and $20.5998 (CMS-1832-F, 90 FR 49266, November 5, 2025, page 49961). Medicare pays by locality, so a Medicare row should carry the factor your Medicare contractor lists for your locality, not the national one, with a new row effective 2027-01-01.

**What it reads from the 835.** The procedure code and modifiers (SVC01, and SVC06 when the payer changed them), the minutes paid (SVC05) and billed (SVC07, or SVC05 when the payer paid what was billed). Medicare and UnitedHealthcare both require anesthesia time on the claim in minutes, and the check assumes the remit's units are those minutes. A remit with no units is left unchecked and counted.

**How it decides.** A line is short when the contract price is more than 50 cents above what the payer allowed. The gap is split in this order, and the parts add up to the gap to the cent:

1. **Medical direction cut:** the payer paid at a lower modifier share than billed (QZ billed, QX paid).
2. **Time cut:** fewer minutes paid than billed, past any cap in the contract, or time cut to whole units where the contract counts tenths.
3. **Base units short:** physical status units missing, or what's left equals whole base units at the contract rate, to within 2 cents.
4. **Conversion factor short:** whatever is left.

One line can't always tell a base unit cut from a lower conversion factor, because both can come to the same dollars. The pull list shows the conversion factor each line was paid at, so whoever works the list can see which it is across a payer's lines.

The anesthesia gap counts toward cost per $100 paid, with 5 staff minutes for each claim paid short. A denied anesthesia line is valued at its contract price.

## Try it with the sample

`sample-data/` holds 90 days of made-up remits for a made-up practice, plus its fee schedule, and `sample-data/anesthesia/` does the same for a made-up anesthesia group. See [sample-data/README.md](sample-data/README.md). It is Sample data, labeled that way on every surface, and the numbers it produces are not results.

```bash
python3 payer_check.py sample-data/835 sample-data/fee-schedule.csv
```

```bash
python3 payer_check.py sample-data/anesthesia/835 sample-data/anesthesia/fee-schedule.csv --base-units sample-data/anesthesia/base-units.csv
```

## Tests

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m playwright install chromium
```

```bash
.venv/bin/python -m pytest -v
```

- The page makes no network request and opens no other window during a full run and for 3 seconds after the last save. Planted requests in copies of the page (at load, and half a second after a save) get caught, so the recorder is proven to work.
- The page and the script write byte-identical CSVs, on the sample and on a set of edge cases.
- Every planted problem in both samples is found, with the planted reason and gap to the cent, and every decoy is left alone.
- The 835 reader matches the pyx12 reader line for line, and the per-payer numbers match the October 28, 2026 demo's own check (`tests/reference/`).

## De-identifier

**[Open the de-identifier](https://check.seriousai.partners/deidentify.html)** to turn a billing export into a copy that's safe to share under HIPAA's Safe Harbor method (45 CFR 164.514(b)(2)). It runs the same way as the payer check: one file, in the browser, nothing uploaded, with the same Content Security Policy and the same no-network test (`tests/test_deidentify.py`).

Pick a CSV or Excel (.xlsx) export as is (title rows above the headers and total or footer lines below the data are fine), check the columns, and save three files. An Excel file is read from its first visible sheet, each cell under its own column letter, and a CSV can be saved as UTF-8, Windows-1252 (Latin-1 with curly quotes, dashes and symbols, which read as what they are) or UTF-16 (with its byte-order mark). Characters that show nothing come out of every cell: control and format characters (a zero-width space, a soft hyphen, a direction mark, a byte-order mark) and the rest of what Unicode lists as default-ignorable (variation selectors, fillers, tags). Other kinds of space read as a space. Taken out, such a character could run two words of a name together, or a date or a number into the word beside it, so every rule for kept cells and the name checks read each one both ways, as nothing and as a space. A word run into a name that way can be replaced with it, and a cell that held one is never let through as a plain amount, so a number run into an amount that way still gets the rules. A whole-number cell that Excel stores as 99214.0 reads as 99214, and in any file a visit or account number written 4410037.0 gets the same code as 4410037. A file that can't be read stops with a fixed message that quotes nothing from it:

**835 remittance files (ERAs) work too.** A file that starts with an ISA segment (saved as .835, .edi, .era, .x12, .rmt or .txt) is read as one line per service line (SVC), or one line for a claim with none, under fixed column names that the rules below then handle like any export's. The patient's, insured's and corrected names (NM1 QC, IL, GB and 74) drop. The claim, member, insured, payer claim and check numbers (CLP01, NM109, CLP07, TRN02) become codes. The service date (DTM 472, or the claim's DTM 232) becomes its year, the days from service to payment (BPR16, or DTM 405) are worked out first, and the received and payment dates drop. The payer and rendering provider names, procedure codes and modifiers (SVC01, and SVC06 when the payer changed the code), units (one when SVC05 is left out, as the 835 guide reads it), billed, paid and allowed amounts, adjustment group and reason codes with their amounts (CAS), the patient's share (the PR adjustments) and remark codes (LQ, MOA, MIA) stay. A claim's own adjustments sit on its first line only, so a column sum counts each once. Reference numbers (REF), addresses, contact lines, bank details and provider-level adjustments (PLB) aren't read at all, so they never reach the copy. Every line read is a service line, so no title or total rows are looked for. A file wrapped at a fixed width (a line break every 80 characters, say) reads the same as one that isn't, since line breaks are taken out when they don't end the segments. Several 835s joined in one file are read together when they share the first one's separators. Each of these stops with its own message: an ISA segment that can't be read, a transaction that isn't an 835 (an 837 claim file saved as .edi, say), and a later 835 in the same file written with other separators.

| File | What's in it | Share it? |
|---|---|---|
| `<label>-deidentified.csv` | The copy | Yes |
| `<label>-deid-record.txt` | What happened to every row and column, and all 18 Safe Harbor identifiers checked | Yes, alongside the copy |
| `<label>-visit-code-key.csv` | Each code and the original number it replaced | No. It stays at the practice. |

`<label>` is built only from words on a fixed list (cpt, payment, report, remit, claims and the like), or is `export` when the file name has none of them, so `Doe Jane cpt payment report.csv` gives `cpt-payment-report-deidentified.csv`. The record leaves out the file name and the sheet name for the same reason: either can hold a patient's name.

What it does, row by row and column by column:

- **The header row has to be real.** An export saved without its row of column names would make the first patient's line the headers, and headers are printed in the copy and the record. So the scrub stops, on the page and in the watched folder, when the row it would take as headers holds a date (3/14/2026, 14-Mar-26, Mar 14, 2026, 2026/03/14, 3.14.2026, DOB 3/14/62, 14MAR1962, Mar-14-1962, 14th March 1962, 3 14 1962: a month word beside a digit, or three groups of digits, whatever sits between them), five or more digits in a row, an email, phone, Social Security number or street address shape (12 Elm St, PO Box 44), or a comma or semicolon in a cell with a word no header rule knows or a word outside a to z (Doe, Jane; De La Doe, Jane; Doe, Jr., Jane; Doe, Jane (JJ) stop; Last, First, MI, City, State, Zip and Payer Name, Primary don't); when a value in it turns up again in its own column below (a header printed again on each page doesn't count); or when fewer than two of its cells, or fewer than half of those with a letter in them, hold a word that names a column (Date, Amt, Payer, Code, Name, Enc# and the like). The message quotes no cell, and the watched folder's blocked report gives it in plain words. A report with months as its columns (Jan 26, Feb 26) stops too, since those read as dates. These rules can't promise to catch every line of data taken as headers, so always export with the header row on.
- **Every line has to fit under the header row.** A CSV line with more filled cells than the header row stops the run, since an unquoted comma in a name or note would shift that line's values under the wrong column names (the message gives the row number, never its text). Empty cells past the last header are fine. A copy of the header row printed again further down, as on each page of a printed report, is left out, and the record counts it. This can't catch every line a stray comma shifts, so look over the copy before sending it.
- A line under the header with only one cell filled is left out, and so is a line that fills fewer than half of the columns more than half the lines fill. That is the shape of a total, a subtotal or a printed-by or report footer line, whatever its wording or whatever date it carries. A line under a grouped visit, where the visit number and dates print only on the visit's first line, fills the rest and stays. When nine in ten of the remaining lines have a visit number with no space in it or a readable date, a line with neither is left out too, which catches a short footer in a narrow file. The record counts the lines left out, and their text never reaches the copy or the key. A footer line that fills at least half of those columns stays as a data row. A real line can be left out too: one that fills fewer than half the columns (a second payment line holding only a date, an amount and a source), or, in a file where nine lines in ten have a visit number or date, a real line with neither (a self-pay line with no payer ID). The record counts every line left out, so check that count before sending a copy made on this page. The watcher's leak check stops the run instead when a line left out holds a date and an amount or fills at least half of the columns most lines fill, so the hands-off scrub doesn't release a copy that left out a real line of either kind. A narrow file whose footer fills half its columns is stopped the same way. A real line with no date or no amount that fills fewer than half the columns (a line holding only a visit number, a payer and a code, say) can still be left out with the run passing, and only the record's count shows it.
- Account, encounter, claim, member and similar numbers become random codes (164.514(c)). A code isn't made from anything about the patient, and the same number always gets the same code.
- Every date becomes its year. When a service date and a payment date sit side by side, the days between them are worked out first and added as a column, and the payment date is dropped, since a payment year beside the gap could narrow down the service date.
- Names, addresses, phone numbers, birth dates and other direct identifiers are dropped. A person other than the patient named beside a payer word (Insurance Guarantor, Insurance Holder Name, Ins Insured, Financial Responsible Party) is dropped as a person field, not kept as payer details. Patient Insurance and Third Party Payer stay. Ages over 89 read 90+.
- Free text is dropped by default. That means any column whose header has a word like note, comment, memo, message, narrative, summary, reason, description, remark, response, action or info, whoever's column it is (Provider Comments, Insurance Notes, CPT Description, Payer Response and Staff Action drop too), and a bare Plan column, which can be a care plan. Plan stays when a payer, name, type, ID, amount or primary, secondary or tertiary sits beside it (Insurance Plan, Plan Name, Payer Plan, Primary Plan), unless care, treatment, therapy, behavioral or mental sits beside it too, or the header ends in Plan with payment or pay before it (Primary Care Plan, Behavioral Health Plan and Payment Plan drop, and Plan Payment stays). A reason or remark header with a code word in it (Reason Code, Remark Codes, Adj Reason Cd, Claim Adjustment Reason Code, Rsn Cds/Remarks) holds codes, not text, and stays, kept by hand or not, with every word in a cell that isn't shaped like a claim adjustment or remark code (CO-16, PR 1, N290, MA130) removed and counted in the record, and bare numbers removed too from a cell that had other words (CO-16 DOB 3 14 62 keeps CO-16). A code is a group code (CO, PR, OA, PI, CR), a known letter prefix (A, B, D, M, N, P, W, Y, MA) and one to three digits, so an age written as 94F or F94 goes, and stray marks around a code (CO-16*, CO- 16) are dropped, not the code. A cell of bare numbers alone (CO-16 3 14 62) keeps them, since a bare number can be a code, and a date written inside a code cell (16/45) is removed as a date before the codes are read. Initials that match a group code (CO, PR, OA, PI, CR) stay. A header with a name, person, ID or money word beside the code word (Reason Code Patient Name, Reason Code ID, Adj Reason Cd Amt) is dropped as free text. A header with a description word beside it (Reason Code Description) is still free text. A column it doesn't otherwise recognize stays when every filled cell is yes, no, y, n, true, false, open or closed (Still open?), since a flag says nothing about who the patient is. A status column stays too when every filled cell is one to six words with no digit (Open Balance, Not in Ins Aging, Partially Paid, Paid.), and each cell holds at least one of these words, none of which is on the US Census surname lists (1990 and 2000) or given-name lists (1990): open, closed, aging, aged, paid, unpaid, pending, denied, appeal, appealed, settled, active, inactive, voided, outstanding, resolved, unresolved, submitted, resubmitted, rebilled, rejected, accepted, billed, unbilled, adjusted, processed, review, reviewed, writeoff, written, completed, complete, insurance, partially, collections. Beside those, a cell may hold these joining words, which can be names (Balance, Zero and Void are surnames) and so never make a cell alone: not, in, ins, on, hold, due, past, current, full, partial, none, no, yes, off, balance, void, process, zero, write, under. These whole cells stay too, with or without a closing period: On Hold, Past Due, N/A, Zero Balance, No Balance, Balance Due, Past Due Balance, In Process, Write Off, Write-Off, Patient Balance. A column that mixes Yes, No, Y, N, True or False with status words drops, and so does one with a cell holding any other word, a number, a date or a mark. Names from other lists can still match a word here, so check a kept status column before sending.
- A column the header rules would keep is dropped as free text too when at least half its cells read as typed (three or more words, one of them all lowercase and not a joining word like of or de). This runs on any number of rows, so a short export gets it too. In a payer or provider column, whose values repeat, it also needs most of the cells to differ. From 20 filled rows, a kept column is also dropped when most of its cells differ and they average over 25 characters. Payer, provider and code names in capitals or title case, like Sample Health of Texas or OFFICE O/P EST MOD 30 MIN, don't read as typed, and neither does typed text written all in capitals.
- Amounts, codes, payer and provider names stay. Dates, phone numbers, emails, links and numbers of 6 or more digits typed inside them are replaced. A date counts when a month word sits beside a day (1 to 31) or a year, joined directly or by up to two of / . , - or a space (Mar 14, Mar14, March 1962, 14-Mar, 14th of March 1962, Mar/14/1962, March.14.1962, 14MAR2026, 2026 Mar), and in digits as 3/14, 3/14/2026, 3-14-26, 3.14.26, 3.14.2026, 2026-03-14, 2026.03.14 or 20260314, or with spaces or underscores around a four-digit year (3 14 2026, 1962 03 14, 2026_03_14). Other ways of writing a date may not be caught, and a number after a month word that can't be a day or a year, like a group number (OCT 92134), stays. A long number is replaced even when letters touch it (M1234567). In a payer column, and in text kept by hand, a street address with a house number and a street word such as Street, Ave or Rd (1234 Elm Street, 77 N Oak Ave Apt 4, 1234-B Elm St) becomes [address], and so does a PO box. The city, state and ZIP after it stay, and other address shapes (500 Broadway, Highway 6) and an address in any kept column other than a payer column (a code, provider, place, status or any other column) are not caught, so they need a look. The hands-off scrub's leak check stops a run when an address with a street word written out in full (Street, Avenue, Parkway) sits in one of those columns, even a clinic's or a provider's own address. In every kept column, capitalized words and initials after a person label and a colon (Patient:, Pt:, Name:, Signature:, Signed:, Guarantor:, Parent:, Mother:, Father: and the like) become [name], up to six of them, with joining words like de or van allowed between, so `Signature: Jane M. Doe` and `Patient: Jane de la Doe` become `Signature: [name]` and `Patient: [name]`. A label followed by lowercase words, or a seventh word, stays, and a label in front of something that isn't a name (`Plan Name: Sample Gold`) is replaced too. When the file has a column of names, two words of one row's names side by side in a kept cell, or with one middle name between (`DOE JANE`, `Dr. Jane Q. Doe`, `Jane Marie Doe`), on any row of the file, become [name]. First Name and Last Name columns pair up. A joining word like de, la, van or das counts as part of a name only when it ends its part of the name cell (the parts are split at commas, and each name column is its own part) or its part holds nothing else, so Das, Le and Van Le pair but the de and la in De La Zorvia don't. Joining words may still sit between two matched words (QUENNA DE LA ZORVIA becomes [name] DE LA [name]), and a single word of a name stays there, so a payer word that is also a surname (Cross) stays. When a name column holds an organization (a plan or a fund named as the responsible party), its words are hidden in payer cells too, so check the payer column. Employer columns are never read as names. When a row's names give fewer than two such words (Van Zorvia or Le Van Zorvia, where the joining words lead into the next word), every word of them pairs instead, except two joining words together, so a joining word beside the name goes too (Zorvia Van Lines becomes [name] [name] Lines). A name whose counted words are still two without its joining word (Le Jr, Van, where Le leads into Jr) doesn't fall back, so VAN LE in a kept cell stays. A bare Surname column counts as a name column. A payer cell that says self pay (self, cash, private pay or patient responsibility) and holds any other word or number, such as the guarantor's name in `SELF PAY, DOE JANE`, becomes `Self pay`, and the record counts it. Self or cash followed by funded, insured, insurance, fund, balance or administered names a kind of plan (Self Funded, Self-Insured, Self Administered, Cash Balance), so those cells stay. Any other name typed into a kept column (a payer or provider column, or Source or a status), such as a single word of a name or a name with no label and no name column to match, is not caught, so a kept column that might hold a patient's name needs a look before sending. A typed sentence in a few cells of a column of short, repeated values (a note in one row of a Status column) isn't caught either.
- Unrecognized columns are dropped by default too, and the record names every dropped column so someone can keep one on purpose. A column kept that way is checked for numbers and names:
  - Numbers of 4 or 5 digits (a ZIP code, a short account number, a year) become [number], unless a dollar sign before them, or cents or a thousands group after them, marks an amount ($45000, 45000.00, 12,345), or they are a decimal's digits (0.12345). Shorter numbers stay. Numbers of 6 or more digits become [number] in every kept column but an amount column.
  - When the file has a column of names (the patient's, or a guarantor's, relative's or other person's, numbered or not, such as Guarantor 2, Emergency Contact 1 or Patient Nm), each word of every name in those columns, from any row of the file, becomes [name], in any alphabet, whether an accented letter is typed as one character or as a letter and a mark. A header with a name word and a person word counts even beside a free-text word (Patient Name Info). A header with a name word (Last Name, Patient Nm) always feeds the check. A bare person header (Guarantor, Emergency, Contact, MI) feeds it only when at least one of its cells holds a word of two or more letters that isn't a flag or a relationship (Y, No, Self, Mother), so a column of Y and N, initials or phone numbers feeds nothing. A column that feeds the check gives every word of two or more letters in its cell, so a patient named Son or Self is still hidden, and the record says the patient name check ran only when a column fed it. Patient Sex, Patient Language and Last Activity never count.
  - A capitalized full name (Jane Doe, Doe, Jane, Jane Q. Doe, J. Doe, Dr. Doe) becomes [name], and so does any other word of two or more letters with a capital in it (a single name mid-sentence, a name in capitals), except a sentence's first word when only its first letter is a capital (Paid as billed). A column whose header names a payer or a code and its description, such as Payer Desc or CPT Description, skips this step, since its capitalized words are payer and procedure names.
  - The record says which of these checks ran and counts what it replaced without showing it. A name in lowercase, a single name that opens a sentence, or a name in a script without capitals (Arabic or Chinese, say) can still get through unless it's in one of the file's name columns, so read a kept text column before sending it.
- Rows come out grouped by the random code, not in their original order.

What software can't do is Safe Harbor's second condition: the practice confirms it has no actual knowledge that what's left could identify someone (164.514(b)(2)(ii)). The record says so.

From the command line (Python 3.9+, nothing to install):

```bash
python3 deidentify.py "CPT Payment Report.xlsx" --out deidentified
```

`--keep`, `--drop`, `--code` and `--year` take a column name and override its default. The page and the script share one logic, and the tests require byte-identical files from the same input. `sample-data/deid/` holds a made-up payment report, as CSV and Excel (`tools/make_deid_sample.py`).

### Hands-off scrub on a Mac (for a business associate)

`deid_watch.py` runs the same de-identifier unattended for a business associate who receives raw exports on its own encrypted laptop. No AI and no network touch the raw file, and nobody has to open the page.

```bash
bash tools/install-deid-watch.sh --test     # installs a launchd agent, then proves it on the sample file
```

- Drop a raw export (.csv, .xlsx or .txt) or 835 (.835, .edi, .era, .x12 or .rmt) in `~/PHI-Work/inbox` (or point a dedicated browser profile's downloads there). launchd starts the run within a minute, and a file still downloading is left alone.
- **Armed gate.** Nothing runs until `~/PHI-Work/ARMED` exists, holding the date the client's Readiness Notice went out. Until then a raw file sits untouched and the log says so.
- **Independent leak check.** Before anything is released, a second check written apart from the de-identifier's own rules compares the copy against the raw file. It first takes characters that show nothing out of both, found by their Unicode category rather than the de-identifier's list, and reads other kinds of space as a space. Its name checks read each such character in a raw cell both ways, as nothing and as a space, and fail on a name found either way, or on a word of the copy that two words of one row's names make when run together. Its pattern checks read each raw kept cell that held such characters both ways too, every combination when it holds only a few, and fail when what they find in a reading, such as a date beside one, is still in that column of the copy. Such a cell never counts as an amount, so a run of six or more digits in it is looked for whatever follows it. A kept cell with such characters in more than 32 places between two others, or a name cell with them in more than 32 places inside one word, stops the run. It decides for itself which raw lines are data (two or more cells, filling at least half of the columns most lines fill, and with a coded visit number or a date when nine such lines in ten have one), blocks the run when a line it leaves out holds a date and an amount or fills at least half of the columns most lines fill, and checks that no value from a removed, coded or date column or from a line that isn't data reappears anywhere (a value shaped like an amount included, such as a visit number saved as 95005.0), every date column is a year, no kept column looks like a list of account or member numbers (five-digit values under a procedure-code header, or the codes an 835's own service lines hold, count as codes), no phone, email, link, SSN, IP or date pattern in any cell, no age over 89, no name word from a dropped name column, no two words of one row's names from a raw column of names in any one cell of the copy (a joining word counts only where the de-identifier counts it), no street address with a house number and a street word written out in full (Street, Avenue, Road), no person field kept beside a payer word, no kept payer cell that says self pay holds more words, a reason or remark code column holds codes only, the copy and the record are the same whatever the raw file and its sheets are called, and every data row has one output row. Before any of that, it checks on its own that the raw header row doesn't read as a line of data (a date, a long number, a comma or semicolon beside a word that isn't a header word, a phone or email shape, a value repeated below it, or fewer than two headers, or fewer than half of those with a letter, holding a word that names a column, with underscores and capitals read as word breaks), and stops without quoting a header if it does. It also stops when a CSV line has more cells than its header row, and leaves a copy of the header row printed further down out of the data, counting it. For an 835 it also reads the raw segments again, apart from the de-identifier's reader, and fails when a name word of a patient or insured (any NM1 but the rendering provider, a payer or the payee), two words of one such name in one cell, or a claim, member, check, bank account or reference number turns up in the copy, or when the copy doesn't have one row per service line (or per claim with none). It also fails on an 835 with no claim at all, so the raw file is held rather than deleted, and on a transaction that isn't an 835 or a later ISA with other separators, which the de-identifier stops on too. Words and values the raw file also holds where the copy may keep them (a payer or provider name, a code, an amount) aren't counted. The tests plant more than twenty kinds of leak, and three kinds of real line left out as a footer, and require it to catch each one.
- **Pass:** only `-deidentified.csv`, `-deid-record.txt` and `-leak-check.txt` go to `~/Serious-AI/deid-outbox`, and a test checks that the visit-code key never does. The key goes to `~/PHI-Work/keys-for-practice` (mode 600) to hand back, and the raw file is deleted. **Fail:** nothing is released, the raw file and outputs move to `~/PHI-Work/quarantine`, and the outbox gets a `-BLOCKED.txt` report.
- **Files dropped together are linked.** When two or more files in one run lead with the same visit or claim number header (Enc# and Enc # count as one, and so do 4410037 and 4410037.0; MRN, account and member numbers never link), that column gets one set of random codes across them, so a denial report and a payment report can be matched visit by visit. The shared codes come from the system's random source, not from the visit numbers, each file's own key goes to `keys-for-practice`, and each record and leak-check report says the codes are shared. A run waits until the inbox has been quiet for 20 seconds, so to link two files, download both somewhere inside `~/PHI-Work` first and move them into the inbox together. Drop one practice's files at a time, since two practices' visit numbers could match by chance. Drop a file alone for codes of its own.
- Reports and the log hold counts and column headers only, never a cell value. Output names come from a fixed word list plus the run time, so a raw file name can't carry a patient name out.
- `python3 deid_watch.py status` shows the gate, waiting files, keys to return and quarantined runs. `--remove` uninstalls the agent and leaves the folders.
- The agent runs its own copy of `deidentify.py` and `deid_watch.py`, made when the install script last ran. Run the install script again after an update. The leak-check report names both versions and the de-identifier's sha256, so a run shows which copy did the work.

## P&L normalizer

**[Open the P&L normalizer](https://check.seriousai.partners/pnl-normalizer.html)** to see what a practice really costs to run, from its own QuickBooks exports. Same build as the payer check: one file, in the browser, nothing uploaded, the same Content Security Policy and the same no-network test (`tests/test_pnl_normalizer.py`).

What goes in, all chosen at once (CSV or Excel, as exported, and the page works out which is which):

- **Profit and Loss by Month** (QuickBooks Online or Desktop), 12 months or more. Alone, it gives the cost picture.
- **Transaction Detail by Account** or a General Ledger for the same months. This is what finds personal charges.
- **Card statements** as downloaded from the issuer (Amex, Chase, Capital One, Bank of America, Citi and similar layouts).
- Optional: **Expenses by Vendor Summary** (used only when there's no line detail), the **answered review list** from an earlier run, and a **benchmarks CSV** (`category`, `pct_of_revenue`, `source`) to replace the built-in references.

What comes out:

| File | What's in it | Share it? |
|---|---|---|
| `pnl-normalized-overhead.csv` | A year of cost by MGMA cost category, as booked and after add-backs, as a share of revenue and per FTE provider, beside a dated public benchmark, plus an earnings bridge to Adjusted EBITDA | Yes |
| `pnl-add-back-review.csv` | Charges that look personal, grouped by payee, with confidence, a reason and an `owner_decision` column | Yes |
| `pnl-line-detail.csv` | Every line used and where it went | Yes |
| `pnl-record.txt` | What was read, the reconciliation to the report's own totals, and every rule applied | Yes |
| `pnl-name-key.csv` | Each "Individual NN" code and the real name | No. It stays at the practice. |

How it decides:

- Every account lands in a cost category by plain word rules (rent goes to building, malpractice to professional liability, and so on). Provider and owner pay, interest, depreciation and taxes sit outside operating cost.
- **High** confidence (personal by nature: streaming, clothing, school, clubs, leisure travel, charity, or a payee sharing a family name) counts in Adjusted EBITDA now. **Medium** (meals, travel, fuel, groceries, transfers to individuals) is shown but not counted until the owner answers. **Low** (Amazon, Costco and similar) is listed above $1,000 a year to sample. A group moves up a level when most charges fall on a weekend or out of state.
- The owner writes `personal`, `business` or a percent (like `40%`) in `owner_decision` and runs it again with that file added.
- Card charges with no matching QuickBooks row are taken as practice spending booked in a lump, so their add-backs come off total operating cost rather than one category. Leave out a card the practice doesn't pay.

Patient details stay out of the four shareable files: patient refund lines and income lines (whose customer names can be patients) are rolled up to one total per year and account, memos are read for matching but never written, and individuals' names become codes. The benchmarks are the best public MGMA figures and are dated (the record cites each), and current figures sit in MGMA DataDive.

```bash
python3 pnl_normalizer.py exports/ --physicians 1 --apps 5.5 --family Lastname --out pnl-output
```

`sample-data/pnl/` holds a made-up practice's exports and an answer key (`tools/make_pnl_sample.py`).

## License

Code under the [Apache License 2.0](LICENSE). Documentation under [Creative Commons Attribution 4.0](LICENSE-docs). From Serious AI Partners.

Third-party code follows Serious AI's code copyright procedure. The license check in CI enforces the allowed list.
