Verdict: ready
Reviewed: b0b02b8009fa31d38a0a55c3073cd30bf6efaf53

Confirm-only pass, December 3, 2026. Round 3 read `ba4ef98` and ended "changes needed (round 3, owner decides)" on one Important finding, with two ways to settle it. Its text is in the branch history at `8ed7e70`. On December 3, 2026 the owner chose the first way, the fallback rule, with the cost round 3 measured. This pass records that choice and confirms that `b0b02b8` carries it. It covers only `git diff 8ed7e70 b0b02b8`, which touches `README.md`, `deid_watch.py`, `deidentify.html`, `deidentify.py`, `tests/test_deid_watch.py` and `tests/test_deidentify.py`, and nothing in `scripts/`, `.github/`, the reviewer file, `CLAUDE.md` or `reviews/`. The public starter's `REVIEW.md` allows one such pass after round three, and it adds no findings. The brief is `CLAUDE.md` with `reviews/README.md`. Every probe ran on made-up rows, in process or with a temporary root and outbox. Sample data.

## The owner's choice

- **The rule.** When a row's names give fewer than two counted words, every word of those names pairs, except two joining words together. The watcher builds the same set. The code is at `deidentify.py:690-696`, `deidentify.html:734-742`, `deid_watch.py:290-298` and `deid_watch.py:311-312`.
- **The accepted cost.** A joining word beside the name goes too. For a patient written `Van Zorvia`, `Zorvia Van Lines` becomes `[name] [name] Lines`.
- **Still open, and disclosed.** `Le Jr, Van` has two counted words without its joining word, so it doesn't fall back and `VAN LE` stays.

## Round 3 finding, state now

**Important 1, a name in one cell with no comma and a joining word in front. Fixed for every cell round 3 named but the `Le Jr, Van` one, which the owner left open, in the shape round 3 tested, one `Patient Name` column.**

- Replaced, each under its own patient in a referring provider cell and again in a payer cell:
  - patient `Van Zorvia`: `VAN ZORVIA` gives `[name] [name]`, `Dr. Van Zorvia` gives `Dr. [name] [name]` and `ZORVIA, VAN` gives `[name], [name]`.
  - patient `Das Zorvia`: `DAS ZORVIA` and `ZORVIA DAS` give `[name] [name]`.
  - patients `Le Zorvia`, `Del Zorvia` and `Von Zorvia`, with the same words in the cell: each gives `[name] [name]`.
  - patient `Le Van Zorvia`: `LE VAN ZORVIA` gives `[name] [name] [name]` and `ZORVIA LE` gives `[name] [name]`.
- With the de-identifier's name rule switched off, the watcher blocks every one of those files. With the rule on, each passes with "1 names checked", where round 3 read "0 names checked".
- `Sample Das Clinic of Zorvia` holds the two words apart, so the copy keeps it and the watcher blocks the run, for patient `Das Zorvia` and for `Das, Zorvia`, with the name rule on or off. Round 3 asked for a block in both forms.
- `Le Jr, Van` with `VAN LE`: the cell stays and the watcher passes, as the owner accepted. `VAN LE JR` under the same patient gives `[name] LE [name]`.
- Through the watched folder under Python 3.9.6 and 3.14, with a temporary root: a 24-row file built like round 3's, with four patients, two of them written `Van Zorvia` and `Le Tavisholt`.
  - On `8ed7e70`'s code it was released with `VAN ZORVIA` and `Dr. Le Tavisholt` in the copy and "2 names checked".
  - On `b0b02b8` the released copy holds `[name] [name]`, `Dr. [name] [name]` and `[name] [name] Lines`, and keeps `Sample Van Lines Clinic`. The report says "4 names checked", and no key reached the outbox.
  - With the name rule switched off, the outbox holds only a blocked report.

## Earlier lists

- **Replaced, each in a referring provider cell and a payer cell.** `ZORVIA DAS`, `VAN LE` and `LE ZORVIA` give `[name] [name]`, `Dr. Zorvia De` gives `Dr. [name] [name]`, and `QUENNA DE LA ZORVIA` gives `[name] DE LA [name]`. The watcher blocks each with the name rule switched off.
- **Kept as typed, with the watcher passing.** `Hospital Santa Quenna de la Sample`, `Santa Zorvia Clinica Popular de Salud`, `TAVISHOLT AND SAMPLE ORTHOPEDICS`, `Clinica De La Sample`, `Sample Van Lines Clinic`, `Clinica Zorvia de Salud`, `Sample Health of Texas` and `SAMPLE BLUE CROSS PLAN`.
- **Under the fallback, two joining words together never pair.** For patient `Le Van Zorvia`, `VAN LE TRUCKING` and `Sample Le Van Clinic` stay. For a row whose only name is `De La Zorvia`, `Clinica De La Sample` stays. The watcher passes all three.
- **The cost matches round 3's measure.**
  - Patient `Van Zorvia`: `Zorvia Van Lines` becomes `[name] [name] Lines`, and `Sample Van Lines Clinic` and `SAMPLE ZORVIA HEALTH` stay.
  - Patient `De Zorvia`: `Clinica Zorvia de Salud` becomes `Clinica [name] [name] Salud`, as the comma form `De, Zorvia` already did.
  - A row whose only name is `De La Zorvia`: `Hospital de Zorvia` becomes `Hospital [name] [name]`.
  - Where the two words sit apart in a kept cell (`Zorvia Health of Van Nuys` for patient `Van Zorvia`), the copy keeps the cell and the watcher blocks the run, the same way as `Sample Das Clinic of Zorvia`.
- **Nothing else moved.** Of 55 probe rows run on both commits, the 31 that changed all hold a name that falls back. The other 24 gave the same copy and the same watcher result on `8ed7e70` and `b0b02b8`. A one-word name, `Zorvia Q`, `Q. Zorvia` and `Zorvia Zorvia` make no pair in either tool.

## Wording

- **`README.md:171`.** Each statement held in a probe: the fallback and its condition, two joining words never pairing, the cost with `Zorvia Van Lines`, and `Le Jr, Van` staying. The sentence round 3 called an understatement is gone.
- **The record, `deidentify.py:821-825` and `deidentify.html:840-843`.** It gives the rule, the two joining words left out and the cost, in the same words in the script and the page. For these rows it now says what happened.
- **The page, `deidentify.html:180`.** The short form gives the rule and the cost with the same example. It leaves out the two joining words that never pair and the `Le Jr, Van` case. Its closing sentence still says any other name typed into a kept column isn't caught.
- **The description.** It gives the fallback as the owner's choice with its cost, and lists `Le Jr, Van` under what is still open.

## Reach of the rule, for the owner

Not graded, since this pass adds no findings and neither item is worse than at `8ed7e70`.

- **The rule counts a row's names across every name column.** A `Patient Name` of `Van Zorvia` beside a `Guarantor Name` of `Mai Zorvia` gives two counted words, so the row doesn't fall back. `VAN ZORVIA` then stays in a referring provider cell and a payer cell, and the watcher passes. When the guarantor is the patient (`Van Zorvia` or `Zorvia, Van`), the cell is replaced. The README says "a row's names" and its examples hold one name.
- **The watcher reads a bare `Guarantor` column of `Self` or `Mother` as names, and the de-identifier doesn't.** On such a file the copy is right, since the de-identifier falls back and replaces `VAN ZORVIA`. The watcher's set for the row holds two counted words, so with the name rule switched off it passes the file. This is the pattern of round 3's two Nits.

## Checks

- `python -m pytest -q -rs tests/` under Python 3.14 gave `484 passed` with none skipped, which matches the description.
- Red first: the 33 test ids `b0b02b8` added, run on `8ed7e70`'s code, gave `20 failed, 13 passed`. The description gives no figure for this step.
- Page against script, the suite: 31 parity cases for the de-identifier, all byte-identical. Main has 23, so eight are new on this branch, which matches the description.
- Page against script, generated here: 1,555 files were byte-identical in Chromium 158. They are the 55 probe files and 1,500 generated ones with joining words in every position, with and without a comma, under one name column, first and last name columns, and a guarantor column of names or of flags.
- Watcher against script on those 1,500: the name rule changed the copy in 1,207. With the rule switched off the watcher blocked 1,204 of them. Two of the three it passed have a bare `Guarantor` column of flags, the second item above. The third has a dropped `Payer Name` column read as names, which is round 3's second Nit.
- The 55 probe rows gave the same results under Python 3.9.6 and 3.14.
- Gate: the test diff removes no line and adds no skip. Nothing under `scripts/`, `.github/` or `.claude/` changed, and `python3 scripts/check_reviews.py` prints the ok line with this file in place.
- The changed lines of the README and the page have no em dash, en dash or semicolon in prose. The commit message and the changed lines name no local path.
