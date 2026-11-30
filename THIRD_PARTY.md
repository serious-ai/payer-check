# Third-party code

This repository follows Serious AI's code copyright procedure (adopted November 30, 2026). Every dependency must carry one of these licenses: MIT, BSD (2-clause or 3-clause), Apache-2.0, ISC, Python-2.0, Unlicense, 0BSD or CC0-1.0. Any other license needs Chris Duff's written approval, recorded in this file, before it ships.

The payer check page and the Python script use no third-party code. The dependencies here are the test tools in `requirements-dev.txt` and what they pull in.

The `licenses` job in `.github/workflows/ci.yml` runs `scripts/check_licenses.py` on every push and pull request. It fails when an installed dependency, direct or pulled in by another, reports any license outside that list. A package that reports several licenses passes only when every one of them is allowed. It skips only the packages listed below with a Status of Pending or Approved, by name, and reads them from this table.

The check covers the Python packages the tests install on Linux. It doesn't cover the Chromium build that Playwright downloads for the page test.

Main's branch protection requires `test` and `check`. Until it also lists `licenses`, a failed license job shows red on the pull request but doesn't block the merge in GitHub.

## Exceptions

| Package | License | What it's for | Status |
|---|---|---|---|
| defusedxml | Python Software Foundation License (PSF-2.0, the license text inside Python-2.0) | Pulled in by pyx12, which the tests use to cross-check the 835 parsing | Pending Chris's approval, logged November 30, 2026 |
| greenlet | MIT AND PSF-2.0 | Pulled in by playwright, which runs the page test that fails the build on any network request | Pending Chris's approval, logged November 30, 2026 |

To approve one, Chris changes its Status to "Approved" with the date. To refuse one, Chris changes its Status to "Refused" with the date, which takes it off the check's skip list, and the dependency that pulls it in gets replaced.
