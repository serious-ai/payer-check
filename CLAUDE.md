# payer-check

This repo is public, and its main branch is the website at check.seriousai.partners. Keep every file, review, commit message and pull request free of private details: no client or prospect names, private repo names, local paths or email addresses.

Read `docs/threat-model.md` before changing a page, a script or `tools/`. It says what must never break and what isn't worth guarding. Test every change with the `verify` skill (`.claude/skills/verify/SKILL.md`).

Before calling work done, commit it and run the `reviewer` subagent (`.claude/agents/reviewer.md`, Opus 5.6 at high effort) on your branch. Its task must say where the project brief and review rules are, since this repo has no `AGENTS.md` or `REVIEW.md`, and that its review file is public. The reviewer stops and reports, without writing a verdict, when it can't read them. Fix every Important finding and re-run it until `reviews/<branch>.md` starts `Verdict: ready`, three rounds at most. The thread that did the work never writes or edits its own verdict. `python3 scripts/check_reviews.py` must print ok, and the review workflow runs main's copy of it on every pull request into main.
