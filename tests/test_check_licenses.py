"""The license check fails any package with a license off the allowed list, every classifier counted."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import check_licenses as cl  # noqa: E402


def row(name, lic):
    return {'Name': name, 'Version': '1.0', 'License': lic}


def test_two_classifiers_one_off_the_list_fails():
    # pip-licenses joins classifiers with "; ". Its own --allow-only passes this row.
    assert cl.problems([row('tqdm', 'MIT License; Mozilla Public License 2.0 (MPL 2.0)')], set())
    assert cl.problems([row('x', 'MIT License; GNU General Public License v3 (GPLv3)')], set())


def test_allowed_rows_pass():
    rows = [row('a', 'MIT'), row('b', 'Apache-2.0 OR BSD-2-Clause'), row('c', 'BSD License; MIT License')]
    assert cl.problems(rows, set()) == []


def test_expression_is_matched_whole():
    assert cl.problems([row('greenlet', 'MIT AND PSF-2.0')], set())
    assert cl.problems([row('greenlet', 'MIT AND PSF-2.0')], {'greenlet'}) == []


def test_skip_list_is_the_exceptions_table():
    skip = cl.exceptions(cl.THIRD_PARTY.read_text(encoding='utf-8'))
    assert skip == {'defusedxml', 'greenlet'}
    table = '| Package | License | What | Status |\n|---|---|---|---|\n| foo | GPL | x | Refused, Dec 1 |\n'
    assert cl.exceptions(table) == set()
