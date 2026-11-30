Verdict: ready
Reviewed: 27ec54a58f7a038d1f3e7c478f56026be98f6b3d

Round 2, November 30, 2026. This round covers the one commit since round 1 (`1b6bab0`): `scripts/check_reviews.py`, the comment on the status step in `.github/workflows/review-check.yml`, and `reviews/README.md`. The step's script is unchanged, line for line. The brief is `CLAUDE.md`, and the severity rules are the public starter's `REVIEW.md`, as in round 1. The round 1 review is in the branch history at `27ec54a`.

No Important findings. Both round 1 Important findings are fixed, and the commit also closes the first case under round 1's Pre-existing heading. Three optional nits follow.

## Round 1 findings

- **Important 1, fixed.** `reviews/README.md:3` now limits "gets this check" to a pull request from a branch in this repository, and says a fork's pull request gets a read-only token, so its run fails and posts no status. The step comment at `.github/workflows/review-check.yml:26-28` says the same. Both match the local run with the post refused: the step exits 1 and nothing is posted, with a ready review and with none.
- **Important 2, fixed.** `scripts/check_reviews.py:97` puts `reviews: ok, ` in front of every success line, so `CLAUDE.md:5` holds again without a change to the brief. Run for a reviewed pull request, a push to main, a local run on main and a tree with neither folder: each prints one line that starts with those words. The workflow posts that line as the description, and the longest one seen is 100 characters, inside the 140 the step keeps.
- **Nit 1, fixed.** The README now says a push to main reads no branch review and posts success that says so, and puts "Apart from that" in front of the sentence about when success comes.
- **Nit 2, mostly taken.** The README now says the `Reviewed:` commit is "no longer in the repository" and that a force-push "usually" leaves that, which is what the script tests.
- **Pre-existing 1, first case fixed.** See the next section. The other two cases are now stated in the README, the step comment and the script's docstring.
- **Nits 3 and 4 were left as they are.** Both stay optional.

## The new check for a dropped folder

`scripts/check_reviews.py:57-61`. On a pull request, when the merged tree has no `reviews/` folder and the base branch has one, the script adds a problem and exits 1. The message does not match the pending pattern at `.github/workflows/review-check.yml:45`, so the step posts failure and fails, which is what `reviews/README.md:3` now says.

Each row is a local run of the committed step, set up as in round 1, with `GITHUB_BASE_REF` set as the runner sets it.

| Case | Status posted | Job |
| --- | --- | --- |
| Pull request deletes `reviews/`, base main has it | failure | fails |
| Pull request turns `reviews` into a plain file | failure | fails |
| Pull request deletes `reviews/`, base is another branch that has it | failure | fails |
| Pull request deletes `reviews/` and adds a reviewed `out/` file | failure | fails |
| Pull request empties `reviews/` but keeps the folder | pending | passes |
| Base has no `reviews/`, only `out/` with a ready review | success | passes |
| Push to main with neither folder | success | passes |

The last two rows are the design: the folder being there is what turns the pull request check on. The base branch name reaches git as one argument behind an `origin/` prefix, so nothing in it runs or is read as an option.

All of round 1's cases were run again against this commit. Every state is the same as in round 1, apart from the dropped-folder row above, and every success description now starts `reviews: ok, `. All thirteen rows of the updated pull request description reproduce in state and description.

## Nit

1. **The new check passes when the base branch can't be read.** `scripts/check_reviews.py:60`. `git cat-file -e` fails the same way for a missing folder and for a missing ref, and the script treats both as "the base has no folder". Run with the `origin/main` ref removed from the checkout, and again with an empty `GITHUB_BASE_REF`, a pull request that deletes `reviews/` got success, "reviews: ok, nothing to review". Neither happens with the workflow as committed, since `fetch-depth: 0` at `.github/workflows/review-check.yml:17` fetches every branch and GitHub sets the base name on every pull request. A copy that drops the full fetch would reopen the hole without a sign. Treating an unreadable base as a problem on a pull request would close it.

2. **"The merge stays blocked" for a fork is true only where main requires the status.** `reviews/README.md:3`. The condition comes two sentences later. In a fresh copy with no branch protection, a fork's pull request has a failed run and nothing holding the merge.

3. **The description's "byte-identical to the starter's copies" is not yet true of anything public.** The three copies here match the starter's local commit `8c8b2ac` byte for byte: the script, `reviews/README.md`, and the step from its `- name:` line to the end of the file. That commit is not pushed. The starter's pushed branch is still at `dacefbd`, and all three differ from it. Pushing the two branches together makes the sentence true.

## Not verified

- No runner has seen this commit, since it is not pushed. The step's script is unchanged from the one that ran on `1b6bab0`, and that run posted pending. The test suite was not re-run, since no application code or test changed.
- The fork outcome still rests on GitHub's documented token rule and the local run with the post refused.
- The local runs used bash 3.2 and BSD tools, as in round 1.
- The description's style check was not re-run. The added prose, the commit message and the description were searched for em dashes, semicolons and private details, and none turned up.
