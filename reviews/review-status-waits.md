Verdict: ready
Reviewed: 9659db8632438b0e9ee9822e35261a54d59f0e87

Round 1, November 30, 2026. This round covers the one commit on the branch against main: `.github/workflows/review-check.yml` (29 lines added, 2 removed) and `reviews/README.md` (one line changed). Read with the project brief and the review rules. `scripts/check_reviews.py` is unchanged, and no application code changed.

No Important findings. The gate holds on every path tested: `success` is posted only when `scripts/check_reviews.py` exits 0, every other outcome is `pending` or `failure`, and a status that fails to post fails the job and leaves the required `review` status missing. Five optional nits and two pre-existing notes follow.

## How this was checked

- **Live, on the reviewed commit.** The GitHub API for the commit's statuses, check runs, workflow runs and run logs, the pull request, and branch protection on main, all read on November 30, 2026.
- **Locally.** The step's script was taken as committed from `.github/workflows/review-check.yml:32-48` and run under `bash -e` against the real `scripts/check_reviews.py` in throwaway git repositories, with a stand-in for `gh` that records its arguments and can be told to fail. This ran on macOS with bash 3.2 and BSD grep. The runner uses a newer bash and GNU grep.
- **By reading only.** The live run of the new step on a push to main, where line 29 falls back to the pushed commit's sha, and what happens on a pull request from a fork. The local runs cover the push-to-main logic, but neither path can be seen on a real runner before the merge.

Only one path has run on a real runner so far: review missing, status `pending`. Committing this file will be the second: review ready, status `success`.

## The goal, point by point

- **It waits without failing.** All three workflow runs on the reviewed commit ended in success, the `check` job among them. Its log prints the script's "missing" message, then `review status on 9659db8632438b0e9ee9822e35261a54d59f0e87: pending`. No failed run means no failure email.
- **The status is on the pull request's head commit.** The one status on `9659db8` is `review`, state `pending`, description "Waiting for a Fable review of 9659db8", posted by the GitHub Actions app, with a link to the run. The job checks out the merge commit, and the status still lands on the head commit, because line 29 takes the head sha from the event.
- **Main requires it.** Branch protection lists `test`, `check`, `licenses` and `review`, each pinned to the GitHub Actions app, and applies to administrators. GitHub reports the `review` status on this pull request as required, and the commit's combined check state as pending.
- **A missing status blocks.** A required status that nobody posted stays waiting. The paths that post nothing are a job that never starts, a failed checkout, and a failed post. None of them can turn into a pass. A commit status has no skipped state, so nothing here is counted as passing by being skipped.
- **Success needs exit 0.** Lines 37-38 are the only place that sets `success`, and the test there reads the script's exit code and nothing else.
- **A failed post fails closed.** Lines 45-46 run with exit-on-error back on. With the stand-in `gh` failing, the step exited 1 whether the state was `success` or `failure`, and nothing was posted.
- **Exit-on-error and the final exit behave as the comment says.** The runner log shows the step runs under `bash -e`. Lines 32-35 switch it off only around the script, so a non-zero exit is captured, not fatal. Line 48 fails the step on `failure` and passes it on `pending` and `success`.
- **Permissions are the minimum.** Lines 11-13 give the job read access to contents and write access to statuses, and nothing else. The repository default for the token is read. The token is the built-in one, passed as `GH_TOKEN` at line 30, and no secret was added.
- **No injection path found.** Workflow expressions appear only in the `env` block at lines 28-30 and never inside the script. The branch name reaches the script only through the environment and through the Python output, which the shell treats as data. The status fields go to `gh api` with `-f`, which sends plain strings.
- **Taking `check` off the required list after the merge loses nothing.** The pull request description plans that step. The `review` status is posted only by the `check` job, at lines 45-46, and once it posts `success` the two lines left in the step can't fail. So a `success` status already means the job ran the script, got exit 0 and posted.
- **`scripts/check_reviews.py` is unchanged.** `git diff origin/main...HEAD -- scripts/` is empty.
- **CI is green on the reviewed commit.** `test` ends `169 passed in 63.37s` on the pull request run, with the no-network page tests among them. `licenses` is green.
- **Nothing private** in the commit, its message or the pull request description. No em dash and no semicolon in the added prose.

## The classifier, case by case

Each row is a local run of the committed step against real script output. "Fails" means the step exits 1.

| Case | Status posted | Job |
| --- | --- | --- |
| Ready review that covers the head commit | success | passes |
| Ready review with Windows line endings | success | passes |
| Review file missing | pending | passes |
| Ready review, a file outside the review folders changed since | pending | passes |
| The same, where the changed file names hold spaces, quotes, a non-ASCII letter or a newline | pending | passes |
| `out/` file with no review, and the branch review missing | pending | passes |
| `out/` file with no review, and the branch review out of date | pending | passes |
| Review says changes needed | failure | fails |
| Review says changes needed, and files changed since | failure | fails |
| Ready review with no `Reviewed:` line | failure | fails |
| Ready review whose `Reviewed:` commit is not in the checkout | failure | fails |
| Empty review file | failure | fails |
| `Verdict: ready` followed by a trailing space | failure | fails |
| Review file that is not valid UTF-8 (Python traceback, nothing on standard output) | failure, with the fallback description | fails |
| `python3` not found | failure, with the fallback description | fails |
| `out/` review not ready, and the branch review missing | failure | fails |
| `out/` file with no review, and the branch review says changes needed | failure | fails |
| `out/` file with a newline in its name and no review | failure | fails |
| Push to main with nothing to review | success, on the main commit | passes |
| Push to main with an unreviewed `out/` file | pending, on the main commit | passes |

Three more things held:

- **Odd branch names.** A branch name holding a slash, a non-ASCII letter, both kinds of quote, backticks, a dollar-parenthesis command and shell operators gave `pending` with the review missing and `failure` with a changes-needed review. Nothing in the name was executed. A head name that starts with two dashes gave `pending`.
- **Mixed output is judged line by line.** One line that is not a "missing", "no review" or "changed since" line makes the whole result `failure`.
- **The failure description is kept short.** It is the first line of the script's output, cut to 120 characters.

## Nit

1. **A rebase that drops the reviewed commit reports `failure`, not `pending`.** `.github/workflows/review-check.yml:39` with `scripts/check_reviews.py:63-64`. After a force-push, the commit named on the `Reviewed:` line is no longer in the checkout. The script then prints the "needs a 'Reviewed:' line" message, the same one it prints for a malformed line, and the step can't tell the two apart. The review is stale in that case, and the goal puts a stale review in `pending`. The gate holds either way. Of this repository's twelve pull requests, one has a force-push, and none of the four opened since the review check arrived has one. Either say so in `reviews/README.md`, or have the step treat an unreachable reviewed commit as `pending`.
2. **"Waits without a failed run" is true only while the review is missing or out of date.** `reviews/README.md:3`. After a review that says changes needed, every push fails the run until a new verdict is committed, because the script reads the verdict before it looks at what changed. A malformed or unreadable review file also sets `failure`, and the sentence names only "changes needed". One more clause would make it exact.
3. **On main, the status describes a review that wasn't checked.** `.github/workflows/review-check.yml:38` and `:40`. The script skips the branch review on a push to main, so the step posts `success` with "Fable review ready for" the main commit on every merge. An unreviewed `out/` file on main gives a passing run and a `pending` status on a commit that nothing gates. Neither changes what can merge. A different description on push runs would keep the status true.
4. **The classifier leans on the script's exact wording, and nothing in the repository tests it.** `.github/workflows/review-check.yml:39`. The first pattern is not anchored, so an `out/` file whose name contains `: missing. ` turns a not-ready line into `pending`. That still blocks the merge. A reworded message in `scripts/check_reviews.py` would turn `pending` cases into `failure` and bring the failed runs back, though it could never produce `success`. A test in `tests/` that runs the step against the script's real messages would hold both.
5. **Two things in the pull request description.**
   - It says each pull request sent "two or three" failure emails. The failed `check` runs on the four earlier pull requests that had the review check number 0, 4, 1 and 3.
   - It says the evidence follows in the comments, and the pull request has no comments yet. When it is posted, the merge state `BLOCKED` won't prove much on its own, because the pull request is still a draft and that state doesn't say which rule is holding it. The stronger evidence is the commit's status list, the run list, and GitHub marking `review` as required.

## Pre-existing

1. **A pull request from a branch named `main`, `master` or `HEAD` gets no review check.** `scripts/check_reviews.py:50-53`. The script skips those names and exits 0, and the new step turns exit 0 into `success` (`.github/workflows/review-check.yml:37-38`). Run locally with the head name set to `master` and then `main`, with no review file, the step posted `success` both times. Before this change the `check` job passed the same way, so this pull request does not open the gap. Two cases differ:
   - **From a fork**, where `main` is the usual head name, the built-in token is read-only on a public repository. By reading, the post is refused, the job fails and `review` stays missing, so the gap closes there once `review` is required. The cost is that no fork pull request can turn `review` green without a maintainer pushing the branch into this repository. The repository has no forks today.
   - **From a branch inside this repository named `master`**, the pull request would still merge with no review. That takes write access.

   The script was to stay unchanged in this pull request, so this is for a follow-up. The goal says a skipped review must never count as passing, and this is the one path found where it still can.
2. **A pull request runs its own copy of the workflow and the script.** A change to `.github/workflows/review-check.yml` or `scripts/check_reviews.py` could post its own `success`. It was the same before this change, and the reviewer reading the diff is the check on it.

## Limits

- The local runs used macOS bash 3.2 and BSD grep. The pattern at line 39 uses nothing that differs between BSD and GNU grep, and the one path the real runner has taken matched the local result.
- The push-to-main status and the fork behaviour rest on reading the workflow and GitHub's documented token rules. The first push to main after the merge will show the first.
- No other pull request is open, so nothing else is waiting on a `review` status it can't get.
