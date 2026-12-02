Verdict: ready
Reviewed: 73cb581e3e9cba509360df398d8902f39dd0e4e9

Round 1, December 2, 2026. This round covers the one commit on the branch against main (pull request 28, draft): `.github/workflows/review-check.yml` deleted (54 lines) and one changed line in `CLAUDE.md`. No application code, test or sample file changed, and `scripts/check_reviews.py`, `.github/workflows/review.yml`, `reviews/README.md` and `.claude/agents/reviewer.md` are untouched. Read with `CLAUDE.md`, the project brief and the review rules. The `.github/` change was read first, as `.claude/agents/reviewer.md:9` asks.

## Important

None.

## Nit

1. **`CLAUDE.md:5` says the review workflow runs on every pull request into main.** `.github/workflows/review.yml:26` skips a pull request from a fork, so on this public repo a fork's pull request gets no `review` status and can't merge. `reviews/README.md:3` says so. Adding "from a branch in this repo" to the clause would match it.

## Pre-existing

None.

## The live `review` status

- Run: https://github.com/serious-ai/payer-check/actions/runs/46979199759
- Status on `73cb581`: `review` pending, "Waiting for a Fable review of 73cb581", posted 2026-12-02T21:53:33Z by `github-actions[bot]`. It is the only status on the commit, and its link is the run above.
- The run is the `review` workflow (`.github/workflows/review.yml`) on `pull_request_target`. Its log shows the gate checked out at main's commit `2f51dc1`, the pull request checked out at `73cb581` under `pr`, `REVIEW_ROOT: pr`, the script's line "reviews/review-from-main-step-two.md: missing", and "review status on 73cb581...: pending". The job's token holds Contents read, Metadata read and Statuses write.
- A second `review` run on this head (46979269605) is skipped. It came from an edit to the description, which the job's condition leaves out.
- The two `checks` runs on this head (pull request and push) ran `test` and `licenses` with a token that holds Contents read and Metadata read, and their logs post no status.

## What was checked

- **No workflow left in this tree posts `review` or holds `statuses: write`, apart from `review.yml`.** The tree has two workflows. `.github/workflows/ci.yml` sets `permissions: contents: read` for the whole file and calls no status or check-run API. `.github/workflows/review.yml` is the only file with `statuses: write`, and `.github/workflows/review.yml:77` is the only line in the repo that posts a status. The repo's default token permission is read, and no job is named `review`.
- **Every required check still has a job.** Main's protection requires `test`, `licenses` and `review` from GitHub Actions, with admins included, and the default branch is main. `test` and `licenses` are the two jobs in `ci.yml`, both green on this head (the pull request run and the push run). `review` is the status `review.yml` posts from main. The deleted file held only the `check` job, which no rule requires.
- **Docs that named the deleted file.** `CLAUDE.md:5` was the only one outside the review records, and it now names the review workflow. The change is the last clause only, so no other rule in that line moved. `THIRD_PARTY.md:12` points at `ci.yml` and stays right. `reviews/README.md:3` and `.claude/agents/reviewer.md:9` already describe main's copy as the source, and with the old step gone that is now the whole picture for this repo's own workflows.
- **The description's claims.** It has the added, deleted and decisions sections. "The old step, its job and `review-check.yml`, which held nothing else, and its `statuses: write` permission" matches the diff. "Every other job and required check name is kept" holds. "Main's copy is the only poster in this repo" holds for this tree. The starter's pull request 9 is merged. The run link and status the Evidence section points to are in the section above.
- **Privacy.** The diff, the commit message, the pull request title, the body and both saved versions of the body hold no private repository name, client or prospect name, local path or email address. The commit carries GitHub and Anthropic no-reply addresses only, the same as the commits already on main. This file holds none of those either.

## check_reviews.py

Run after this file was written, on the branch at `73cb581`:

```
$ python3 -P scripts/check_reviews.py
reviews: ok, Fable review ready for 73cb581
```
