Verdict: changes needed
Reviewed: b8c22275603a6a7ec25b5b09eebc57373b021112

Round 1, the whole branch read cold. All test data below is made up.

## Important

1. `docs/threat-model.md:21`: the status column rule is stated looser than the code, in the table of what must never break. It says a cell stays when it is one to six words with no digit and is a fixed phrase or holds at least one word from the stand-alone list. It no longer says that every other word in the cell must come from the fixed joining list, which `status_cell` in `deidentify.py` requires and the old wording ("from a fixed list") covered. Tried on this branch: a column holding `Paid Zorvia` drops, but by this row it would stay. Someone matching the code to this row would let a typed name through. Suggested wording: "a status column whose every cell is one to six words with no digit, either a fixed phrase (...) or made only of words from two fixed lists, with at least one from the stand-alone list, none of which is on ...".

## Nit

1. `docs/threat-model.md:53`: "so a person reads every kept text column and the record's counts before a copy is shared" reads as a step that happens. Nothing in the tools makes it happen, and the hands-off scrub releases a passing copy to its outbox with no person reading it. "So a person should read..., a hands-off copy included" would be exact.
2. `docs/threat-model.md:27`: "Known gaps are tracked privately" isn't the whole picture. The README tells users about some limits, and `.claude/skills/verify/SKILL.md:48` still describes one known gap. "Don't widen one" also gives someone who can't see the private notes nothing to act on. Say to ask the owner for the list before changing how a file is read or a message is written, and decide whether the skill's line should go too.
3. `docs/threat-model.md:43`: the trigger "if a tool ever keeps a copy anywhere else" has arguably been met. The hands-off scrub is built for a business associate's own laptop, and holds raw files in quarantine and keys there. Name that laptop, and say whether it counts.
4. `docs/threat-model.md:45`: the trigger "if a column is ever kept without a person choosing it" is met by every column kept by default. "If an identifier, date or age column is ever kept whole without a person choosing it" says what is meant.
5. `docs/threat-model.md:11`: "no page sends anything anywhere" is broader than line 19, which says the home page loads one outside script. "No tool or demo page" would match.

## Pre-existing

- `docs/threat-model.md:53`: "the record says that other names can remain in a column kept by hand" is true of a column that would have dropped and got the full name check. A column that would have been coded, cut to a year or capped gets only "kept. Set by hand." in the record. The old file said the same.

## What was checked

- **Tests**: the full suite in a fresh environment with the browser installed, 739 passed, none skipped.
- **The three earlier wording nits**: fixed. A kept account, date and age column showed the replacements line 45 lists, and a short number, a name in another form and an age of 95 stayed, as it says. The leak check's header list is separate and narrower in places.
- **Status row, the rest**: a cell of only No beside status words drops the column, a column of only flags stays, and `Balance` alone doesn't pass. None of the 35 stand-alone words is on the Census surname lists of 1990 and 2000 or the given-name lists of 1990, downloaded for this review.
- **The other rows and "What we plan for"**: read against the de-identifier, the hands-off scrub, the policy tag on all five pages and the tests. They hold, apart from the points above.
- **Branch protection**: main requires `test`, `licenses` and `review`, with `review` tied to its own app.
- **Old name**: only two past reviews still say `docs/SECURITY.md`, as history. `CLAUDE.md` and the verify skill point at the new file.
- **Website**: `_config.yml` excludes `docs`. The live site returns 404 for the old file, and for the new name, which isn't merged yet.
- **Starter template**: the owner line, "What matters most", "Not worth guarding today" and the law or contract paragraph follow it.
- **Ways past the tools**: none spelled out in the new file.
- **Private details**: none found in the diff or the commit message.
- **Not checked**: the owner's dates in "What matters most" have no source in the repo. They match the dates the de-identifier and the hands-off scrub were added.
- Nothing in `scripts/`, `.github/` or the reviewer file changed.
