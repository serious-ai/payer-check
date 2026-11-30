Verdict: ready
Reviewed: 620785186e7d5db8375c1ecc4aa51e19008d0bd9

Round 1, November 30, 2026. This review covers the one commit on the branch (`6207851`, which changes `THIRD_PARTY.md` only, four lines added and two removed) and the pull request description. Read with the project brief, the review rules and the merged review of the license check at `reviews/license-check.md`. No workflow or application code changed.

No Important findings. Four optional nits and one question follow the checks.

The two rows at `THIRD_PARTY.md:19-20` now read "Approved by Chris Duff, November 30, 2026". The approval is the owner's decision as the pull request records it. This review can't see the conversation it came from, takes it as given and raises nothing on it.

## What was checked and holds

The new paragraph at `THIRD_PARTY.md:7` cites "the November 30, 2026 review". The merged review called its own look at the wheel "a first look", so this review opened the installed playwright 1.65.2 wheel, sorted every section and every package block of its bundled license files by the license text each carries, and read each place a denied or off-list name appears. Each sentence of the paragraph was checked against what is there.

- **"The playwright wheel bundles a Node.js runtime and the Playwright driver with their own license files." True.** The wheel's driver folder holds 119 files: one `node` binary (it reports v26.13.1), the Node.js license file (2,923 lines, 43 components listed), and the driver package with its own Apache-2.0 license, a notice file, a third-party notices file and three bundle license files.
- **"Which pip-licenses doesn't read." True.** pip-licenses 5.5.5 reports playwright 1.65.2 as Apache-2.0 and nothing more, locally and in both CI runs on this commit.
- **"They're used only in tests." True.** playwright is named in `requirements-dev.txt:3`, three test files, the `test` job and the README's test setup command. No page, demo or script that ships imports it.
- **"Found no copyleft or proprietary code shipping in them." Holds for the wheel that was opened.**
  - **Node.js license file.** It describes the Node.js source tree, and the wheel carries only the built binary. A search of the file for every denied name at `.github/workflows/ci.yml:31` finds two. GPL wording appears only in the ICU section, in the notes for two build scripts (`aclocal.m4` and `config.guess`), and each carries the Autoconf exception. Build scripts are not part of a built binary. The Artistic License 2.0 appears only in the npm section, and the wheel holds no npm directory, no corepack directory and no `node_modules` folder. The other 41 component sections carry MIT, BSD, Apache-2.0 or ISC texts, public domain dedications, the zlib license (zlib) or the Blue Oak Model License 1.0.0 (minimatch). The ICU section also holds a few older permissive notices in their own wording, for word-break dictionary data and an install script.
  - **Driver bundle notices.** The two JavaScript bundle license files list 80 distinct inlined npm packages, and every one has a notice block. 67 are MIT (one of them by declared license with no text), seven carry the ISC text, five are BSD and one, minimatch, is under the Blue Oak Model License 1.0.0. The third bundle license file covers the WebP codec: libwebp under the 3-clause BSD license with Google's patent grant, and Emscripten under MIT or the University of Illinois/NCSA license. The driver's own notice says it derives from Puppeteer under Apache-2.0. One bundled shell script, `xdg-open`, carries the MIT text in its header.
  - **Word search.** A search of every file in the driver package for the denied names finds none used as a license. The only two hits for "proprietary" are documentation comments in the type files about browser formats and media codecs.
- **"The Node.js license file does name permissive licenses outside the list, such as the Unicode License V3 for ICU and zlib." True.** The ICU section opens with the Unicode License V3, and the zlib section carries the zlib license text. Neither is among the eight licenses at `THIRD_PARTY.md:3`.
- **The table rows match the tools.** pip-licenses reports defusedxml 0.7.1 as "Python Software Foundation License" and greenlet 3.5.6 as "MIT AND PSF-2.0". pyx12's metadata requires defusedxml, and playwright's requires greenlet, as the rows at `THIRD_PARTY.md:19-20` say.
- **Skips and exceptions still match both ways.** `.github/workflows/ci.yml:41` skips defusedxml and greenlet. `THIRD_PARTY.md:19-20` lists defusedxml and greenlet. Nothing else is skipped or listed.
- **The license steps reproduce.** With the nine packages from `requirements-dev.txt` and pip-licenses 5.5.5, the allowed-list step and the denied-name step both exit 0, the same nine names, versions and license strings as the CI log.
- **CI on the reviewed commit.** The push run and the pull request run both report head `6207851`. `licenses` is green on both. `test` is green on both and ends `169 passed in 53.65s` and `169 passed in 55.85s`, with the no-network page tests among them. `check` is red only because this file did not exist yet, and its log says the review file is missing.
- **The pull request description** lists what was added, what was removed and what the owner needs to decide, as the project brief asks.
- **Nothing private** in the diff, the commit message or the pull request description. No em dash and no semicolon in the added prose.
- **The merged review's Pre-existing 1 is cleared.** It asked for one line that either names the bundled runtime as outside the check or records a hand check. `THIRD_PARTY.md:7` records the hand check.

## Limits of this check

None of these changes the verdict.

- **Which wheel.** The wheel opened was the macOS arm64 build of 1.65.2, on Python 3.15. CI installs the Linux x86-64 build of 1.65.2 on Python 3.12. The Linux wheel was not opened. The driver package is JavaScript and the Node.js license file belongs to the Node.js release, so the two builds should differ only in the `node` binary.
- **Files with no notice.** The driver's main bundle (`coreBundle.js`, which carries only an Apache-2.0 tag), its four web interfaces (trace viewer, recorder, dashboard and HTML report), three copies of an icon font and a few logo images have no third-party license notice inside the wheel. For those the result rests on the word search, which is weaker than reading a license. The logos are artwork, and the paragraph speaks only of code.

## Nit

All optional. Any of them can ride in a later change to this file.

1. `THIRD_PARTY.md:7`. The parenthetical is true but partial. The same Node.js license file also names the GPL (two ICU build scripts, each with the Autoconf exception) and the Artistic License 2.0 (npm), both on the denied list at `.github/workflows/ci.yml:31`, for code the wheel doesn't carry. A reader who searches that file will find both and may doubt the paragraph. One clause settles it, such as "its GPL and Artistic License text covers ICU build scripts and npm, which the wheel doesn't carry". The Blue Oak Model License 1.0.0 for minimatch is a third off-list permissive license, and it sits in the driver's bundle notices as well as the Node.js file.
2. `THIRD_PARTY.md:7`. "The Unicode License V3 for ICU and zlib" reads as though zlib were under the Unicode license. zlib has its own license. "The Unicode License V3 for ICU and the zlib license for zlib" says what the file says.
3. `THIRD_PARTY.md:7`. "The November 30, 2026 review" doesn't say which review. A pointer to `reviews/license-check.md` and to this file would let a reader find the evidence. The paragraph also names pip-licenses one paragraph before `THIRD_PARTY.md:9` introduces it. Placed after `THIRD_PARTY.md:11`, it would sit beside the bundled-library case it answers, the way `THIRD_PARTY.md:13` does for pyx12.
4. The pull request description pastes no command output for the new paragraph or the test run. The project brief asks for pasted evidence. The CI runs and the checks above stand in for it here, and nothing but one documentation file changed.

## Question

1. `THIRD_PARTY.md:3` read with `THIRD_PARTY.md:7`. Line 3 says any license outside the eight needs written approval recorded in this file. The new paragraph names two such licenses inside a test tool's bundled runtime (Unicode License V3 and zlib), and the wheel holds at least a third (Blue Oak, per Nit 1), with no exception row and without the words "sits outside this check" that `THIRD_PARTY.md:5` gives Chromium. Line 5 already says nothing third-party ships, so this doesn't block. Is the bundled runtime meant to sit outside the check the way Chromium does? If so, saying it in those words would close the gap between the two lines.
