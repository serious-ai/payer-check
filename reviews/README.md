# Reviews

One file per branch, `reviews/<branch name>.md`, written by the `reviewer` subagent (`.claude/agents/reviewer.md`). Its first line is the verdict and its second names the commit it reviewed. `scripts/check_reviews.py` holds a pull request until its review says `Verdict: ready` and nothing outside this folder has changed since that commit. The workflow that runs it posts the result as the `review` commit status: pending while the review is missing or out of date, failure when it says changes needed, and success once it's ready. Branch protection requires `review`, so the pull request waits without a failed run.

This folder being here is what turns the pull request check on. A project that hands back documents in `out/` instead gets its reviews in `out/reviews/`.
