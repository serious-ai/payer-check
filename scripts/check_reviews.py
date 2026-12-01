#!/usr/bin/env python3
"""Every piece of finished work needs a Fable review that says it's ready.

The project's reviewer subagent in .claude/agents/ writes the review. This check holds it,
in two shapes, each on only when its folder exists:

- Outputs (`out/` exists): every out/*.md other than README.md needs out/reviews/<name>
  whose first line is "Verdict: ready".
- Pull requests (`reviews/` exists): the branch needs reviews/<branch>.md whose first line is
  "Verdict: ready" and which names the commit it reviewed on a "Reviewed: <40-character sha>"
  line. Only review files (reviews/, out/reviews/) may change after that commit, so a review
  can't go stale. In GitHub the branch check runs on every pull request, whatever its head
  branch is called, and a push reads no branch review (set PR_HEAD_SHA to the pull request's
  head commit). A pull request that drops reviews/ while its base branch has it fails. Run
  locally, it checks the current branch, and skips main, master and a detached HEAD.

A pull request runs its own copy of everything in scripts/ and .github/, this script and the
workflow included, so one that edits any of it is judged by its own version. Its review is what
catches that, so a reviewer reads any change to them first.

On success it prints one line starting "reviews: ok, " that says what was read. The workflow
posts that line as the `review` status.

Run: python3 scripts/check_reviews.py
"""
import os
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
problems = []
read = []


def git(*args):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def first_lines(path):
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
pull_request = in_ci and os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
base = os.environ.get("GITHUB_BASE_REF", "")
if pull_request and not (root / "reviews").is_dir() and base and git("cat-file", "-e", f"origin/{base}:reviews") is not None:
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
                diff = git("diff", "--no-renames", "--name-only", reviewed, head)
                if diff is None:
                    problems.append(f"reviews/{branch}.md: couldn't diff {reviewed[:7]} against {head}. Fetch full history and re-run.")
                    diff = ""
                stale = [p for p in diff.splitlines() if p and not p.startswith(("reviews/", "out/reviews/"))]
                if stale:
                    problems.append(f"reviews/{branch}.md: reviewed {reviewed[:7]}, but {', '.join(stale[:5])} changed since. Re-run the reviewer.")
                else:
                    read.append(f"Fable review ready for {head[:7]}")
    else:
        read.append("no branch review read (only pull requests need one)")

print("\n".join(problems) or "reviews: ok, " + (", ".join(read) or "nothing to review (no out/ or reviews/ folder)"))
sys.exit(1 if problems else 0)
