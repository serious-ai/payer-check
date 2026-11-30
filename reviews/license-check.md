Verdict: ready
Reviewed: 589c227e1a4404a7e64e55079e7fdc0e64535712

Round 2. Covers what changed since round 1 (reviewed 0239b06): the one new commit (`.github/workflows/ci.yml`, `README.md`, `THIRD_PARTY.md`, `scripts/check_licenses.py`, `tests/test_check_licenses.py`), the edited description of pull request 9 and its state. Read against the project brief and the review rules. Round 1's findings are in this file's history at 589c227.

No Important finding is open. The pull request still waits for the owner, see the open decision below.

## Round 1 fixes, each re-checked

| Round 1 finding | Result | Basis |
|---|---|---|
| Important 1. A package with two license classifiers passed when one was on the list | Fixed | `scripts/check_licenses.py:51` splits what pip-licenses reports on `;` and fails the package when any part is off the list. Run here in a throwaway environment with pip-licenses 5.5.5: tqdm 4.66.4 (`MIT License; Mozilla Public License 2.0 (MPL 2.0)`) exits 1 and names MPL. A synthetic package with the MIT and GPLv3 classifiers exits 1. `tests/test_check_licenses.py:14` covers both rows. |
| Important 2. No evidence pasted in the description | Fixed, one part in prose | The description now pastes the script run (nine rows, two skipped, exit 0), the four new tests and the tqdm run (exit 1). Re-run here with the same versions: same rows, same strings, same exit codes. The full test run is stated in a sentence, for the first commit. See nit 1. |
| Important 3. Opened ready, not as a draft | Fixed | The API shows `draft: true`, and the timeline has a convert-to-draft event at 2026-11-30T20:10:42Z. |
| Nit 1. Files said main requires the job | Taken | `THIRD_PARTY.md:11` and `ci.yml:23` now say it doesn't yet. Main's required checks are still `test` and `check` (branch protection read November 30, 2026). |
| Nit 2. "Carries", BSD wording, README link | Partly taken | `THIRD_PARTY.md:3` says "must carry", and `README.md:235` links `THIRD_PARTY.md`. The generic `BSD License` string stays accepted. |
| Nit 3. Dead 0BSD entry | Taken | `scripts/check_licenses.py:28` has `Zero-Clause BSD (0BSD)`. A synthetic package carrying that classifier passes. |
| Nit 4. Skips are by name, at any version and license | Not taken | Still by name (`scripts/check_licenses.py:49`). It never blocked. |
| Nit 5. What the job covers | Partly taken | `THIRD_PARTY.md:9` names Linux and the Chromium build. |

## What else was checked in the new commit

| Claim | Result | Basis |
|---|---|---|
| The script fails closed | Holds | No license metadata reports `UNKNOWN` and exits 1. `MIT AND GPL-3.0-only` and `MIT OR GPL-3.0-only` exit 1, since an expression is matched whole. An empty license string fails. A missing pip-licenses or a pip-licenses error stops the script with a non-zero exit (`scripts/check_licenses.py:59-60`). |
| Allowed packages pass | Holds | A package with the BSD and MIT classifiers together passes, and so does the installed set. |
| The skip list is read from the exceptions table (`THIRD_PARTY.md:7`) | Holds | `scripts/check_licenses.py:35-42`. A row whose Status starts "Refused" is not skipped. A name spelled differently from what pip-licenses reports is not skipped, which fails safe. |
| CI on this commit | `licenses` and `test` pass, `check` fails as expected | `licenses`: the nine rows, `licenses: ok, 9 packages, 2 skipped by name`. `test`: 173 passed, the four new tests and the six page tests that fail on a network request included. The three that print a count print `network requests: 0`. `check` fails only because round 1's verdict was "changes needed". |
| The description's account of the first commit's CI | Holds | On 0239b06, `test` and `licenses` passed and `check` failed. |
| Nothing private in the diff, commit message or description | Holds | No client or prospect names, private repository names, local paths or personal email addresses. |

Not re-run here: the browser tests, since this machine has no browser installed for Playwright. The CI log for this commit stands in for them.

## Open decision for the owner

Unchanged from round 1. The two exceptions in `THIRD_PARTY.md:17-18` are pending the owner's approval, and the description also asks whether `licenses` joins main's required checks. Under the project brief, a pull request with an open decision for the owner does not merge, whatever this review says, and this one is a draft for that reason. Recording the decision changes `THIRD_PARTY.md`, which makes this review stale, so the reviewer runs once more after it.

## Important

None.

## Nit

None of these blocks.

1. Pull request 9 description. The full test run is a sentence about the first commit (169 passed). The run on this commit is in CI: `173 passed in 63.53s`, with the no-network tests. Pasting that line and the `network requests: 0` lines would finish what round 1 asked for. The tqdm paste shows two lines of the script's output and leaves out the other rows without saying so.
2. `scripts/check_licenses.py:40`. A Status of Pending skips a package the same way Approved does. A pull request that adds a dependency and a Pending row for it gets a green `licenses` job before the owner has said yes, and `THIRD_PARTY.md:3` asks for approval first. The file says openly that Pending is skipped (`THIRD_PARTY.md:7`), and it is what lets this pull request pass today. Once the two rows are decided, skipping only Approved would make the job hold the rule by itself.
3. `tests/test_check_licenses.py:32` pins the live table to exactly defusedxml and greenlet. `THIRD_PARTY.md:20` describes a refusal as one Status edit. That edit also turns the required `test` job red until the test is changed, and any new exception row does the same. As a tripwire that is useful. The file could say so, or the test could use a fixture table.

## Pre-existing

Nothing new. The two items from round 1 stand as written there.
