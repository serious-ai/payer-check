Verdict: changes needed
Reviewed: 0239b064d75c54a40d987f2bacc6f71cabe2d8e1

Round 1. Covers the one commit on this branch (`.github/workflows/ci.yml`, `README.md`, `THIRD_PARTY.md`), pull request 9 and its description. Read against the project brief, the review rules and the text of the code copyright procedure, which is a private document (read November 30, 2026).

## What was checked, and how

| Claim | Result | Basis |
|---|---|---|
| Procedure adopted November 30, 2026, and rule 3 says what `ci.yml:21-23` says | Holds | The procedure's own text. Rule 3: each repository runs an automated dependency license check on every change, a dependency outside the allowed list fails it, and a failed check blocks the merge. |
| Allowed list in `THIRD_PARTY.md:3` | Holds, slightly narrower | Rule 2 lists MIT, BSD, Apache-2.0, ISC, Python-2.0, Unlicense, 0BSD and CC0. The file adds "2-clause or 3-clause" and "-1.0". See nit 2. |
| pip-licenses 5.5.5, on every push and pull request | Holds | `ci.yml:2-4` and `ci.yml:33`. The CI log for this commit installs 5.5.5. |
| The nine packages and their license strings | Holds | Fresh install of `requirements-dev.txt` plus pip-licenses 5.5.5 in a throwaway environment, then `pip-licenses --from=mixed`. Same nine rows, versions and strings as the CI `licenses` log for this commit. |
| The check passes with the two skips and fails without them | Holds | With `--ignore-packages defusedxml greenlet`: exit 0, seven rows. With no skips: exit 1 on defusedxml. Skipping defusedxml alone: exit 1 on greenlet. |
| defusedxml is under the Python Software Foundation License, pulled in by pyx12 | Holds | Installed metadata of defusedxml 0.7.1 (classifier, and a license file that is the PSF License Version 2). pyx12 4.1.0 declares `defusedxml>=0.7`. |
| greenlet is MIT AND PSF-2.0, pulled in by playwright | Holds | greenlet 3.5.6 declares that license expression and ships both texts. playwright 1.65.2 declares `greenlet<4.0.0,>=3.1.1`. |
| PSF-2.0 is the license text inside Python-2.0 | Holds | In the SPDX list, Python-2.0 is the full Python license stack and PSF-2.0 is the PSF agreement within it. |
| Both exceptions are test-only | Holds | pyx12 is imported only in `tests/reference/downcoding_check.py:25`, reached from `tests/test_cli.py:61` and `:83`. playwright is imported only in `tests/test_page.py:24`, `tests/test_deidentify.py:216` and `tests/test_pnl_normalizer.py:254`. |
| The page and the script use no third-party code (`THIRD_PARTY.md:5`) | Holds, and for more than it says | All three pages have one inline script each and load nothing from outside. Every script at the root and under `tools/` imports the standard library only. |
| No application code changed | Holds | The diff touches three files, none of them code. |
| An unlicensed or unknown dependency fails | Holds | A synthetic package with no license metadata reports `UNKNOWN` and the check exits 1. A package with only a GPL classifier exits 1. A package whose license expression is `MIT AND GPL-3.0-only` exits 1, since an expression is matched whole. |
| A dependency outside the allowed list fails the check | Does not hold in one case | Important 1. |
| Main requires `licenses` before a merge (`THIRD_PARTY.md:7`, `ci.yml:22`) | Not yet | Nit 1. |
| Tests | Pass in CI | The `test` job on this commit: 169 passed, the no-network page tests included. Not re-run here, since no code changed and this machine has no browser installed for Playwright. |
| Nothing private in the diff, commit message or description | Holds | No client or prospect names, private repository names, local paths or email addresses. |

## Open decision for the owner

The two exceptions in `THIRD_PARTY.md:13-14` are pending the owner's approval. Under the project brief, a pull request with an open decision for the owner does not merge, whatever this review says. Approving or refusing changes those two lines, which is a change outside `reviews/`, so this review goes stale and the reviewer runs again. Getting the decision before the next round saves a round.

## Important

1. **`.github/workflows/ci.yml:37`. A package that declares two license classifiers passes when only one of them is on the list.** pip-licenses 5.5.5 fails a package under `--allow-only` only when none of its reported licenses is allowed (`piplicenses.py:499`, `len(uncommon_licenses) == len(license_names)`). A package with a license expression reports one string and is matched whole, so that path is sound. A package that still declares its license by classifiers reports one string per classifier, and one allowed string is enough. Reproduced with the job's exact `ALLOWED` value and flags:
   - tqdm 4.66.4 reports `MIT License; Mozilla Public License 2.0 (MPL 2.0)`. The check exits 0. MPL-2.0 is outside the list.
   - A synthetic package with the classifiers `MIT License` and `GNU General Public License v3 (GPLv3)` reports both. The check exits 0.

   So `THIRD_PARTY.md:7` ("It fails when an installed dependency, direct or pulled in by another, carries a license outside that list") and the comment at `ci.yml:21-22` are not true for these packages, and the pull request's purpose is to make that sentence true. No package installed today is affected. The fix is to fail when any reported license of a package is off the list, for example by reading `pip-licenses --from=mixed --format=json` and checking each part of the `License` field, which pip-licenses joins with `; `. A true either-or dual license then needs its own exact entry or a line in `THIRD_PARTY.md`, the way `Apache-2.0 OR BSD-2-Clause` already has one. The fix should come with a run that shows a two-classifier package failing.

2. **Pull request 9 description. No evidence is pasted.** The brief asks for the exact commands run and their output in the description, and counts a claim without it as unchecked. The review rules list this among the checks that block. The description states the license strings, the pass and the two exceptions with no command output, and it asks the owner to approve the exceptions on those strings. The content is right (see the table above). What is missing is the paste: the `pip-licenses --from=mixed` table, the check run with the two skips (exit 0) and without them (exit 1 with the message), and the test summary line with the no-network tests. Editing the description needs no commit.

3. **Pull request 9 state. It was opened ready for review, not as a draft.** The API shows `draft: false`, created 2026-11-30T19:56:46Z, and the timeline has no ready-for-review event, so it never was a draft. The brief's guardrail is that pull requests open as drafts and are marked ready only after a ready review, with no decision open for the owner. It matters here: main's required checks are `test` and `check`, so once this file says ready, nothing in GitHub holds the pull request while the decision on the exceptions is still open. Convert it to a draft until both are settled.

## Nit

None of these blocks.

1. `THIRD_PARTY.md:7` and `ci.yml:22` say main requires the job. Main's required checks today are `test` and `check` (branch protection read November 30, 2026). The description says `licenses` gets added after the merge. It is a repo setting, so no commit closes it. Until it is set, a failed license check does not block a merge, and rule 3 is not yet true here. Probe after merge: the required checks on main list `licenses`.
2. `THIRD_PARTY.md:3` says every dependency carries one of the listed licenses, and the table under it names two that don't. "Or is listed below" fixes it. The same line narrows BSD to 2-clause or 3-clause, while `ci.yml:27` accepts the classifier string `BSD License`, which doesn't say which BSD. pyx12 is the one package reporting it, and its license file is the 3-clause text. `README.md:235` names a procedure a reader can't open, and a link to `THIRD_PARTY.md` would put the allowed list one click away.
3. `ci.yml:27`. `BSD Zero Clause License` is not a string pip-licenses reports. The classifier is `Zero-Clause BSD (0BSD)`, and a synthetic package carrying it fails the check. It fails safe, so this is only a dead entry and a missing one.
4. `ci.yml:37` skips defusedxml and greenlet by name, at any version and under any license they report later. The approval being asked for is of a license. pip-licenses also takes `name:version` (tested), or the job could assert that the two skipped packages still report the strings in `THIRD_PARTY.md:13-14`.
5. `THIRD_PARTY.md:5-7`. The job sees Python packages as installed on Linux with Python 3.12. It does not see the Chromium build that Playwright downloads for the tests, the Node runtime inside the Playwright package, or packages pulled in only on other systems or older Python versions. All are test tools and none ships with the page or the script. One sentence saying what the job covers would keep the file exact.

## Pre-existing

- `requirements-dev.txt:2-4` pins three packages and leaves what they pull in unpinned, so the installed set can change with no commit. The new job runs on push and pull request only, so a license that changes upstream shows at the next push, not when it happens.
- defusedxml and greenlet have been installed by the tests on main with no recorded approval. This pull request is what brings them to the owner, so nothing more is asked here.
