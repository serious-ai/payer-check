# Third-party code

This repository follows Serious AI's code copyright procedure (adopted November 30, 2026). Apart from the exceptions below, every dependency carries one of these licenses: MIT, BSD (2-clause or 3-clause), Apache-2.0, ISC, Python-2.0, Unlicense, 0BSD or CC0-1.0. Any other license needs written approval from Chris Duff, Serious AI's owner, recorded in this file before it ships.

The pages, demos and Python scripts that ship use no third-party code. The dependencies here are the test tools in `requirements-dev.txt` and the Python packages they pull in. The Chromium build the `test` job downloads for the page test is not a Python package and sits outside this check.

The playwright wheel bundles a Node.js runtime and the Playwright driver with their own license files, which pip-licenses doesn't read. They're used only in tests, and the November 30, 2026 review found no copyleft or proprietary code shipping in them (the Node.js license file does name permissive licenses outside the list, such as the Unicode License V3 for ICU and zlib).

The `licenses` job in `.github/workflows/ci.yml` runs pip-licenses on every push and pull request. It fails when an installed dependency, direct or pulled in by another, carries a license outside that list, and main requires it to pass before a merge. It matches the exact license strings pip-licenses reports from each package's declared metadata. A second step fails any package that declares a copyleft, proprietary or non-commercial license (the GPL family, SSPL, MPL, EUPL, CDDL, EPL, OSL, CeCILL, Sleepycat, Artistic, Proprietary or Non-Commercial), even beside an allowed one.

Three cases the check can't settle get a hand check before they merge, and the result goes in this file. A package that declares more than one license passes when one is allowed and none matches a denied name. A package whose metadata contradicts itself is read by one field only. Libraries bundled inside a wheel (compiled code with its own license file) aren't read at all. A license string made only of allowed licenses that the list doesn't name yet, such as "Apache-2.0 AND MIT", fails until its exact string is added to the allowed list. The allowed-list step skips only the packages listed below, by name.

pyx12 reports only the generic "BSD License" classifier, which the check accepts. Its license file is the 3-clause text, checked by hand on November 30, 2026. Any new package that reports only that generic string gets the same hand check before it merges.

## Exceptions

| Package | License | What it's for | Status |
|---|---|---|---|
| defusedxml | Python Software Foundation License (PSF-2.0, the license text inside Python-2.0) | Pulled in by pyx12, which the tests use to cross-check the 835 parsing | Approved by Chris Duff, November 30, 2026 |
| greenlet | MIT AND PSF-2.0 | Pulled in by playwright, which runs the page test that fails the build on any network request | Approved by Chris Duff, November 30, 2026 |

To approve one, Chris changes its Status to "Approved" with the date. To refuse one, the dependency that pulls it in gets replaced, and the package comes off the check's skip list.
