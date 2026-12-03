#!/usr/bin/env python3
"""Every piece of finished work needs an independent review (Opus 5.5) that says it's ready.

The project's reviewer subagent in .claude/agents/ writes the review. This check holds it,
in two shapes, each on only when its folder exists:

- Outputs (`out/` exists): every out/*.md other than README.md needs out/reviews/<name>
  whose first line is "Verdict: ready".
- Pull requests (`reviews/` exists): the branch needs reviews/<branch>.md whose first line is
  "Verdict: ready" and which names the commit it reviewed on a "Reviewed: <40-character sha>"
  line. Only review files (this branch's reviews/<branch>.md and out/reviews/) may change after
  that commit, so a review can't go stale. In GitHub the branch check runs on every pull
  request into main from a branch in this repo, whatever the branch is called (set PR_HEAD_SHA
  to the pull request's head commit). A pull request that drops reviews/ while main has it
  fails, and one from a branch cut before main had reviews/ waits until its review is
  committed. Run locally, it checks the current branch, and skips main, master and a detached
  HEAD.

In GitHub, .github/workflows/review.yml runs main's copy of this script against the pull
request's files (REVIEW_ROOT), so a pull request that edits this script, the workflow or
anything else in scripts/ is still judged by main's version. Unless branch protection requires
`review` from the repo's review App (see review.yml), a workflow on any pushed branch can still
post the `review` status itself, so a reviewer reads any change under .github/ first.

On success it prints one line starting "reviews: ok, " that says what was read. The workflow
posts that line as the `review` status.

Run: python3 scripts/check_reviews.py (REVIEW_ROOT=<folder> checks another checkout with this copy)
"""
import os
import re
import subprocess
import sys
from pathlib import Path

gate = Path(__file__).resolve().parent.parent
root = Path(os.environ.get("REVIEW_ROOT") or gate).resolve()
problems = []
read = []


def git(*args, strip=True):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return r.stdout.strip() if strip else r.stdout


def first_lines(path):
    if not path.resolve().is_relative_to(root):
        return ["(points outside the repository)"]
    return path.read_text(encoding="utf-8").splitlines()


out = root / "out"
if out.is_dir():
    outputs = [f for f in sorted(out.glob("*.md")) if f.name != "README.md"]
    for f in outputs:
        review = out / "reviews" / f.name
        if not review.is_file():
            problems.append(f"out/{f.name}: no review. Run the reviewer subagent on it.")
        elif first_lines(review)[:1] != ["Verdict: ready"]:
            problems.append(f"out/{f.name}: review is not 'Verdict: ready'. Fix the Important findings and re-run the reviewer.")
    read.append(f"{len(outputs)} out/ file(s) with a ready review")

in_ci = bool(os.environ.get("GITHUB_ACTIONS"))
pull_request = in_ci and os.environ.get("GITHUB_EVENT_NAME") in ("pull_request", "pull_request_target")
base = os.environ.get("GITHUB_BASE_REF", "")
if root != gate:
    # Main's copy judging a pull request's checkout: main itself is the base.
    base = "main"
    base_has_reviews = (gate / "reviews").is_dir()
else:
    base_has_reviews = bool(base) and git("cat-file", "-e", f"refs/remotes/origin/{base}:reviews") is not None
if pull_request and not (root / "reviews").is_dir() and base_has_reviews:
    # A branch cut before main had reviews/ never deleted it: it waits for its review. Only main's copy can tell, since it knows which commit main is at.
    main_sha = git("-C", str(gate), "rev-parse", "HEAD") if root != gate else None
    fork_point = git("merge-base", "HEAD", main_sha) if main_sha else None
    branch_name = os.environ.get("GITHUB_HEAD_REF", "")
    if fork_point and branch_name and git("cat-file", "-e", f"{fork_point}:reviews") is None:
        problems.append(f"reviews/{branch_name}.md: missing. This branch was cut before main had reviews/, so run the reviewer subagent on it (merging main first brings in reviews/README.md).")
    else:
        problems.append(f"reviews/ is gone on this pull request, but {base} has it. Restore the folder, since it turns the review check on.")

if (root / "reviews").is_dir():
    if in_ci:
        branch = os.environ.get("GITHUB_HEAD_REF", "") if pull_request else ""
        if pull_request and not branch:
            problems.append("GITHUB_HEAD_REF is empty on a pull request, so no branch review could be read.")
    else:
        branch = git("rev-parse", "--abbrev-ref", "HEAD") or ""
        if branch in ("main", "master", "HEAD"):
            branch = ""
    if branch:
        review = root / "reviews" / f"{branch}.md"
        if not review.is_file():
            problems.append(f"reviews/{branch}.md: missing. Commit the work, then run the reviewer subagent on this branch.")
        else:
            lines = first_lines(review)
            reviewed = next((l.split(":", 1)[1].strip() for l in lines if l.startswith("Reviewed:")), "")
            head = os.environ.get("PR_HEAD_SHA") or git("rev-parse", "HEAD")
            if lines[:1] != ["Verdict: ready"]:
                problems.append(f"reviews/{branch}.md: not 'Verdict: ready'. Fix the Important findings and re-run the reviewer.")
            elif not re.fullmatch(r"[0-9a-f]{40}", reviewed) or git("cat-file", "-e", f"{reviewed}^{{commit}}") is None:
                problems.append(f"reviews/{branch}.md: needs a 'Reviewed: <full 40-character sha>' line naming a commit on this branch.")
            else:
                diff = git("diff", "--no-renames", "--name-only", "-z", reviewed, head, strip=False)
                if diff is None:
                    problems.append(f"reviews/{branch}.md: couldn't diff {reviewed[:7]} against {head}. Fetch full history and re-run.")
                    diff = ""
                # Only review files may change after the reviewed commit: this branch's review and
                # out/reviews/. Anything else in reviews/, its README included, needs a new review.
                stale = [p for p in diff.split("\0") if p and p != f"reviews/{branch}.md" and not p.startswith("out/reviews/")]
                if stale:
                    problems.append(f"reviews/{branch}.md: reviewed {reviewed[:7]}, but {', '.join(stale[:5])} changed since. Re-run the reviewer.")
                else:
                    read.append(f"independent review ready for {head[:7]}")
    else:
        read.append("no branch review read (only pull requests need one)")

print("\n".join(problems) or "reviews: ok, " + (", ".join(read) or "nothing to review (no out/ or reviews/ folder)"))
sys.exit(1 if problems else 0)
