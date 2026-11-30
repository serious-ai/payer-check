# payer-check

Before calling work done, commit it and run the `reviewer` subagent (`.claude/agents/reviewer.md`, Fable at high effort) on your branch. It reads the project brief and `REVIEW.md` named in your thread's instructions, plus this repo's tests. Fix every Important finding and re-run it until `reviews/<branch>.md` starts `Verdict: ready`, three rounds at most. The thread that did the work never writes or edits its own verdict. `python3 scripts/check_reviews.py` must print ok, and the review-check workflow runs it on every pull request.
