Verdict: ready
Reviewed: 5c73b2fc9f431956f42071a9f489210e7e1c1c0b

Round 3, November 30, 2026, the last round the review rules allow. Round 2 reviewed `681ef5f` and raised one Important finding and three optional nits. This round covers the one commit since then (`5c73b2f`, which changes `.github/workflows/ci.yml` and `THIRD_PARTY.md`), the updated pull request description, and whether each round 2 item landed. Read with the project brief, the review rules and Serious AI's code copyright procedure. No application code changed.

No Important findings. The two pending exceptions at `THIRD_PARTY.md:17-18` wait for Chris's approval, as the pull request description says, and they are not a finding.

## Round 2 findings, and where each stands

1. **Important 1: a package that reports two licenses passed with one of them off the list, and three places said more than the job can tell. Fixed by the wording route, with more denied names on top, less the step name.**
   - **More denied names.** `.github/workflows/ci.yml:31` now also names EPL by its short form, OSL, CeCILL, Sleepycat, Artistic, Proprietary and Non-Commercial. Round 2 listed eight two-classifier pairs that passed both steps. Six of them now exit 1 on the last step: MIT beside Other/Proprietary License, Free for non-commercial use, Artistic License, CeCILL-2.1 or Sleepycat License, and BSD beside Open Software License 3.0. Each was a fabricated package holding only metadata, added alone to the nine real packages, run with pip-licenses 5.5.5 and the two lists exactly as written at `ci.yml:30-31`.
   - **What still passes is now written down.** Two of the eight pairs still exit 0 on both steps: MIT beside Python Software Foundation License, and MIT beside the generic Apache classifier. The two contradicting-metadata cases from round 2 still exit 0 on both steps as well. `THIRD_PARTY.md:9` names both kinds as cases the check can't settle and commits to a hand check with the result recorded in that file. That is the wording route round 2 offered. The other route, a job that fails every package showing several licenses, was not taken and is not needed.
   - **The wording matches the job.** `THIRD_PARTY.md:7` says the check matches the strings pip-licenses reports from declared metadata, and it lists the denied names. The comment at `ci.yml:23-26` says the last step fails a package when a declared license matches a denied name, and it points to `THIRD_PARTY.md` for what needs a hand check. The pull request description says the same. The step name at `ci.yml:42` is the one place that still reads wider than the step. See Nit 1.
2. **Nit 1, the missing `test` result line. Done.** The description now carries `169 passed in 61.45s` and says it came from the run on `681ef5f`, which is true.
3. **Nits 2 and 3** were optional and stand as round 2 left them.

## What was checked and holds

- **The CI runs are on the reviewed commit.** The push run and the pull request run both report head `5c73b2f`, with `test` and `licenses` green. `test` ends `169 passed in 59.03s` on the push run and `169 passed in 57.49s` on the pull request run, and the no-network page tests are among them. `check` is red only because this file did not exist yet, and its log says the review file is missing.
- **The license table reproduces.** A clean Python 3.12 environment with `requirements-dev.txt` and pip-licenses 5.5.5 gives the same nine packages, versions and license strings as the job log and the description. The allowed-list step and the denied-name step both exit 0, so the new names catch none of today's packages. With no skips the allowed-list step exits 1 on greenlet with the message the description quotes. With only greenlet skipped it exits 1 on defusedxml.
- **The description's new test claim holds.** MIT beside GPLv3, Other/Proprietary License, Free for non-commercial use, Artistic License, Open Software License 3.0, CeCILL-2.1 or Sleepycat License exits 0 on the allowed-list step and exits 1 on the last step. The partial match ignores letter case, so "Non-Commercial" catches the lower-case classifier. "CeCILL" catches the CeCILL-B classifier too.
- **Nothing that failed before passes now.** MIT beside the LGPLv3, AGPLv3, MPL 2.0, EPL 2.0, EUPL 1.2 or CDDL 1.0 classifier still exits 1 on the last step. A License field naming MIT and SSPL-1.0 together still exits 1 on both steps. The generic Apache classifier alone and a package with no license data each still exit 1 on the allowed-list step.
- **The new sentences at `THIRD_PARTY.md:9` are true.** The expression "Apache-2.0 AND MIT" exits 1 on the allowed-list step, as the file says. A License field of GPL-3.0 with an MIT classifier reports MIT License only, and a license expression of MIT with a GPLv3 classifier reports MIT only, so contradicting metadata is read by one field. pip-licenses reports playwright as Apache-2.0 and nothing more, though its wheel carries other code with its own license files, so bundled libraries are not read. See Pre-existing 1.
- **The stated limit is the real limit.** Five more pairs outside the denied names exit 0 on both steps: MIT beside Qt Public License, Apple Public Source License, Aladdin Free Public License, Free To Use But Restricted, or GNU Free Documentation License. `THIRD_PARTY.md:9` says a package passes when one license is allowed and none matches a denied name, and gives that case a hand check, so these are covered by what the file says and are not a finding.
- **Skips and exceptions still match both ways.** `ci.yml:41` skips defusedxml and greenlet. `THIRD_PARTY.md:17-18` lists defusedxml and greenlet. Nothing else is skipped or listed.
- **Main still requires the job.** Branch protection, read through the GitHub API on November 30, 2026, requires `test`, `check` and `licenses` and applies to administrators.
- **The net change is still small.** Three files and 46 added lines against main, with no application code.
- **Nothing private** in the new commit, its message or the pull request description. No em dash and no semicolon in the added prose.

## Nit

Both are optional.

1. `.github/workflows/ci.yml:42`. The step name says no copyleft, proprietary or non-commercial license is declared. The step can tell only that no declared license matches a name at `ci.yml:31`. The comment above it and `THIRD_PARTY.md:7` and `THIRD_PARTY.md:9` already say so. A name such as "No denied license name declared, even beside an allowed one" would agree with them.
2. `THIRD_PARTY.md:9`. The paragraph opens with "Three cases" and its fourth sentence describes a different kind of case, a new compound string that fails by itself until someone adds it. The pull request description and the commit message count that one as a fourth hand-check case. Moving the sentence up to `THIRD_PARTY.md:7` would make the file's own count right.

## Pre-existing

One new item. Round 2's item stands and is not repeated.

1. `requirements-dev.txt:3`, read with `THIRD_PARTY.md:5` and `THIRD_PARTY.md:9`. playwright was a dependency before this pull request, and its wheel bundles a Node.js runtime and the Playwright driver, each with its own license files. pip-licenses reports the wheel as Apache-2.0 and reads none of that. This is the third case `THIRD_PARTY.md:9` names, and the file records no hand check for it. A first look found no copyleft or proprietary code shipping. The driver holds no npm directory, the GPL wording in the Node.js license file sits in the notes for ICU's build scripts and carries the Autoconf exception, and a word search of the driver's bundle notices finds none of the denied names. The Node.js license file does name licenses outside the eight on the list, such as the Unicode License V3 for ICU and the zlib license. One line clears it: name the bundled runtime beside Chromium at `THIRD_PARTY.md:5` as outside this check, or record a hand check the way `THIRD_PARTY.md:11` does for pyx12. It does not block this pull request.
