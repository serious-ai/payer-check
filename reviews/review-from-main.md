Verdict: ready
Reviewed: 330ce4dbf07740988823ac8a742da151e569ae0f

Round 1, December 2, 2026. This round covers the one commit on the branch against main: `.github/workflows/review.yml` (new, 80 lines), `scripts/check_reviews.py` (21 lines added, 11 removed), and one changed line each in `reviews/README.md` and `.claude/agents/reviewer.md`. No application code, test or sample file changed. Read with `CLAUDE.md`, the project brief and the review rules. The gate files were read first, as `.claude/agents/reviewer.md:9` asks.

## Important

None.

## Nit

1. **The new wording is one step ahead of the workflows.** `reviews/README.md:3` and `.claude/agents/reviewer.md:9` say the `review` status comes from main's copy of the script. Until step two lands, `.github/workflows/review-check.yml:39` still runs the pull request's own copy on every pull request and posts the same `review` context. A pull request that edits `scripts/check_reviews.py` to always pass gets pending from main's copy and success from its own, and whichever posts last is what main's protection reads. That hole is on main today, so this change doesn't open it, and the reviewer file still sends a reviewer to any change under `scripts/` first. The sentences become true when step two removes the old step, so step two should follow this merge closely.
2. **A branch cut before `reviews/` reached main gets failure, where the old step said pending.** `.github/workflows/review.yml:39-45` checks out the pull request's head commit, and `scripts/check_reviews.py:64-71` then reads a head with no `reviews/` folder as one that deleted it: "reviews/ is gone on this pull request, but main has it. Restore the folder". The run fails, so a failure email goes out. The old step reads GitHub's merge of the branch with main, which has the folder, and says pending. `reviews/` reached main on November 30, 2026. Six unmerged branches here are older and have no folder (`claude/deid-watch`, `claude/deidentifier`, `claude/pnl-normalizer` and three `claude/project-thread-*` branches). None has an open pull request. If one is opened, it shows failure until main is merged into the branch or the reviewer writes its review file, which creates the folder. It fails closed, so nothing merges unreviewed. The message is the misleading part, and a fix belongs in the starter so the copies stay identical.
3. **The Evidence section states results with no commands or output.** The brief asks for the exact commands and what they printed. Both claims held when checked (see below).
4. **For step two.** Once the posting step goes, `.github/workflows/review-check.yml` has nothing left, so the file goes with it, and `CLAUDE.md:5` ("the review-check workflow runs it on every pull request") needs the new workflow's name. The required `test` and `licenses` checks come from `.github/workflows/ci.yml` and aren't touched.

## Pre-existing

None.

## What was checked

- **Byte-identical to the starter's main (`9f21034`).** `cmp` reports no difference for `scripts/check_reviews.py` (blob `863f797`), `.github/workflows/review.yml` (`d2f83a3`), `reviews/README.md` (`f4232ef`) and `.claude/agents/reviewer.md` (`b659184`).
- **The pull request description's claims.** Starter pull requests 8 and 9 are merged, and each carries a review file that starts `Verdict: ready`. On throwaway pull request 10 (closed, not merged), commit `ef0911e` (gate edited to always pass, module planted, no review) has `review` pending, `15df3af` (changes-needed review) has failure, and `5e81c51` has failure from main's copy followed by a success its own workflow posted, which is the gap the description names. The step-two head `bab3131` has success. The body has the added, deleted and decisions sections, and "Nothing" deleted matches the diff. "The old posting step stays" matches `.github/workflows/review-check.yml`, which this branch doesn't touch.
- **Main's copy against this repo's history.** With the workflow's step copied into a small script, main's copy as it will be after this merge, and a second checkout as the pull request: this head with no review gives pending. The heads of the last four merged pull requests each give success. A head whose script is edited to always pass, with a planted `scripts/subprocess.py`, gives pending. A deleted `reviews/` gives failure. A review file that is a symlink to a ready file outside the checkout gives failure (`scripts/check_reviews.py:44-47`).
- **A public repo and `pull_request_target`.** The job skips pull requests from forks (`.github/workflows/review.yml:24-28`). It never runs the pull request's code: `python3 -I` runs main's script, both checkouts drop their credentials, and the token holds `contents: read` and `statuses: write`. The only pull request data that reaches the shell is the script's output, printed between stop-commands markers and passed on as one line with newlines stripped.
- **Other workflows and protection.** The default branch is main. Main's protection requires `test`, `licenses` and `review` from GitHub Actions, with admins included. The new job is named `review-gate`, so its check run can't stand in for the `review` status. `.github/workflows/ci.yml` is untouched, and both of its jobs are green on this head (`239 passed`, the no-network page tests among them). The `review` status on this head is pending, posted by the old step running this branch's script, so the new script works under the old step too.
- **Privacy.** The diff, the commit message, the pull request title and body, and its edit history (no edits, no comments) hold no private repository name, client or prospect name, local path or email address. The commit carries GitHub and Anthropic no-reply addresses only, the same as the commits already on main. `_config.yml` keeps `reviews/` and `scripts/` off the website. This file holds none of those either.

## check_reviews.py

Run after this file was written, on the branch at `330ce4d`:

```
$ python3 -P scripts/check_reviews.py
reviews: ok, Fable review ready for 330ce4d
```
