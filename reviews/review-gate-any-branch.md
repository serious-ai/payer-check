Verdict: changes needed
Reviewed: 1b6bab0201bb4b525e55c5fc4dbd2e680a160bec

Round 1, November 30, 2026. This round covers the one commit on the branch against main: `scripts/check_reviews.py`, the status step in `.github/workflows/review-check.yml`, and `reviews/README.md`. The brief is `CLAUDE.md`. This repository has no `REVIEW.md`, so the severity rules and the nit cap come from the public starter's `REVIEW.md`, read at starter commit `dacefbd` on its `review-gate-any-branch` branch.

The gate itself does what the goal asks. With the workflow as committed, no pull request reaches `review` success without a ready review that covers its head commit, unless the pull request edits the gate. Pushes to main work as before. Both Important findings are about text: one sentence group the diff added that is wrong for the fork case it names, and one line of the brief that the new output made false.

## Important

1. **The docs say a fork's pull request gets a pending status and a passing run. It gets no status and a failed run.** `reviews/README.md:3`.
   - What the text says. The README now reads "Every pull request gets this check, whatever its branch is called, a fork's `main` included", then "The workflow that runs it posts the result as the `review` commit status", then "While the review is missing or out of date the status is pending and the run passes".
   - What happens. GitHub's workflow syntax reference says that for a `pull_request` run from a fork, every write permission on the token becomes read-only unless the "Send write tokens to workflows from pull requests" setting is on. GitHub's page on Actions settings for a repository lists that setting under forks of private repositories and says it is available to private repositories only. This repository is public. So `statuses: write` at `.github/workflows/review-check.yml:13` is read-only on a fork's run, the post at `.github/workflows/review-check.yml:48-49` is refused, and the step stops there because exit-on-error is back on.
   - Run locally with the post refused: the step exited 1 and posted nothing, with a ready review and with no review.
   - Result for a fork: no `review` status in any state, a failed run on every push, and no way to reach success until a maintainer pushes the branch into this repository. That is the opposite of "pending and the run passes", and the goal asks the docs to be right about pending versus failure.
   - The gate still holds, since a missing required status blocks the merge. This rests on GitHub's documented rule and the local run. The repository has no forks, so no real runner has shown it.
   - Fix: one sentence in the README saying a fork's pull request can't post the status in a public repository, so `review` stays missing and its run fails. The starter's copy needs the same sentence to stay identical. The docstring at `scripts/check_reviews.py:12-13` says only that the branch check runs for a fork's main, which is true, so it needs no change.

2. **The brief says the script "must print ok", and no success line says ok any more.** `CLAUDE.md:5`, with `scripts/check_reviews.py:87`.
   - On main the script printed `reviews: ok, every piece of work has a ready Fable review`. It now prints `Fable review ready for <sha>`, or `no branch review read (only pull requests need one)`, or `nothing to review (no out/ or reviews/ folder)`. All three were run. None holds the word.
   - `CLAUDE.md` is the test every thread applies before calling work done, and it is not in this diff. A thread that reads the line as written can't pass it.
   - Fix: change `CLAUDE.md:5` to say the script must exit 0, or to name the line it prints for a reviewed branch.

## Nit

1. **"Success comes only once a ready review covers the head commit" is not true of a push to main.** `reviews/README.md:3`. A push run posts `review` success on the main commit with the description "no branch review read (only pull requests need one)", confirmed in a local run. The README says a push reads no branch review but never says what it reports, and the goal names that. Starting the sentence with "On a pull request" and adding what the push posts would settle it.

2. **The force-push sentence holds in the usual case and has three edges.** `reviews/README.md:3` and `.github/workflows/review-check.yml:23-25`, with `scripts/check_reviews.py:72-73`. The script asks whether the `Reviewed:` commit exists in the checkout, not whether the branch still has it. The live run's log shows `fetch-depth: 0` fetching every branch and tag.
   - A dropped commit that another branch or a tag still holds, after a rebase onto a newer main: pending, where the docs say failure.
   - The same, after an amend that changed only the commit message: success. The files are the ones the review read, so nothing unreviewed passes.
   - A reused branch name whose old review reached main through a squash merge: failure on the first run, where the docs say a missing review waits without a failed run. `reviews/fable-reviewer-subagent.md` on main is such a file. Its pull request merged as a single-parent commit, and its `Reviewed:` commit is on no branch or tag of this repository.

3. **Outside a pull request the script reads no review and exits 0, whatever the event.** `scripts/check_reviews.py:54-55` and `:84-85`. Run with the event set to `pull_request_target`, `workflow_dispatch` and `merge_group` on an unreviewed branch's head commit, the step posted success each time with "no branch review read (only pull requests need one)". None of this is reachable today: `.github/workflows/review-check.yml:3-6` lists only a push to main and `pull_request`, and the GitHub API reports no merge queue on main. `pull_request_target` is the trigger an owner would reach for to let a fork's run post its status, and adding it would turn every pull request green. Skipping the branch review only when the event is `push`, and failing on any other event, would close it in the script.

4. **Nothing in the repository tests the contract between the script and the step.** `.github/workflows/review-check.yml:41-42`. The step now depends on the script's last line as well as on its problem wording. The eleven rows in the pull request description came from a harness that is not committed. A test in `tests/` that runs the step against the script's real output would hold both.

## Pre-existing

1. **A pull request that changes the gate passes its own gate.** `scripts/check_reviews.py:52` and `:79`.
   - A pull request that deletes the `reviews/` folder got success with no review, described as "nothing to review (no out/ or reviews/ folder)". Run locally.
   - Files under `reviews/` may change after the reviewed commit without a new review, a script placed there included. Run locally.
   - A pull request also runs its own copy of the workflow and the script.

   All three were true before this change, and the reviewer reading the diff is the check on them. The new description does name what was read, so each case is at least visible on the commit.

## How this was checked

- **Live, on the reviewed commit.** The commit's statuses, check runs, the `check` job's log, the pull request, and main's branch protection, read through the GitHub API on November 30, 2026.
- **Locally.** The step's script was taken as committed from `.github/workflows/review-check.yml:35-51` and run under `bash -e` against the real `scripts/check_reviews.py`, with a stand-in for `gh` that records its arguments and can refuse the post. Each pull request case ran the way the runner sees it: a fresh clone holding only branches and tags, the merge commit checked out detached, and the head commit passed in `PR_HEAD_SHA`. Git won't create a second branch named main or one named HEAD, so for those two a stand-in branch carried the commits and `GITHUB_HEAD_REF` carried the name. This ran on macOS with bash 3.2 and BSD grep.
- **By reading.** GitHub's docs for the fork token rule, the Dependabot token note, where protected branches are available, and what a repository made from a template copies. The source of `actions/checkout` at `v4` for what a full-history fetch brings in.

## The goal, point by point

- **Any head branch needs a review.** With no review, heads named `main`, `master`, `HEAD`, `feature-x` and `team/feature-x` all posted pending. With a ready review covering the head, `main` and the two feature names posted success, described as "Fable review ready for" the head commit.
- **The old gap is real and is closed.** Main's copy of the script, under the pull request environment, printed `reviews: ok` and exited 0 for heads `main`, `master` and `HEAD`, and exited 1 for any other name. The new copy never exits 0 on a pull request without reaching the ready line at `scripts/check_reviews.py:83`. Every other path through lines 62 to 81 adds a problem.
- **An empty head name fails closed.** `scripts/check_reviews.py:56-57`. Posted failure, with the new message as the description.
- **Pushes to main work as before.** A push run reads no branch review and exits 0, as on main. Only the description changed.
- **Local runs.** On main, on master and on a detached HEAD the script prints the "no branch review read" line and exits 0. On a feature branch with no review it exits 1.
- **The pending and failure split is unchanged.** The problem strings on main and on this branch differ by one added line, the empty-head message, which the pending pattern at `.github/workflows/review-check.yml:42` does not match.
- **Seen on a real runner.** The `check` job on `1b6bab0` ran as a `pull_request` event, printed the "missing" line for this branch, posted `review` pending with "Waiting for a Fable review of 1b6bab0", and passed. Committing this file with its present verdict will be the second real path: failure, and a failed run.
- **Main requires it.** Branch protection on main lists `test`, `licenses` and `review`, each pinned to the GitHub Actions app, and applies to administrators. The pull request shows `review` as a required check, pending.
- **CI is green on the reviewed commit.** `test` ends `169 passed in 57.19s` on the pull request run. `licenses` and `check` are green.
- **The three copies match the starter.** `scripts/check_reviews.py` and `reviews/README.md` are byte for byte the starter's files at `dacefbd`, and the status step, from its `- name:` line to the end of the file, is byte for byte the starter's step.
- **Doc claims that hold.** GitHub's docs list protected branches for public repositories on GitHub Free and for private ones only on paid plans. They describe a repository made from a template as a copy of the directory structure and files, and name no settings. A Dependabot pull request should keep its status post, since the docs say the `permissions` key raises that token and line 13 sets it.
- **Nothing private** in the commit, its message or the pull request description. No em dash and no semicolon in the added prose.

## The cases

Each row is a local run of the committed step. "Fails" means the step exits 1.

| Case | Status posted | Job | Description |
| --- | --- | --- | --- |
| Pull request, head `main`, no review | pending | passes | Waiting for a Fable review |
| Pull request, head `master`, no review | pending | passes | Waiting for a Fable review |
| Pull request, head `HEAD`, no review | pending | passes | Waiting for a Fable review |
| Pull request, head `feature-x`, no review | pending | passes | Waiting for a Fable review |
| Pull request, empty head name | failure | fails | GITHUB_HEAD_REF is empty on a pull request |
| Push to main | success | passes | no branch review read (only pull requests need one) |
| Pull request, head `main`, ready review | success | passes | Fable review ready for the head commit |
| Pull request, head `main`, files changed since the review | pending | passes | Waiting for a Fable review |
| Pull request, head `main`, changes needed | failure | fails | reviews/main.md: not 'Verdict: ready' |
| Pull request, head `main`, reviewed commit dropped | failure | fails | reviews/main.md: needs a 'Reviewed:' line |
| Push to main, `out/` file with a ready review | success | passes | 1 out/ file(s) with a ready review, no branch review read |
| Pull request, head `team/feature-x`, ready review | success | passes | Fable review ready for the head commit |
| Pull request, head `README`, no review | failure | fails | reviews/README.md: not 'Verdict: ready' |
| Reused branch name, old review on main by merge commit | pending | passes | Waiting for a Fable review |
| Reused branch name, old review on main by squash | failure | fails | needs a 'Reviewed:' line |
| `Reviewed:` names main's commit, work unreviewed | pending | passes | Waiting for a Fable review |
| Dropped commit kept by a tag, rebased onto newer main | pending | passes | Waiting for a Fable review |
| Dropped commit kept by another branch, rebased | pending | passes | Waiting for a Fable review |
| Dropped commit kept by a tag, message-only amend | success | passes | Fable review ready for the head commit |
| Ready review, then edits only under `reviews/` | success | passes | Fable review ready for the head commit |
| Pull request deletes `reviews/`, no review | success | passes | nothing to review (no out/ or reviews/ folder) |
| Event `pull_request_target`, unreviewed head | success | passes | no branch review read |
| Event `workflow_dispatch`, unreviewed head | success | passes | no branch review read |
| Event `merge_group`, unreviewed head | success | passes | no branch review read |
| Ready review, post refused | nothing | fails | |
| No review, post refused | nothing | fails | |

The first eleven rows are the pull request description's table, and all eleven match it in state and description. Head names holding shell operators, a quote and a non-ASCII letter posted pending with no review, and nothing in a name was executed.

## Not verified

- The description's live "before" run came from a private copy of the starter and can't be read from here. The old script's behaviour it shows was reproduced locally.
- The fork outcome in Important 1 has not run on a real runner, for want of a fork.
- The description's style check was not re-run. The added prose was searched for em dashes and semicolons only.
- The local runs used bash 3.2 and BSD tools. The runner uses a newer bash and GNU tools, and the one path it has taken matched the local result.
- The starter's branch can move. The byte comparison is against `dacefbd`.
