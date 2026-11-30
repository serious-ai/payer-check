# Reviews

One file per branch, `reviews/<branch name>.md`, written by the `reviewer` subagent (`.claude/agents/reviewer.md`). Its first line is the verdict and its second names the commit it reviewed. `scripts/check_reviews.py` fails a pull request until its review says `Verdict: ready` and nothing outside this folder has changed since that commit.

This folder being here is what turns the pull request check on. A project that hands back documents in `out/` instead gets its reviews in `out/reviews/`.
