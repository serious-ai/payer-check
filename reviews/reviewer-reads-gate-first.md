Verdict: changes needed
Reviewed: bb5a21700a676db2814ca3b777e7366bd2cfbf6f

Round 1, December 1, 2026. This round covers the one commit on the branch against main: one line changed in `.claude/agents/reviewer.md`, step 1. Read with the project brief and the review rules, which the task for this review pointed to. The task also said this file is public. The diff touches neither `scripts/check_reviews.py` nor anything in `.github/workflows/`, so the new instruction had nothing to read first on this pull request.

The change itself has no Important finding. The new line backs what the three gate docs promise, and its wording fits the file. Both Important findings are about the pull request, and neither needs a new commit. Four optional nits follow.

## How this was checked

- **The diff.** `git diff origin/main...HEAD` shows one file, with one line removed and one added. Three sentences were added to the end of step 1, and nothing else in the file moved.
- **The three docs, opened and read.** `reviews/README.md:3`, the docstring at `scripts/check_reviews.py:17-19` and the step comment at `.github/workflows/review-check.yml:28-29`, all as they stand on main, since this branch leaves them alone.
- **Live.** The GitHub API for the pull request, its timeline, the head commit's statuses and check runs, the run logs and branch protection on main, all read on December 1, 2026.
- **The check, run locally before this file existed.** `python3 scripts/check_reviews.py` printed `reviews/reviewer-reads-gate-first.md: missing. Commit the work, then run the reviewer subagent on this branch.` and exited 1. The runner printed the same line and posted `review` as pending, "Waiting for a Fable review of bb5a217". With this file in place the script prints the not-ready line and exits 1 until a later round says ready.
- **The voice style** on `.claude/agents/reviewer.md`: 0 errors, 0 warnings. The added line, the commit message and the description were also searched for em dashes, semicolons and private details, and none turned up.

## The description's claims, one by one

| Claim | Holds | Basis |
| --- | --- | --- |
| The gate docs say a pull request that edits the gate is caught by its reviewer, who reads those changes first | Yes for two, nearly for the third | `reviews/README.md:3` and `scripts/check_reviews.py:17-19` both say the reviewer reads those changes first. `.github/workflows/review-check.yml:28-29` says the review reads them and leaves out "first". See nit 4. |
| Nothing told the reviewer to do that | Yes | The reviewer file on main names neither the script nor the workflows. A search of the repository finds the instruction only in the three docs and, on this branch, in the new line. `CLAUDE.md` doesn't carry it. |
| A pull request runs its own copy of the script and the workflow | Yes, by reading | Both workflows trigger on `pull_request` (`.github/workflows/review-check.yml:6`, `.github/workflows/ci.yml:4`), which GitHub runs from the pull request's own merge commit. The step runs `python3 scripts/check_reviews.py` from that checkout (`.github/workflows/review-check.yml:39`). |
| The reviewer now reads those changes first and rates a change that lets work pass without a ready review as Important | Yes | `.claude/agents/reviewer.md:9`. |
| The reviewer file is in the starter's shared set, so the same line lands in every copy at once | Partly checked | The file on this branch is byte-identical (git blob `cc974d6`) to the public starter's copy on its open pull request of the same name. Main here matches the starter's main (`afe64c5`). Two other copies on the reviewing machine carry the same file on a branch of the same name. "Every copy" and "at once" depend on repositories and merge timing this review can't see. |

## Does the new line back the docs

- **What triggers it.** The line names `scripts/check_reviews.py` and anything in `.github/workflows/`. That covers both files the docs name. It also covers `.github/workflows/ci.yml`, whose `test` and `licenses` jobs are required on main. The reach is wider than the docs promise, in the safe direction.
- **The order.** "Read those changes first" matches the word "first" in the README and the docstring.
- **The reason given.** "The pull request runs its own copy of them, so this review is the only check on them" is accurate for a `pull_request` trigger, and it says the same thing as the docstring's "Its review is what catches that".
- **The severity.** An Important finding gives `Verdict: changes needed`, which `scripts/check_reviews.py:80-81` turns into a problem and the workflow into a failed `review` status. So the docs' promise now has a consequence. The verdict comes from the reviewer, so a pull request that weakens the script still can't write itself a ready review.
- **Later rounds.** The file's last paragraph limits a re-review to what changed since the last round. A gate edit that arrives in a later commit is part of what changed, so step 1 still applies. `scripts/check_reviews.py:89` makes the earlier review stale as soon as such a commit lands.
- **The fit.** The three sentences are imperative and plain like their neighbours, the paths are in backticks, and "Important" is capitalized as in step 3. Severity rules otherwise live in the review rules file. A copy like this one has no review rules file of its own, so the reviewer file is the one place that reaches every copy, and the rule belongs there.

## Important

1. **The description doesn't say what was deleted or what the owner needs to decide.** Pull request 14, description. The project brief asks every pull request description to list what was added, what was deleted and what the owner needs to decide, and the review rules rate a broken guardrail as Important. The description covers what was added and stops there. The pull request before this one (13) carried a "What was deleted" section and "Decisions for the owner: None." This change adds an instruction and removes none, so the deleted line carries real information here. My read is that the answers are "nothing" and "none", since no guardrail text changes and the new line only tightens the reviewer. The description has to say so. The fix is two lines in the description, with no new commit, so the reviewed commit stays the same.

2. **The pull request was opened ready for review, before any review existed.** Pull request 14, state. The project brief says pull requests open as drafts, and the build thread marks one ready once its review says ready. The API shows `draft: false` since the pull request was created at 16:56 UTC on December 1, 2026, and its timeline has no ready-for-review event. Pull request 12's timeline has one, so the event shows when it happens. Nothing can merge in the meantime. Main requires `review`, `test` and `licenses` from GitHub Actions, the rule applies to administrators, `review` is pending and GitHub reports the merge state as blocked. The gate holds, and the stated process is what slipped. The fix is to convert the pull request to a draft until the review says ready, again with no new commit.

## Nit

All four are optional.

1. **The reviewer's own instructions have the same weakness the new line describes.** `.claude/agents/reviewer.md:9`. A pull request that edits `.claude/agents/reviewer.md` is reviewed under its own version of that file. This pull request is a case of it, since this review followed the branch's version. Where a copy keeps the project brief and the review rules in the repository, the same holds for them. The gate docs don't promise anything here, so nothing is broken. Naming those files beside the script and the workflows would cover it.
2. **"Pass without a ready review" is looser than the gate's own rule.** `.claude/agents/reviewer.md:9`. `reviews/README.md:3` says success comes once a ready review covers the head commit. A change that widens the paths allowed to change after the reviewed commit (`scripts/check_reviews.py:89`) would let a stale ready review pass, and a literal reader could say a ready review exists. "Without a ready review that covers it" closes that reading.
3. **The line sends the reviewer to every workflow first, and its severity sentence names the review gate alone.** `.claude/agents/reviewer.md:9`. `.github/workflows/ci.yml` holds `test`, with the no-network page test, and `licenses`. Main requires both, and a pull request runs its own copy of them too. A change that drops or weakens one isn't covered by the new sentence. Adding "or weakens another required check" would cover it.
4. **The description says all three docs have the reviewer reading gate changes "first".** Pull request 14, description, first sentence. `.github/workflows/review-check.yml:28-29` says the review reads any change to them, with no "first". Adding the word to that comment in the next change to the gate would make the three agree.

## Pre-existing

None found in the lines this change leaves alone.

## Not verified

- The `test` job on the pull request run was still in progress when this was written. The push run on the same commit passed with `169 passed in 62.84s`, the no-network page tests among them. `licenses` passed on both runs, and `check` passed with `review` pending.
- No local test run. The reviewing machine has no pytest, and the change touches no application code and no test.
- That GitHub runs a pull request's own copy of a workflow rests on the documented behaviour of the `pull_request` trigger. No experiment was run here.
- The "every copy at once" part of the description, as the table says.
