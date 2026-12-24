"""The hands-off scrub's promises.

1. The independent leak check passes a correct de-identified copy and FAILS every planted leak: an encounter
   number, a full date, a patient name, a phone number, a member ID, a note, an age over 89, a dropped row, and a
   raw value pasted into a kept column.
2. The watched-folder run: nothing happens until the folder is armed; a file still downloading is left alone; a
   passing file releases only the copy, its record and the leak report to the outbox, the key goes to
   keys-for-practice and the raw file is deleted; a failing file releases nothing and moves to quarantine.
3. Nothing that leaves PHI-Work (outbox files, notifications aside) carries a raw value or the raw file name.
"""
import csv, io, os, re, subprocess, sys, time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import deidentify as di  # noqa: E402
import deid_watch as dw  # noqa: E402

SAMPLE = ROOT / 'sample-data' / 'deid' / 'sample-cpt-payment-report.csv'


def no_scrub(cell, *args, **kwargs):
    """A scrub with a bug: it hands the cell back as it was read, with where characters that show nothing came out."""
    return cell[0], (cell[2] if len(cell) > 2 else ())


def copy_of(path, overrides=None, broken=False, monkeypatch=None):
    """broken=True stands in for a de-identifier with a bug: it keeps the column as asked AND skips its own
    inline scrub, so the raw values really do land in the copy. The leak check must catch that on its own."""
    data = path.read_bytes()
    if broken:
        monkeypatch.setattr(di, 'scrub', no_scrub)
    files = di.run(path.name, data, overrides, 7)
    return data, next(v for k, v in files.items() if k.endswith('-deidentified.csv'))


def failed(lines):
    return [l for l in lines if l.startswith('FAIL')]


def test_a_correct_copy_passes():
    for p in (SAMPLE, SAMPLE.with_suffix('.xlsx')):
        data, deid = copy_of(p)
        ok, lines = dw.leak_check(p.name, data, deid)
        assert ok, failed(lines)


@pytest.mark.parametrize('column,action,expect', [
    ('Enc#', 'keep', 'identifiers'),
    ('DOS', 'keep', 'date'),
    ('Patient Name', 'keep', 'headers'),
    ('Pt Phone', 'keep', 'phone'),
    ('Member ID', 'keep', 'identifiers'),
    ('Notes', 'keep', 'date'),
    ('Age', 'keep', 'ages'),
])
def test_each_planted_leak_is_caught(column, action, expect, monkeypatch):
    data, deid = copy_of(SAMPLE, {column: action}, broken=True, monkeypatch=monkeypatch)
    ok, lines = dw.leak_check(SAMPLE.name, data, deid)
    assert not ok
    assert any(expect in l for l in failed(lines)), (column, failed(lines))


def test_a_raw_value_pasted_into_a_kept_column_is_caught():
    data, deid = copy_of(SAMPLE)
    rows = list(csv.reader(io.StringIO(deid, newline='')))
    raw_enc = re.search(r'^([0-9]{7}),', SAMPLE.read_text(), re.M).group(1)
    rows[5][rows[0].index('Payer Name')] += ' ' + raw_enc
    buf = io.StringIO()
    csv.writer(buf, lineterminator='\r\n').writerows(rows)
    ok, lines = dw.leak_check(SAMPLE.name, data, buf.getvalue())
    assert not ok and any('reappear' in l for l in failed(lines))


def test_a_dropped_row_is_caught():
    data, deid = copy_of(SAMPLE)
    rows = deid.split('\r\n')
    ok, lines = dw.leak_check(SAMPLE.name, data, '\r\n'.join(rows[:3] + rows[4:]))
    assert not ok and any('rows' in l for l in failed(lines))


# ---------- the watched folder ----------
@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(dw, 'notify', lambda msg: None)
    return dw.folders(tmp_path / 'PHI-Work', tmp_path / 'outbox')


def drop(box, name='SMITH JOHN cpt payment report 11-21-2025 to 11-20-2026.csv', data=None, age=60):
    f = box['inbox'] / name
    f.write_bytes(data if data is not None else SAMPLE.read_bytes())
    t = time.time() - age
    os.utime(f, (t, t))
    os.utime(box['inbox'], (t, t))                      # the inbox has been quiet as long as the file
    return f


def test_nothing_runs_until_armed(box):
    f = drop(box)
    assert dw.run_once(box, seed=3) == []
    assert f.exists() and not any(box['outbox'].iterdir())
    assert 'NOT ARMED' in box['log'].read_text()
    dw.run_once(box, seed=3)                          # launchd runs every minute: no second notice for the same file
    assert box['log'].read_text().count('NOT ARMED') == 1


def test_a_download_in_progress_is_left_alone(box):
    box['gate'].write_text('Readiness Notice sent 2026-11-30\n')
    drop(box, name='report.csv.crdownload')
    f = drop(box, name='report.csv', age=0)
    assert dw.run_once(box, seed=3) == []
    assert f.exists()


def test_a_passing_file_releases_only_the_copy(box):
    box['gate'].write_text('Readiness Notice sent 2026-11-30\n')
    f = drop(box)
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is True and not f.exists()
    out = sorted(p.name for p in box['outbox'].iterdir())
    assert len(out) == 3 and all(n.startswith('deid-') for n in out)
    assert all('-cpt-payment-report-' in n and 'SMITH' not in n.upper() and 'JOHN' not in n.upper() for n in out), out
    keys = list(box['keys'].iterdir())
    assert len(keys) == 1 and keys[0].name.endswith('-visit-code-key.csv') and oct(keys[0].stat().st_mode)[-3:] == '600'
    released = ''.join(p.read_text() for p in box['outbox'].iterdir())
    raw = SAMPLE.read_text()
    for v in set(re.findall(r'^([0-9]{7}),', raw, re.M)) | set(re.findall(r'SAMPLE PATIENT [0-9]+', raw)) | {'SMITH', 'JOHN', '(805) 555'}:
        assert v not in released, v
    report = next(p for p in box['outbox'].iterdir() if p.name.endswith('-leak-check.txt')).read_text()
    assert report.startswith('Leak check: PASSED') and 'Report period: 12.0 months' in report
    assert 'PASS' in box['log'].read_text() and 'SMITH' not in box['log'].read_text()


def test_a_failing_file_releases_nothing(box, monkeypatch):
    box['gate'].write_text('Readiness Notice sent 2026-11-30\n')
    real = di.run
    monkeypatch.setattr(dw.di, 'scrub', no_scrub)
    monkeypatch.setattr(dw.di, 'run', lambda n, d, o=None, s=None, v=None: real(n, d, {'Enc#': 'keep'}, s, v))
    f = drop(box)
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False and not f.exists()
    out = [p.name for p in box['outbox'].iterdir()]
    assert len(out) == 1 and out[0].endswith('-BLOCKED.txt')
    text = (box['outbox'] / out[0]).read_text()
    assert 'BLOCKED' in text and 'identifiers' in text
    assert not any(v in text for v in re.findall(r'^([0-9]{7}),', SAMPLE.read_text(), re.M))
    q = [p for p in box['quarantine'].iterdir()]
    assert len(q) == 1 and any(p.name == f.name for p in q[0].iterdir())
    assert not any(box['keys'].iterdir())


def test_an_unreadable_file_is_blocked_without_quoting_it(box):
    box['gate'].write_text('armed\n')
    drop(box, name='bad.csv', data=b'\x00\x01 nothing like a report 4410037')
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False
    text = next(box['outbox'].iterdir()).read_text()
    assert '4410037' not in text and "couldn't find the row of column headers" in text   # a fixed text, in plain words


def test_two_files_in_one_run_keep_both_keys(box):
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report a.csv')
    drop(box, name='cpt payment report b.csv')
    done = dw.run_once(box, seed=3)
    assert len(done) == 2 and all(ok for ok, _ in done)
    assert len(list(box['keys'].iterdir())) == 2
    assert len([p for p in box['outbox'].iterdir() if p.name.endswith('-deidentified.csv')]) == 2


def test_a_day_first_file_name_does_not_stop_the_run(box):
    box['gate'].write_text('armed\n')
    drop(box, name='report 13-01-2026 to 31-01-2026.csv')
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is True
    report = next(p for p in box['outbox'].iterdir() if p.name.endswith('-leak-check.txt')).read_text()
    assert 'Report period: unknown months' in report


# ---------- leak paths filed December 2, 2026 (issues 16, 18, 21 and 22). Every name and row is made up. ----------
def nextgen_messy():
    """NextGen's exact header, mixed-case payer and provider names, a self-pay row whose payer cell names a made-up
    guarantor, a grand total, and a printed-by footer that names a made-up person under the payer column. Sample data."""
    lines = ['Enc#,Payer Name,DOS,CPT,Billed Amt,Aprv Amt,Alwd Amt,Tran Dt,Pay Amt,Source,Sv It Desc,Unit Price,Fin Class,Enc Referring']
    for n in range(30):
        payer = ['Sample Health of Texas', 'SAMPLE PLAN B', '"SELF PAY, QUELLWRIGHT ZORVIA"', 'Sample Plan Part B'][n % 4]
        lines.append('%d,%s,%02d/%02d/2026,9921%d,225.00,130.10,130.10,%02d/%02d/2026,130.10,ERA,OFFICE O/P EST MOD 30 MIN,'
                     '225.00,%s,%s' % (5500000 + n * 11, payer, n % 12 + 1, n % 27 + 1, n % 5, n % 12 + 1, n % 27 + 2,
                                       'Self Pay' if n % 4 == 2 else 'Commercial', ['"Sample Provider, MD"', 'SAMPLE PROVIDER TWO PA'][n % 2]))
    lines += ['', ',Grand Total,,,6750.00,,,,3903.00,,,,,', ',Printed by SAMPLE USER for TAVISHOLT AMBREL,,,,,,,,,,,,']
    return ('\r\n'.join(lines) + '\r\n').encode()


def test_a_messy_nextgen_report_passes_and_releases_no_name(box):
    box['gate'].write_text('armed\n')
    drop(box, name='QUELLWRIGHT ZORVIA cpt payment report 11-21-2025 to 11-20-2026.csv', data=nextgen_messy())
    (res,) = dw.run_once(box, seed=3)
    released = ''.join(p.read_text() for p in box['outbox'].iterdir())
    assert res[0] is True, released
    assert not re.search('QUELLWRIGHT|ZORVIA|TAVISHOLT|AMBREL|SAMPLE USER', released, re.I)
    assert 'Grand Total' not in released
    copy = next(p for p in box['outbox'].iterdir() if p.name.endswith('-deidentified.csv')).read_text()
    head = copy.splitlines()[0].split(',')
    assert head == ['Enc#', 'Payer Name', 'DOS', 'CPT', 'Billed Amt', 'Aprv Amt', 'Alwd Amt', 'Pay Amt', 'Source', 'Unit Price',
                    'Fin Class', 'Enc Referring', 'Days from DOS to Tran Dt']
    assert 'Sample Health of Texas' in copy and 'Sample Plan Part B' in copy and 'Self pay' in copy and 'Sample Provider, MD' in copy
    report = next(p for p in box['outbox'].iterdir() if p.name.endswith('-leak-check.txt')).read_text()
    assert 'totals and footer lines left out 2' in report


def test_a_name_left_in_a_self_pay_payer_cell_is_caught(monkeypatch):
    data = nextgen_messy()
    monkeypatch.setattr(di, 'self_pay', lambda text, counts, also=(): text)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('self-pay' in l for l in failed(lines)), failed(lines)


def test_a_person_header_beside_a_payer_word_is_caught(monkeypatch):
    data = b'Enc#,Insurance Guarantor,Pay Amt\n' + b''.join(b'%d,SAMPLE GUARANTOR %d,10.00\n' % (100 + n, n) for n in range(25))
    deid = next(v for k, v in di.run('x.csv', data, {'Insurance Guarantor': 'keep'}, 7).items() if k.endswith('-deidentified.csv'))
    monkeypatch.setattr(di, 'scrub', no_scrub)
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('headers' in l for l in failed(lines)), failed(lines)


def test_footer_text_kept_in_the_copy_is_caught(monkeypatch):
    data = nextgen_messy()
    monkeypatch.setattr(di, 'data_row', lambda row, main: sum(1 for c in row if c[0].strip()) > 0)
    monkeypatch.setattr(di, 'anchored', lambda row, codes, dates: True)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    monkeypatch.undo()
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('rows' in l for l in failed(lines)) and any('reappear' in l for l in failed(lines)), failed(lines)


def test_a_file_name_or_sheet_name_in_the_outputs_is_caught(monkeypatch):
    real = di.run

    def leaky(name, data, overrides=None, seed=None, visit_map=None):
        files = real(name, data, overrides, seed, visit_map)
        return {k: v + name if k.endswith('-deid-record.txt') else v for k, v in files.items()}
    monkeypatch.setattr(di, 'run', leaky)
    data = SAMPLE.read_bytes()
    files = di.run('QUELLWRIGHT ZORVIA.csv', data, None, 7)
    ok, lines = dw.leak_check('QUELLWRIGHT ZORVIA.csv', data, next(v for k, v in files.items() if k.endswith('.csv') and 'key' not in k),
                              record=next(v for k, v in files.items() if k.endswith('.txt')), seed=7)
    assert not ok and any('file name' in l for l in failed(lines)), failed(lines)

    sys.path.insert(0, str(ROOT / 'tests'))
    from test_deidentify import _xlsx_with_sheet
    x = _xlsx_with_sheet('QUELLWRIGHT Z')
    monkeypatch.setattr(di, 'run', lambda n, d, o=None, s=None, v=None: {k: t + di.read_xlsx(d)[1] if k.endswith('.txt') else t
                                                                        for k, t in real(n, d, o, s, v).items()})
    files = di.run('report.xlsx', x, None, 7)
    ok, lines = dw.leak_check('report.xlsx', x, next(v for k, v in files.items() if k.endswith('-deidentified.csv')),
                              record=next(v for k, v in files.items() if k.endswith('.txt')), seed=7)
    assert not ok and any('sheet name' in l for l in failed(lines)), failed(lines)


def test_a_clean_xlsx_with_a_named_sheet_passes(box):
    sys.path.insert(0, str(ROOT / 'tests'))
    from test_deidentify import _xlsx_with_sheet
    box['gate'].write_text('armed\n')
    drop(box, name='Zorvia statement.xlsx', data=_xlsx_with_sheet('QUELLWRIGHT Z'))
    (res,) = dw.run_once(box, seed=3)
    released = ''.join(p.read_text() for p in box['outbox'].iterdir())
    assert res[0] is True, released
    assert not re.search('QUELLWRIGHT|ZORVIA', released, re.I)
    assert 'PASS  file name' in released and 'PASS  sheet name' in released


# ---------- round 1 review of the branch ----------
@pytest.mark.parametrize('sheet', ['Charges and Payments', 'Report for Practice', 'Export File', 'All Dates', 'Year End Report'])
def test_a_clean_workbook_with_ordinary_sheet_words_passes(box, sheet):
    sys.path.insert(0, str(ROOT / 'tests'))
    from test_deidentify import _xlsx_with_sheet
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report.xlsx', data=_xlsx_with_sheet(sheet))
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is True, ''.join(p.read_text() for p in box['outbox'].iterdir())


def test_round_one_shapes_pass(box):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as T
    box['gate'].write_text('armed\n')
    drop(box, name='funded cpt payment report.csv', data=T.funded_file()[1])
    drop(box, name='printed cpt payment report.csv', data=T.printed_file()[1])
    rvu = b'Enc#,DOS,Relative Value Units,Stakeholder Count,Pay Amt\n' + b''.join(
        b'%d,01/%02d/2026,1.5,2,10.00\n' % (100 + n, n + 1) for n in range(25))
    drop(box, name='rvu cpt payment report.csv', data=rvu)
    name, data = T.nextgen_file()
    drop(box, name='prepared cpt payment report.csv',
         data=data.replace(b'\r\n\r\n', b'\r\n,Prepared for TAVISHOLT AMBREL,,,6750.00,,,,3903.00,,,,,\r\n', 1))
    done = dw.run_once(box, seed=3)
    released = ''.join(p.read_text() for p in box['outbox'].iterdir())
    assert len(done) == 4 and all(ok for ok, _ in done), released
    assert 'TAVISHOLT' not in released and 'raw 40, totals and footer lines left out 0, output 40' in released


# ---------- round 2 review of the branch ----------
def test_grouped_reports_and_spouse_headers(box, monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as T
    box['gate'].write_text('armed\n')
    drop(box, name='grouped cpt payment report.csv', data=T.grouped_file()[1])
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is True, ''.join(p.read_text() for p in box['outbox'].iterdir())
    data = b'Enc#,Insurance Spouse,Pay Amt\n' + b''.join(b'%d,SAMPLE SPOUSE %d,10.00\n' % (100 + n, n) for n in range(25))
    deid = next(v for k, v in di.run('x.csv', data, {'Insurance Spouse': 'keep'}, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('headers' in l for l in failed(lines)), failed(lines)


def test_a_left_out_line_that_looks_like_data_blocks_the_run(monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as T
    name, data = T.nextgen_file()
    data = data.replace(b'\r\n\r\n', b'\r\n5599999,,12/01/2025,,,,,,130.10,ERA,,,,\r\n', 1)    # a sparse payment line
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check(name, data, deid)
    assert not ok and any('left out' in l for l in failed(lines)), lines


# ---------- round 3 review: real lines left out as footers stop the run ----------
def _blocked(data, name='x.csv'):
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check(name, data, deid)
    return not ok and any('left out' in l for l in failed(lines))


def test_a_real_line_with_no_visit_number_blocks_the_run():
    rows = ['%s,%s,99213,1,40.00,30.00' % ('SELF PAY' if n in (5, 20) else 'SAMPLE PLAN A', '' if n in (5, 20) else str(70000 + n))
            for n in range(40)]
    assert _blocked(('Payer Name,Payer ID,CPT,Units,Billed Amt,Paid Amt\n' + '\n'.join(rows) + '\n').encode())


def test_a_sparse_second_payment_line_blocks_the_run():
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as T
    name, data = T.nextgen_file()
    data = data.replace(b'\r\n\r\n', b'\r\n' + b''.join(b',,,,,,,%02d/15/2026,20.00,ERA,,,,\r\n' % (n + 1) for n in range(10)), 1)
    assert _blocked(data, name)


def test_a_narrow_footer_that_fills_half_the_columns_blocks_the_run():
    lines = ['Enc#,Payer Name,Pay Amt,Fin Class'] + ['%d,SAMPLE PLAN A,30.00,Commercial' % (9800 + n) for n in range(12)]
    lines.append(',Prepared for TAVISHOLT AMBREL,300.00,')
    assert _blocked(('\n'.join(lines) + '\n').encode())


# ---------- names across the whole copy, street addresses and the restore key ----------
def test_a_name_from_any_row_anywhere_in_the_copy_is_caught(monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as T
    name, data = T.across_file()
    monkeypatch.setattr(di, 'scrub', no_scrub)
    monkeypatch.setattr(di, 'full_names', lambda text, pairs, counts: text, raising=False)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check(name, data, deid)
    assert not ok and any('full name' in l for l in failed(lines)), failed(lines)


def test_a_street_address_in_the_copy_is_caught(monkeypatch):
    data = b'Enc#,Payer Name,DOS,Pay Amt\n' + b''.join(b'%d,SAMPLE PLAN A 1234 Elm Street,01/%02d/2026,10.00\n' % (100 + n, n + 1)
                                                       for n in range(25))
    monkeypatch.setattr(di, 'scrub', no_scrub)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('street address' in l for l in failed(lines)), failed(lines)


def test_the_restore_key_never_reaches_the_outbox(box, monkeypatch):
    box['gate'].write_text('armed\n')
    drop(box, name='a cpt payment report.csv')
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is True
    key = next(box['keys'].iterdir()).read_text()
    pairs = [l.split(',') for l in key.splitlines()[1:]]
    assert pairs and all(len(p) == 3 for p in pairs)
    for p in box['outbox'].iterdir():
        assert 'key' not in p.name, p.name
        text = p.read_text()
        assert 'original value' not in text and not any(orig in text for _, orig, _ in pairs if len(orig) >= 5), p.name
    monkeypatch.setattr(dw.di, 'scrub', no_scrub)
    real = di.run
    monkeypatch.setattr(dw.di, 'run', lambda n, d, o=None, s=None, v=None: real(n, d, {'Enc#': 'keep'}, s, v))
    drop(box, name='b cpt payment report.csv')
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False
    assert not any('key' in p.name for p in box['outbox'].iterdir())
    for p in box['outbox'].iterdir():
        text = p.read_text()
        assert 'original value' not in text and not any(orig in text for _, orig, _ in pairs if len(orig) >= 5), p.name
    assert len(list(box['keys'].iterdir())) == 1, 'a blocked run puts no key in keys-for-practice either'


# ---------- round 1 review of the follow-up ----------
def test_split_name_columns_are_checked_across_the_copy(monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as T
    name, data = T.split_file()
    monkeypatch.setattr(di, 'scrub', no_scrub)
    monkeypatch.setattr(di, 'full_names', lambda text, pairs, counts: text)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check(name, data, deid)
    assert not ok and any('full name' in l for l in failed(lines)), failed(lines)


@pytest.mark.parametrize('rows', [
    'Enc#,Patient City,Location,DOS,Pay Amt\n' + ''.join('%d,Sample Springs,Sample Springs Clinic,01/%02d/2026,10.00\n' % (100 + n, n + 1) for n in range(24)),
    'Enc#,Patient Type,Visit Type,DOS,Pay Amt\n' + ''.join('%d,New Patient,New Patient Visit,01/%02d/2026,10.00\n' % (100 + n, n + 1) for n in range(24)),
    'Enc#,Procedure,DOS,Pay Amt\n' + ''.join('%d,76497 - UNLISTED CT PROCEDURE,01/%02d/2026,10.00\n' % (100 + n, n + 1) for n in range(24)),
    'Enc#,Payer Name,DOS,Pay Amt\n' + ''.join('%d,SAMPLE PLAN A PO BOX 14079,01/%02d/2026,10.00\n' % (100 + n, n + 1) for n in range(24))])
def test_clean_copies_pass_the_new_checks(rows):
    data = rows.encode()
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert ok, failed(lines)


def test_replacement_tokens_never_count_as_a_raw_value():
    data = ('Enc#,Notes,Payer Name,DOS,Pay Amt\n' + ''.join(
        '%d,new address and phone and email,SAMPLE PLAN A see 1234 Elm Street,01/%02d/2026,10.00\n' % (100 + n, n + 1)
        for n in range(24))).encode()
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert ok, failed(lines)


# ---------- round 2 review of the follow-up ----------
@pytest.mark.parametrize('heads', [('first_name', 'last_name'), ('PatientFirstName', 'PatientLastName'), ('FName', 'LName'),
                                   ('Pt First', 'Pt Last'), ('First', 'Last'), ('Member Name',), ('patient_name',), ('PatientName',),
                                   ('Pat Name',), ('Client Name',), ('Given Name', 'Surname')])
def test_columns_of_names_under_any_header_feed_the_whole_copy_check(heads, monkeypatch):
    vals = ['Zorvia', 'Quellwright'] if len(heads) == 2 else ['"Quellwright, Zorvia"']
    data = ('Enc#,%s,Payer Name,DOS,Pay Amt\n' % ','.join(heads) + ''.join(
        '%d,%s,QUELLWRIGHT ZORVIA,01/%02d/2026,10.00\n' % (100 + n, ','.join(vals), n + 1) for n in range(6))).encode()
    monkeypatch.setattr(di, 'full_names', lambda text, pairs, counts: text)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('full name' in l for l in failed(lines)), failed(lines)


@pytest.mark.parametrize('val,cell', [('"Das, Zorvia"', 'ZORVIA DAS'), ('"Le, Van"', 'VAN LE')])
def test_names_with_joining_words_are_checked_across_the_copy(val, cell, monkeypatch):
    data = ('Enc#,Patient Name,Payer Name,DOS,Pay Amt\n' + ''.join(
        '%d,%s,%s,01/%02d/2026,10.00\n' % (100 + n, val, cell, n + 1) for n in range(6))).encode()
    monkeypatch.setattr(di, 'full_names', lambda text, pairs, counts: text)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('full name' in l for l in failed(lines)), failed(lines)


@pytest.mark.parametrize('head,val,payer', [('Patient Name', '"De La Zorvia, Quenna"', 'Clinica De La Sample'),
                                            ('Employer Name', 'State of Texas', 'Sample Health of Texas'),
                                            ('Patient Name', '"Cross, Zorvia"', 'SAMPLE BLUE CROSS PLAN')])
def test_joining_words_and_single_words_pass_the_whole_copy_check(head, val, payer):
    data = ('Enc#,%s,Payer Name,DOS,Pay Amt\n' % head + ''.join(
        '%d,%s,%s,01/%02d/2026,10.00\n' % (100 + n, val, payer, n + 1) for n in range(6))).encode()
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert ok and payer in deid, failed(lines)


# ---------- joining words count only at the end of a name part ----------
def _watch(patient, cell, monkeypatch, rule_off):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as T
    data = T.joining_file(patient, cell)
    if rule_off:
        monkeypatch.setattr(di, 'full_names', lambda text, pairs, counts: text)
    deid = next(v for k, v in di.run('j.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    return dw.leak_check('j.csv', data, deid)


@pytest.mark.parametrize('patient,cell', [
    ('"Das, Zorvia"', 'ZORVIA DAS'), ('"Le, Van"', 'VAN LE'), ('"Le, Zorvia"', 'LE ZORVIA'), ('"De, Zorvia"', 'Dr. Zorvia De'),
    ('"De La Zorvia, Quenna"', 'QUENNA DE LA ZORVIA'), ('"Das, Zorvia"', 'Sample Das Clinic of Zorvia')])
def test_joining_word_names_block_with_the_name_rule_off(patient, cell, monkeypatch):
    ok, lines = _watch(patient, cell, monkeypatch, True)
    assert not ok and any('full name' in l for l in failed(lines)), failed(lines)


@pytest.mark.parametrize('patient,cell', [
    ('"De La Zorvia, Quenna"', 'Hospital Santa Quenna de la Sample'), ('"De La Zorvia, Quenna"', 'Santa Zorvia Clinica Popular de Salud'),
    ('Zorvia and Ambrel Tavisholt', 'TAVISHOLT AND SAMPLE ORTHOPEDICS'), ('"De La Zorvia, Quenna"', 'Clinica De La Sample'),
    ('"Van Quellwright, Zorvia"', 'Sample Van Lines Clinic'), ('"Das, Zorvia"', 'Clinica Zorvia de Salud'),
    ('"De La Zorvia, Quenna"', 'Sample Health of Texas'), ('"Cross, Zorvia"', 'SAMPLE BLUE CROSS PLAN')])
def test_joining_words_leading_into_a_word_pass_the_watcher(patient, cell, monkeypatch):
    ok, lines = _watch(patient, cell, monkeypatch, False)
    assert ok, failed(lines)


# ---------- the fallback for names with too few counted words ----------
@pytest.mark.parametrize('patient,cell', [
    ('Van Zorvia', 'VAN ZORVIA'), ('Van Zorvia', 'Dr. Van Zorvia'), ('Van Zorvia', 'ZORVIA, VAN'), ('Das Zorvia', 'DAS ZORVIA'),
    ('Das Zorvia', 'ZORVIA DAS'), ('Le Zorvia', 'LE ZORVIA'), ('Del Zorvia', 'DEL ZORVIA'), ('Von Zorvia', 'VON ZORVIA'),
    ('Le Van Zorvia', 'LE VAN ZORVIA'), ('Das Zorvia', 'Sample Das Clinic of Zorvia'), ('"Das, Zorvia"', 'Sample Das Clinic of Zorvia')])
def test_fallback_names_block_with_the_name_rule_off(patient, cell, monkeypatch):
    ok, lines = _watch(patient, cell, monkeypatch, True)
    assert not ok and any('full name' in l for l in failed(lines)), failed(lines)


@pytest.mark.parametrize('patient,cell', [('"Van Quellwright, Zorvia"', 'Sample Van Lines Clinic'), ('Le Van Zorvia', 'VAN LE TRUCKING')])
def test_fallback_keeps_two_joining_words_apart(patient, cell, monkeypatch):
    ok, lines = _watch(patient, cell, monkeypatch, False)
    assert ok, failed(lines)


def denial_rows():
    lines = ['Enc#,DOS,Payer Name,CPT,Billed Amt,Rsn Cds/Remarks,Still open?']
    for n in range(25):
        lines.append('%d,03/%02d/2026,SAMPLE PLAN A,99214,165.00,"CO-16 N290 per Zorvia",%s' % (8700 + n, n % 28 + 1, 'YN'[n % 2]))
    return ('\n'.join(lines) + '\n').encode()


def test_a_reason_code_report_passes_with_codes_and_flags_kept():
    data = denial_rows()
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert ok, failed(lines)
    assert 'Rsn Cds/Remarks' in deid and 'Still open?' in deid and 'Zorvia' not in deid



def status_rows():
    lines = ['Enc#,DOS,Payer Name,CPT,Billed Amt,Rsn Cds/Remarks,Rsn Cds/Remarks Desc,Still open?']
    for n in range(25):
        lines.append('%d,03/%02d/2026,SAMPLE PLAN A,99214,165.00,CO-16,"Open balance, called Zorvia Quellwright",%s'
                     % (8700 + n, n % 28 + 1, ['Open Balance', 'Not in Ins Aging'][n % 2]))
    return ('\n'.join(lines) + '\n').encode()


def test_a_status_word_column_passes_the_leak_check_and_the_note_beside_it_goes():
    data = status_rows()
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert ok, failed(lines)
    assert 'Not in Ins Aging' in deid and 'Open Balance' in deid
    assert 'Zorvia' not in deid and 'Quellwright' not in deid and 'called' not in deid


def test_a_word_left_in_a_reason_code_column_is_caught(monkeypatch):
    data = denial_rows()
    monkeypatch.setattr(di, 'codes_only', lambda text, counts: text)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('codes only' in l for l in failed(lines)), failed(lines)


# No header row: the first patient line must never be quoted as column headers. Made-up rows only.
def headerless_rows():
    rows = ['"Samplemer%s, Quenna",A%05d,03/%02d/2026,Office visit,SAMPLE PLAN A,Paid' % ('xyzw'[n % 4], 80000 + n, n + 1)
            for n in range(20)]
    return ('\n'.join(rows) + '\n').encode()


def test_a_file_with_no_header_row_releases_nothing_and_quotes_no_cell(box):
    box['gate'].write_text('armed\n')
    f = drop(box, name='cpt payment report.csv', data=headerless_rows())
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False and not f.exists()
    out = [p.name for p in box['outbox'].iterdir()]
    assert len(out) == 1 and out[0].endswith('-BLOCKED.txt')
    text = (box['outbox'] / out[0]).read_text()
    assert 'header' in text and not re.search(r'Samplemer|Quenna|A800|03/', text)
    assert not any(box['keys'].iterdir())


def test_the_leak_check_catches_a_data_line_as_headers_on_its_own(monkeypatch):
    monkeypatch.setattr(di, 'data_like', lambda rows, h: False)       # the de-identifier's own test switched off
    data = headerless_rows()
    f = di.run('x.csv', data, None, 7)
    ok, lines = dw.leak_check('x.csv', data, next(v for k, v in f.items() if k.endswith('-deidentified.csv')),
                              next(v for k, v in f.items() if k.endswith('-deid-record.txt')), 7)
    assert not ok and len(lines) == 1 and 'headers' in lines[0]
    assert not re.search(r'Samplemer|Quenna|A800|03/|office|sample', '\n'.join(lines), re.I)


def test_header_faults_takes_short_rows():
    rh = ['Enc#', 'Payer Name', 'Pay Amt']
    every = [[('5100', None)], [('5101', None), ('SAMPLE PLAN A', None), ('82.00', None)]]
    assert dw.header_faults(rh, every) == 0
    assert dw.header_faults(['Office visit', 'Paid'], [[('Office visit', None)]]) == 2


# Files dropped together share visit codes, so a denial report can be matched to a payment report visit by visit.
def visit_file(encs, payer='SAMPLE PLAN A', head='Enc#'):
    lines = ['%s,DOS,Payer Name,CPT,Pay Amt' % head]
    for n, e in enumerate(encs):
        lines.append('%d,03/%02d/2026,%s,99214,%s' % (e, n % 28 + 1, payer, '82.00' if n % 3 else '0.00'))
    return ('\n'.join(lines) + '\n').encode()


def codes_by_visit(box):
    """{raw visit number: code} from each key the run wrote, by file label."""
    out = {}
    for k in box['keys'].iterdir():
        rows = list(csv.reader(io.StringIO(k.read_text())))[1:]
        out[k.name] = {r[1]: r[2] for r in rows if r[0] in ('Enc#', 'Enc #')}
    return out


def test_files_dropped_together_share_visit_codes(box):
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report.csv', data=visit_file(range(5000, 5030)))
    drop(box, name='denial report.csv', data=visit_file(list(range(5020, 5040)) + [5005], 'SAMPLE PLAN B', 'Enc #'))
    done = dw.run_once(box, seed=None)
    assert len(done) == 2 and all(ok for ok, _ in done), [l for _, ls in done for l in ls if l.startswith('FAIL')]
    a, b = sorted(codes_by_visit(box).values(), key=len, reverse=True)
    shared = set(a) & set(b)
    assert shared == {str(e) for e in list(range(5020, 5030)) + [5005]}
    assert all(a[v] == b[v] for v in shared)                          # one visit, one code, in both copies
    assert len(set(a.values()) | set(b.values())) == len(set(a) | set(b))   # two visits never share a code
    copies = [p.read_text() for p in box['outbox'].iterdir() if p.name.endswith('-deidentified.csv')]
    assert all(a[v] in copies[0] and a[v] in copies[1] for v in shared)
    assert not any(str(e) in c for c in copies for e in range(5000, 5040))
    for p in box['outbox'].iterdir():
        if p.name.endswith('-leak-check.txt'):
            assert 'Visit codes: shared with 1 other file(s)' in p.read_text()
        if p.name.endswith('-deid-record.txt'):
            assert 'shared with the other files scrubbed in the same run' in p.read_text()


def test_shared_codes_are_random_not_made_from_the_visit_numbers():
    vals = [str(v) for v in range(5000, 5100)]
    one, two = di.shared_visit_map(vals, 1), di.shared_visit_map(vals, 2)
    assert one != two and sorted(one.values()) == sorted(two.values())
    assert [one[v] for v in vals] != sorted(one.values())               # not in the visits' own order


def test_a_file_alone_or_with_another_visit_header_keeps_its_own_codes(box):
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report.csv', data=visit_file(range(5000, 5030)))
    drop(box, name='claims report.csv', data=visit_file(range(5000, 5030), head='Claim ID'))
    done = dw.run_once(box, seed=None)
    assert len(done) == 2 and all(ok for ok, _ in done)
    for p in box['outbox'].iterdir():
        if p.name.endswith('-leak-check.txt'):
            assert 'Visit codes: this file only' in p.read_text()


def _header_case_files():
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    return td


sys.path.insert(0, str(ROOT / 'tests'))
from test_deidentify import DATE_SHAPES, HIDDEN, HIDDEN_BETWEEN, NO_HEADER_CASES, TRUE_HEADS  # noqa: E402


@pytest.mark.parametrize('case', [c for c in NO_HEADER_CASES if c != 'under a title line'])
def test_the_leak_check_alone_stops_each_headerless_shape(case, monkeypatch):
    td = _header_case_files()
    monkeypatch.setattr(di, 'data_like', lambda rows, h: False)       # the de-identifier's own test switched off
    data = td.no_header_file(case)
    f = di.run('x.csv', data, None, 7)
    ok, lines = dw.leak_check('x.csv', data, next(v for k, v in f.items() if k.endswith('-deidentified.csv')),
                              next(v for k, v in f.items() if k.endswith('-deid-record.txt')), 7)
    assert not ok and len(lines) == 1 and 'headers' in lines[0], lines
    assert not re.search(r'Quorvel|Samplemer|Quenna|Priya|Price', lines[0])


@pytest.mark.parametrize('case', list(TRUE_HEADS))
def test_the_leak_check_passes_true_header_rows(case):
    head = TRUE_HEADS[case]
    width = len(next(csv.reader([head])))
    lines = [head]
    for n in range(12):
        if n == 6:
            lines.append(head)                                        # the header printed again on page two
        lines.append('%d,03/%02d/2026,SAMPLE PATIENT %02d,99214,SAMPLE PLAN A,82.00' % (5100 + n, n + 1, n) + ',' * (width - 6))
    data = ('\n'.join(lines) + '\n').encode()
    f = di.run('x.csv', data, None, 7)
    rh, every = dw.raw_table('x.csv', data)
    assert dw.header_faults(rh, every) == 0, case


@pytest.mark.parametrize('age', ['94F', 'F94'])
def test_an_age_left_in_a_reason_code_column_is_caught(age, monkeypatch):
    lines = ['Enc#,DOS,Payer Name,CPT,Billed Amt,Rsn Cds/Remarks']
    for n in range(25):
        lines.append('%d,03/%02d/2026,SAMPLE PLAN A,99214,165.00,CO-45 pt %s' % (8700 + n, n % 28 + 1, age))
    data = ('\n'.join(lines) + '\n').encode()
    monkeypatch.setattr(di, 'CODE_TOKEN', re.compile(r'^(?:(?:CO|PR|OA|PI|CR)(?:[-: ]?[A-Z]{0,2}[0-9]{1,3}[A-Z]?)?|'
                                                     r'[A-Z]{0,2}[0-9]{1,3}[A-Z]?)$'))   # the old shape, which kept both
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert age in deid
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('codes only' in l for l in failed(lines)), failed(lines)


def test_files_led_by_a_patient_number_are_not_linked(box):
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report.csv', data=visit_file(range(5000, 5030), head='MRN'))
    drop(box, name='denial report.csv', data=visit_file(range(5020, 5040), 'SAMPLE PLAN B', head='MRN'))
    done = dw.run_once(box, seed=None)
    assert len(done) == 2 and all(ok for ok, _ in done)
    for p in box['outbox'].iterdir():
        if p.name.endswith('-leak-check.txt'):
            assert 'Visit codes: this file only' in p.read_text()


def test_files_still_landing_wait_so_they_run_together(box):
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report.csv', data=visit_file(range(5000, 5030)))
    second = box['inbox'] / 'denial report.csv'
    second.write_bytes(visit_file(range(5020, 5040), 'SAMPLE PLAN B'))   # just moved in: the inbox changed now
    t = time.time() - 60
    os.utime(second, (t, t))                                          # a move keeps the download's own time
    assert dw.run_once(box, seed=None) == [] and second.exists()
    os.utime(box['inbox'], (t, t))
    done = dw.run_once(box, seed=None)
    assert len(done) == 2 and all(ok for ok, _ in done)
    for p in box['outbox'].iterdir():
        if p.name.endswith('-leak-check.txt'):
            assert 'Visit codes: shared with 1 other file(s)' in p.read_text()


def test_the_installer_self_test_passes(tmp_path):
    """The --test steps of tools/install-deid-watch.sh, run as written (without launchd), release the sample copy."""
    script = (ROOT / 'tools' / 'install-deid-watch.sh').read_text()
    block = re.search(r'if \[ "\$\{1:-\}" = "--test" \]; then\n(.*?)\nfi\n', script, re.S).group(1)
    env = dict(os.environ, APP=str(ROOT), SRC=str(ROOT), PY=sys.executable, TMPDIR=str(tmp_path))
    r = subprocess.run(['bash', '-euo', 'pipefail', '-c', block], env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'Leak check: PASSED' in r.stdout and '-deidentified.csv' in r.stdout


# ---------- more shapes the leak check catches on its own ----------
def _no_inline(monkeypatch, what):
    """The de-identifier with one of its in-text rules switched off, so the raw value really lands in the copy."""
    monkeypatch.setattr(di, 'INLINE', tuple(p for p in di.INLINE if p[2] != what))


def _payer_rows(cell):
    lines = ['Enc#,DOS,Payer Name,CPT,Billed Amt,Pay Amt']
    for n in range(25):
        lines.append('%d,03/%02d/2026,"%s",99214,165.00,82.00' % (8800 + n, n % 28 + 1, cell if n == 3 else 'SAMPLE PLAN A'))
    return ('\n'.join(lines) + '\n').encode()


@pytest.mark.parametrize('cell', ['SAMPLE PLAN A SMP1234567', 'SAMPLE PLAN A 1234567B'])
def test_a_long_number_beside_letters_in_a_payer_column_is_caught(cell, monkeypatch):
    _no_inline(monkeypatch, 'long numbers')
    data = _payer_rows(cell)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert '1234567' in deid
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('6 or more digits' in l and 'Payer Name' in l for l in failed(lines)), failed(lines)


@pytest.mark.parametrize('shape', DATE_SHAPES)
def test_a_date_in_more_shapes_is_caught(shape, monkeypatch):
    _no_inline(monkeypatch, 'dates')
    _no_inline(monkeypatch, 'long numbers')                        # or 20260314 and Mar142026 lose their digits anyway
    data = _payer_rows('SAMPLE PLAN A ' + shape)
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert 'SAMPLE PLAN A ' + shape in deid
    ok, lines = dw.leak_check('x.csv', data, deid)
    assert not ok and any('date' in l for l in failed(lines)), failed(lines)


def test_a_left_out_line_with_an_amount_under_a_run_together_header_stops_the_run():
    """PAIDAMT is one word, not an amount word, but the check on lines left out still reads it as an amount column."""
    lines = ['Enc#,Patient Name,Payer Name,Fin Class,PAIDAMT,DOS,CPT,Mod,Status,Prov Name'] + [
        '%d,"QUORVEL, PRIYA",SAMPLE PLAN A,Commercial,82.00,03/%02d/2026,99214,25,Paid,Samplemer Quenna' % (4410000 + n, n + 1)
        for n in range(20)] + ['4419999,,,,77.00,02/02/2026,,,,']
    data = ('\n'.join(lines) + '\n').encode()
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert '4419999' not in deid and '77.00' not in deid             # the scrub leaves the short line out
    ok, out = dw.leak_check('x.csv', data, deid)
    assert not ok and any(l.startswith('FAIL (1)  left out:') for l in out), failed(out)


def test_payer_account_and_discharge_columns_are_not_amount_columns():
    assert not any(dw.amount_header(h) for h in ('Payer Name', 'Account', 'Discharge Date', 'Global Period'))
    assert all(dw.amount_header(h) for h in ('Pay Amt', 'Unit Price', 'PaidAmount', 'paid_amount', 'Ded Amt', 'Days to Pay'))


def test_a_header_printed_again_passes_and_is_counted():
    lines = ['Enc#,DOS,Payer Name,CPT,Billed Amt,Pay Amt']
    for n in range(12):
        if n == 6:
            lines.append(lines[0])                                    # the header printed again on page two
        lines.append('%d,03/%02d/2026,SAMPLE PLAN A,99214,165.00,82.00' % (8900 + n, n + 1))
    data = ('\n'.join(lines) + '\n').encode()
    f = di.run('x.csv', data, None, 7)
    deid = next(v for k, v in f.items() if k.endswith('-deidentified.csv'))
    ok, out = dw.leak_check('x.csv', data, deid)
    assert ok, failed(out)
    assert any(l.startswith('PASS  rows:') and 'copies of the header row left out 1' in l for l in out), out


def test_a_csv_line_with_more_cells_than_its_header_is_caught(monkeypatch):
    monkeypatch.setattr(di, 'wide_row', lambda rows, h: None)        # the de-identifier's own stop switched off
    lines = ['Enc#,Patient Name,DOS,Payer Name,CPT,Pay Amt']
    for n in range(12):
        who = 'Quorvel, Priya' if n == 4 else '"Samplemer, Quenna"'
        lines.append('%d,%s,03/%02d/2026,SAMPLE PLAN A,99214,82.00' % (9000 + n, who, n + 1))
    data = ('\n'.join(lines) + '\n').encode()
    deid = next(v for k, v in di.run('x.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, out = dw.leak_check('x.csv', data, deid)
    assert not ok and any('more cells than its header row' in l for l in failed(out)), failed(out)
    assert not any('Quorvel' in l or 'Priya' in l for l in out)


@pytest.mark.parametrize('kind,label', [('damaged', 'file'), ('wide', 'file'), ('headerless', 'headers')])
def test_a_file_that_stops_is_blocked_with_a_fixed_message(box, kind, label):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    if kind == 'damaged':
        name, data = 'report.xlsx', td.damaged_xlsx('a name where a string number belongs')
    elif kind == 'wide':
        name, data = td.wide_file()
    else:
        name, data = 'report.csv', td.no_header_file('one word that names a column in six cells')
    box['gate'].write_text('armed\n')
    drop(box, name=name, data=data)
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False
    text = next(box['outbox'].iterdir()).read_text()
    want = {'damaged': di.UNREADABLE, 'wide': di.EXTRA_CELLS % 4, 'headerless': di.NO_HEADER}[kind]
    assert 'FAIL  %s: %s' % (label, want) in text
    assert not re.search('Quorvel|Priya|Samplemer|Quenna', text + box['log'].read_text())


def test_the_sheet_name_check_renames_every_sheet():
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    name, data = td.hidden_first_xlsx()
    import zipfile
    wb = zipfile.ZipFile(io.BytesIO(dw.neutral_sheet(data))).read('xl/workbook.xml')
    assert re.findall(rb'<sheet name="([^"]*)"', wb) == [b'Sheet1', b'Sheet2']
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    rec = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deid-record.txt'))
    ok, out = dw.leak_check(name, data, deid, rec, 7)
    assert ok and 'PASS  sheet name: the copy and the record are the same whatever the sheets are called' in out, failed(out)


# A character in front of a name doesn't split it, so the scrub hides that one even with its cleaning off.
@pytest.mark.parametrize('cell', [c for c in HIDDEN if c.startswith('Pri')])
def test_a_name_with_a_hidden_character_is_caught_by_the_leak_check_alone(cell, monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    monkeypatch.setattr(di, 'clean', lambda v: v)                  # the de-identifier's own cleaning switched off
    name, data = td.hidden_file(cell)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert cell in deid
    ok, out = dw.leak_check(name, data, deid)
    assert not ok and any('full name' in l for l in failed(out)), failed(out)
    assert not any('Quorvel' in l or 'Priya' in l for l in out)


# Between two words, a character that shows nothing would run them together once taken out, so the leak check reads
# each such character both ways, taken out and as a space, and fails on either.
@pytest.mark.parametrize('cell', HIDDEN_BETWEEN)
def test_a_name_parted_by_a_hidden_character_is_caught_by_the_leak_check_alone(cell, monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    monkeypatch.setattr(di, 'clean', lambda v: v)                  # the de-identifier's own cleaning switched off
    name, data = td.hidden_between_file(cell)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert cell in deid
    ok, out = dw.leak_check(name, data, deid)
    assert not ok and any('full name' in l for l in failed(out)), failed(out)
    assert not any('Quorvel' in l or 'Priya' in l for l in out)


@pytest.mark.parametrize('cell', HIDDEN_BETWEEN)
def test_a_name_the_scrub_ran_together_is_caught_by_the_leak_check_alone(cell, monkeypatch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    monkeypatch.setattr(di, 'hidden_breaks', lambda v: ())        # the de-identifier reads each cell one way only
    name, data = td.hidden_between_file(cell)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert 'PriyaQuorvel' in deid
    ok, out = dw.leak_check(name, data, deid)
    assert not ok and any('full name' in l for l in failed(out)), failed(out)


# A name cell with characters that show nothing both inside a word and between two words reads neither all joined
# nor all parted; the leak check also cuts it at them in every way. Made up.
CUT_NAMES = ['"De La\u00adZo\u00adrvia, Amara"', '"De La\u200bZo\u2060r\u00advia, Am\u200bara"', '"Amara Zor\u00advia\u200bDe La"']


def cut_name_file(cell):
    lines = ['Enc#,Patient Name,DOS,Payer Name,CPT,Pay Amt']
    for n in range(12):
        lines.append('%d,%s,03/%02d/2026,%s,99214,82.00' % (9000 + n, cell, n + 1, 'SAMPLE PLAN A AMARA ZORVIA' if n % 2 else 'SAMPLE PLAN A'))
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


@pytest.mark.parametrize('cell', CUT_NAMES)
def test_a_name_cut_inside_and_between_its_words_is_caught_by_the_leak_check_alone(cell, monkeypatch):
    monkeypatch.setattr(di, 'full_names', lambda text, pairs, counts: text)
    name, data = cut_name_file(cell)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert 'AMARA ZORVIA' in deid
    ok, out = dw.leak_check(name, data, deid)
    assert not ok and any('full name' in l for l in failed(out)), failed(out)
    assert not any(w in ' '.join(out).lower() for w in ('amara', 'zorvia'))


@pytest.mark.parametrize('cell', CUT_NAMES)
def test_a_name_cut_inside_and_between_its_words_passes_once_hidden(cell):
    name, data = cut_name_file(cell)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert 'ZORVIA' not in deid and 'SAMPLE PLAN A [name] [name]' in deid
    ok, out = dw.leak_check(name, data, deid)
    assert ok, failed(out)


@pytest.mark.parametrize('cell', HIDDEN_BETWEEN)
@pytest.mark.parametrize('keep', [False, True])
def test_a_name_parted_by_a_hidden_character_passes_once_hidden(cell, keep):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    name, data = td.hidden_between_file(cell)
    deid = next(v for k, v in di.run(name, data, {'Remark': 'keep'} if keep else None, 7).items()
                if k.endswith('-deidentified.csv'))
    ok, out = dw.leak_check(name, data, deid)
    assert ok, failed(out)


@pytest.mark.parametrize('ch', ['\ue000', '\U000f0001', '\u0378'])
def test_a_name_parted_by_a_private_use_or_unassigned_character_stops_the_run(ch):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    name, data = td.hidden_between_file('Priya%sQuorvel' % ch)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, out = dw.leak_check(name, data, deid)
    assert not ok and any('full name' in l for l in failed(out)), failed(out)


def test_a_windows_csv_passes_with_every_name_hidden(box):
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report.csv', data=td.windows_file()[1])
    (res,) = dw.run_once(box, seed=3)
    assert res[0], failed(res[1])
    copy = next(p for p in box['outbox'].iterdir() if p.name.endswith('-deidentified.csv')).read_text()
    assert '\u2122' in copy and not re.search('(?i)quorvel|priya|quenna|zorvia', copy)


def test_a_code_beside_a_month_word_passes_the_leak_check():
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    name, data = td.month_codes_file()
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert 'OCT 92134' in deid and 'JUNE 3000 HMO' in deid and '99213 MAY BE BILLED' in deid
    ok, out = dw.leak_check(name, data, deid)
    assert ok, failed(out)


def test_a_resaved_excel_file_links_with_the_export_it_came_from(box):
    """One visit read as 4410037 from the export and as 4410037.0 from a copy another program saved gets one code."""
    sys.path.insert(0, str(ROOT / 'tests'))
    import test_deidentify as td
    box['gate'].write_text('armed\n')
    drop(box, name='cpt payment report.csv', data=SAMPLE.read_bytes())
    drop(box, name='cpt payment report again.xlsx', data=td.resaved_xlsx()[1])
    done = dw.run_once(box, seed=None)
    assert len(done) == 2 and all(ok for ok, _ in done), [l for _, ls in done for l in ls if l.startswith('FAIL')]
    a, b = codes_by_visit(box).values()
    assert a == b and len(a) == 30                                   # every visit, one code, in both keys
    copies = [p.read_text() for p in box['outbox'].iterdir() if p.name.endswith('-deidentified.csv')]
    assert all('99214.0' not in c and '99214' in c for c in copies)


# A character that shows nothing beside a date or a number in a kept cell (7<zero-width space>03/14/1962), inside and
# beside one, or running a number into an amount (5125550134<zero-width space>.50): with the de-identifier not
# noticing the character, the leak check reads the raw cell both ways and finds what is left in the copy. Made up.
BESIDE = [('Payer Name', 'SAMPLE PLAN A 7\u200b03/14/1962'), ('Payer Name', 'SAMPLE PLAN A DOB\u200bMAR 14 1962'),
          ('Payer Name', 'SAMPLE PLAN A ID 9\u200b123-45-6789'), ('Payer Name', 'SAMPLE PLAN A PH 7\u200b512-555-0134'),
          ('Payer Name', 'SAMPLE PLAN A 7\u200b03/1\u00ad4/1962'),
          # a whole cell that reads as an amount only with the character taken out, in a payer and an amount column
          ('Payer Name', '5125550134\u200b.50'), ('Payer Name', '123456789\u200b0.00'),
          ('Pay Amt', '2048193\u200b82.00')]


def beside_file(column, cell):
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt'] + ['%d,03/%02d/2026,"%s",99214,"%s"' % (
        9500 + n, n + 1, cell if column == 'Payer Name' and n % 2 else 'SAMPLE PLAN A',
        cell if column == 'Pay Amt' and n % 2 else '82.00') for n in range(12)]
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


# a character that shows nothing at the start or end of a cell that is otherwise an amount
EDGE = [('Payer Name', '123456789.50\u200b'), ('Pay Amt', '\ufeff204819380.00')]


@pytest.mark.parametrize('column,cell', BESIDE + EDGE)
def test_a_value_beside_a_character_that_shows_nothing_is_caught_by_the_leak_check_alone(column, cell, monkeypatch):
    monkeypatch.setattr(di, 'HIDDEN_RUN', re.compile('(?!)'))     # the de-identifier no longer notices the character
    name, data = beside_file(column, cell)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert re.sub('[\u200b\u00ad\ufeff]', '', cell) in deid
    ok, lines = dw.leak_check(name, data, deid)
    assert not ok and [l for l in failed(lines) if 'read both ways' in l], failed(lines)


@pytest.mark.parametrize('column,cell', BESIDE + EDGE + [('Pay Amt', '1,234\u200b.56'), ('Pay Amt', '82.00\u200b')])
def test_a_value_beside_a_character_that_shows_nothing_passes_once_replaced(column, cell):
    name, data = beside_file(column, cell)
    deid = next(v for k, v in di.run(name, data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, lines = dw.leak_check(name, data, deid)
    assert ok, failed(lines)


def test_a_cell_with_too_many_characters_that_show_nothing_stops_the_run():
    """More than the leak check will read, in a kept cell or a name cell. Made up."""
    many = '\u200b'.join('SAMPLEPLANA')
    for header, cell in (('Payer Name', 'SAMPLE PLAN A ' + many + ' ' + many + ' ' + many + ' ' + many), ('Patient Name', many * 4)):
        lines = ['Enc#,DOS,Patient Name,Payer Name,CPT,Pay Amt'] + ['%d,03/%02d/2026,%s,%s,99214,82.00' % (
            9500 + n, n + 1, cell if header == 'Patient Name' and n % 2 else 'SAMPLE PATIENT',
            cell if header == 'Payer Name' and n % 2 else 'SAMPLE PLAN A') for n in range(12)]
        data = ('\n'.join(lines) + '\n').encode()
        deid = next(v for k, v in di.run('report.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
        ok, lines = dw.leak_check('report.csv', data, deid)
        assert not ok and [l for l in failed(lines) if 'too many' in l], (header, failed(lines))


def test_a_visit_number_saved_as_an_amount_is_caught_when_it_reappears():
    """Another program saved each visit number as 95005.0. The copy codes that column, so a raw one in a kept column
    is a leak, though it's shaped like an amount, in each form it could take. Made up."""
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt'] + ['%d.0,03/%02d/2026,SAMPLE PLAN A,99214,82.00' % (95001 + n, n + 1)
                                                  for n in range(12)]
    data = ('\n'.join(lines) + '\n').encode()
    deid = next(v for k, v in di.run('report.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    ok, out = dw.leak_check('report.csv', data, deid)
    assert ok, failed(out)
    rows = list(csv.reader(io.StringIO(deid, newline='')))
    for form in ('95005.0', '95005', 'REF 95005.0'):
        planted = [r[:] for r in rows]
        planted[3][rows[0].index('Payer Name')] += ' ' + form
        buf = io.StringIO()
        csv.writer(buf, lineterminator='\r\n').writerows(planted)
        ok, out = dw.leak_check('report.csv', data, buf.getvalue())
        assert not ok and any('reappear' in l for l in failed(out)), (form, failed(out))


def test_amounts_in_a_column_the_copy_keeps_still_pass_when_repeated():
    """The same amount in a dropped amount column and a kept one is not a leak: kept values of data lines never count."""
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt,Adj Amt'] + ['%d,03/%02d/2026,SAMPLE PLAN A,99214,%d.00,%d.00' % (
        95001 + n, n + 1, 80 + n, 81 + n) for n in range(12)]
    data = ('\n'.join(lines) + '\n').encode()
    deid = next(v for k, v in di.run('report.csv', data, {'Adj Amt': 'drop'}, 7).items()
                if k.endswith('-deidentified.csv'))
    assert 'Adj Amt' not in deid.split('\r\n')[0]
    ok, out = dw.leak_check('report.csv', data, deid)
    assert ok, failed(out)


def test_a_number_saved_as_an_amount_in_a_dropped_column_is_caught_and_a_total_line_passes():
    """The same in a column the copy drops (Legacy), with a total line under the amounts that must not block. Made up."""
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt,Legacy'] + ['%d,03/%02d/2026,SAMPLE PLAN A,99214,82.00,%d.0' % (
        95001 + n, n + 1, 61001 + n) for n in range(12)] + [',,,,984.00,']
    data = ('\n'.join(lines) + '\n').encode()
    deid = next(v for k, v in di.run('report.csv', data, None, 7).items() if k.endswith('-deidentified.csv'))
    assert 'Legacy' not in deid.split('\r\n')[0]
    ok, out = dw.leak_check('report.csv', data, deid)
    assert ok, failed(out)
    rows = list(csv.reader(io.StringIO(deid, newline='')))
    for form in ('61005.0', '61005'):
        planted = [r[:] for r in rows]
        planted[3][rows[0].index('Payer Name')] += ' REF ' + form
        buf = io.StringIO()
        csv.writer(buf, lineterminator='\r\n').writerows(planted)
        ok, out = dw.leak_check('report.csv', data, buf.getvalue())
        assert not ok and any('reappear' in l for l in failed(out)), (form, failed(out))


# ---------- 835 remittance files (ERAs). Every name, number and payer is made up. ----------
SAMPLE_835 = ROOT / 'sample-data' / 'deid' / 'sample-remit.835'
REMIT_PEOPLE = re.compile(r'QUELL|VANTREE|TAVISHOLT|AMBREL|ORMSBEL|KESTRAVEN|MIRELLO|DUNSAPP|HOLLIVER|PRESKETT|'
                          r'CORVANNE|LISTWICK|ZORVI|OSWIN|BRAMMEL|LISANDRA|TEOVAN|MAREN|CALLOWAY|JUNETTE|PERRIN|ODALYS', re.I)


def remit_copy(data, name='remit.835'):
    files = di.run(name, data, None, 7)
    return next(v for k, v in files.items() if k.endswith('-deidentified.csv'))


def test_a_clean_835_passes_every_check():
    data = SAMPLE_835.read_bytes()
    ok, lines = dw.leak_check(SAMPLE_835.name, data, remit_copy(data))
    assert ok, failed(lines)
    assert sum(1 for l in lines if l.startswith('PASS  remittance file:')) == 5
    ok, lines = dw.leak_check(SAMPLE.name, SAMPLE.read_bytes(), copy_of(SAMPLE)[1])
    assert 'PASS  remittance file: not an 835, so no segment checks' in lines


def test_an_835_lands_in_the_inbox_and_releases_no_name(box):
    box['gate'].write_text('armed\n')
    f = drop(box, name='QUELLWRIGHT ZORVIA remit 05-15.edi', data=SAMPLE_835.read_bytes())
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is True and not f.exists()
    out = sorted(p.name for p in box['outbox'].iterdir())
    assert len(out) == 3 and all('-remit-' in n and 'QUELL' not in n.upper() for n in out), out
    released = ''.join(p.read_text() for p in box['outbox'].iterdir())
    assert not REMIT_PEOPLE.search(released)
    assert not any(v in released for v in ('SMPMB', 'SMPMRN', 'SMPGRP', 'SMPENC', 'SAMPLEEFT', '8005550134'))
    assert len(list(box['keys'].iterdir())) == 1


def test_two_835s_dropped_together_share_claim_codes(box):
    box['gate'].write_text('armed\n')
    drop(box, name='remit week 1.835', data=SAMPLE_835.read_bytes())
    drop(box, name='remit week 2.835', data=SAMPLE_835.read_bytes())
    done = dw.run_once(box, seed=3)
    assert len(done) == 2 and all(ok for ok, _ in done)
    reports = [p.read_text() for p in box['outbox'].iterdir() if p.name.endswith('-leak-check.txt')]
    assert len(reports) == 2 and all('shared with 1 other file' in r for r in reports)


def misread(monkeypatch, change):
    """A de-identifier whose 835 reader has a bug: change gets each row as a dict by header and edits it. The leak
    check reads the same table for checks 1 to 12, so only its own read of the raw segments can catch it."""
    real = di.read_835

    def buggy(text):
        rows = real(text)
        head = [c[0] for c in rows[0]]
        body = [dict(zip(head, (c[0] for c in r))) for r in rows[1:]]
        body = [r for r in (change(r, k) for k, r in enumerate(body)) if r is not None]
        return [rows[0]] + [[(r[h], None) for h in head] for r in body]
    monkeypatch.setattr(di, 'read_835', buggy)


def test_an_835_reader_that_puts_the_patient_in_a_kept_column_is_caught(monkeypatch):
    data = SAMPLE_835.read_bytes()
    misread(monkeypatch, lambda r, k: dict(r, **{'Rendering Provider': r['Patient Name'], 'Patient Name': ''}))
    ok, lines = dw.leak_check(SAMPLE_835.name, data, remit_copy(data))
    assert not ok and any('remittance file: no name word' in l for l in failed(lines)), failed(lines)
    assert not any(l.split('  ')[1].startswith('names:') for l in failed(lines))    # checks 1 to 12 miss it


def test_an_835_reader_that_puts_a_reference_number_in_a_kept_column_is_caught(monkeypatch):
    data = SAMPLE_835.read_bytes()
    assert b'REF*1L*SMPGRP0009~' in data                # a group number, short enough that the scrub keeps it
    misread(monkeypatch, lambda r, k: dict(r, Modifiers='SMPGRP0009') if k == 3 else r)
    copy = remit_copy(data)
    assert 'SMPGRP0009' in copy
    ok, lines = dw.leak_check(SAMPLE_835.name, data, copy)
    assert not ok and failed(lines) == [l for l in failed(lines) if 'no claim, member, check or reference number' in l] != []


def test_an_835_reader_that_drops_a_line_is_caught(monkeypatch):
    data = SAMPLE_835.read_bytes()
    misread(monkeypatch, lambda r, k: None if k == 5 else r)
    ok, lines = dw.leak_check(SAMPLE_835.name, data, remit_copy(data))
    assert not ok and failed(lines) == [l for l in failed(lines) if 'one copy row per service line' in l] != []


def test_a_patient_name_planted_beside_a_payer_in_an_835_copy_is_caught():
    data = SAMPLE_835.read_bytes()
    rows = list(csv.reader(io.StringIO(remit_copy(data), newline='')))
    rows[2][rows[0].index('Payer Name')] += ' VANTREE'
    buf = io.StringIO()
    csv.writer(buf, lineterminator='\r\n').writerows(rows)
    ok, lines = dw.leak_check(SAMPLE_835.name, data, buf.getvalue())
    assert not ok and any('remittance file: no name word' in l for l in failed(lines))


def test_a_patient_who_shares_a_word_with_the_payer_still_passes():
    """A surname that is also a payer word (as Molina is) stays in the payer cell, and blocks nothing. Made up."""
    text = SAMPLE_835.read_text(encoding='utf-8').replace('N1*PR*SAMPLE PLAN A', 'N1*PR*KESTRAVEN HEALTH PLAN')
    data = text.encode()
    copy = remit_copy(data)
    assert 'KESTRAVEN HEALTH PLAN' in copy
    ok, lines = dw.leak_check(SAMPLE_835.name, data, copy)
    assert ok, failed(lines)


def test_a_damaged_835_is_blocked_with_its_own_message(box):
    box['gate'].write_text('armed\n')
    drop(box, name='remit.835', data=b'ISA*00*  *00 QUELLWRIGHT')
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False
    text = next(box['outbox'].iterdir()).read_text()
    assert 'QUELLWRIGHT' not in text and 'starts like an 835 remittance file' in text


def remit835(segments, el='*', cm=':', term='~\n'):
    """A small made-up 835 from segments written with * and :, in whatever separators are asked for."""
    out = ['ISA*00*          *00*          *ZZ*SAMPLESENDER   *ZZ*SAMPLEGRP      *260101*1200*^*00501*000000001*0*T*:',
           'GS*HP*SAMPLESENDER*SAMPLEGRP*20260210*1200*1*X*005010X221A1', 'ST*835*0001',
           'BPR*I*100*C*ACH************20260210', 'TRN*1*SAMPLETRN771*1', 'N1*PR*SAMPLE PLAN Q'] + \
        segments + ['SE*9*0001', 'GE*1*1', 'IEA*1*000000001']
    return term.join(x.replace('*', el).replace(':', cm) for x in out).encode() + term.encode()


def claim(n, patient='NM1*QC*1*VANTREE*OSWIN*T***MI*SMPMB1209%02d', provider='NM1*82*1*PROVA*OSWIN*A****XX*1999999992',
          codes=('99214', '81002'), extra=()):
    return ['CLP*SMPENC408%02d*1*300*180*20*12*9911000344%02d*11*1' % (n, n), patient % n if '%' in patient else patient,
            provider, 'DTM*232*20260110'] + list(extra) + \
        [x for c in codes for x in ('SVC*HC:%s*150*90**1' % c, 'DTM*472*20260110', 'CAS*CO*45*60')]


def wrapped(data, width, nl='\r\n'):
    t = data.decode().replace('\n', '')
    return nl.join(t[k:k + width] for k in range(0, len(t), width)).encode() + nl.encode()


def remit_lines(lines):
    return [l for l in lines if 'remittance file:' in l]


@pytest.mark.parametrize('width', [80, 105, 132])
def test_a_wrapped_835_is_read_with_every_line(width):
    flat = SAMPLE_835.read_bytes().replace(b'~\n', b'~')
    data = wrapped(flat, width)
    assert dw.remit_secrets(data) == dw.remit_secrets(SAMPLE_835.read_bytes())
    ok, lines = dw.leak_check('remit.edi', data, remit_copy(data, 'remit.edi'))
    assert ok, failed(lines)
    assert any('per claim with none, and at least one (raw 32, copy 32)' in l for l in lines)


def test_an_837_saved_as_edi_is_blocked_and_kept(box):
    box['gate'].write_text('armed\n')
    data = remit835(claim(1)).replace(b'ST*835*0001', b'ST*837*0001*005010X222A1')
    f = drop(box, name='claims.edi', data=data)
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False and not f.exists()
    held = [p for q in box['quarantine'].iterdir() for p in q.iterdir() if p.name == 'claims.edi']
    assert len(held) == 1 and held[0].read_bytes() == data
    text = next(p for p in box['outbox'].iterdir() if p.name.endswith('-BLOCKED.txt')).read_text()
    assert 'not an 835 remittance file' in text and 'VANTREE' not in text


def test_an_835_with_no_claims_is_held_rather_than_released(box):
    box['gate'].write_text('armed\n')
    f = drop(box, name='remit.835', data=remit835([]))
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False and not f.exists()
    text = next(p for p in box['outbox'].iterdir() if p.name.endswith('-BLOCKED.txt')).read_text()
    assert 'FAIL (1)  remittance file: one copy row per service line, or per claim with none, and at least one (raw 0, copy 0)' in text
    assert not any(p.name.endswith('-deidentified.csv') for p in box['outbox'].iterdir())


def test_two_835s_joined_with_other_separators_are_blocked(box):
    box['gate'].write_text('armed\n')
    drop(box, name='remit.835', data=remit835(claim(1)) + remit835(claim(2), '|', '>', '\n'))
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False
    text = next(p for p in box['outbox'].iterdir() if p.name.endswith('-BLOCKED.txt')).read_text()
    assert 'more than one 835 joined together' in text


def test_a_later_835_run_on_from_the_one_before_is_blocked(box):
    box['gate'].write_text('armed\n')
    f = drop(box, name='remit.835', data=remit835(claim(1), term='\n')[:-1] + remit835(claim(2), '|', ':', '~'))
    (res,) = dw.run_once(box, seed=3)
    assert res[0] is False and not f.exists()
    text = next(p for p in box['outbox'].iterdir() if p.name.endswith('-BLOCKED.txt')).read_text()
    assert 'more than one 835 joined together' in text


def test_an_835_reader_that_drops_a_run_on_835_is_caught(monkeypatch):
    real = di.read_835

    def reader(text):
        try:
            return real(text)
        except di.Stopped:
            return real(text[:text.index('ISA', 3)])   # only what comes before the second ISA
    monkeypatch.setattr(di, 'read_835', reader)
    for data in (remit835(claim(1), term='\n')[:-1] + remit835(claim(2), '|', ':', '~'),
                 remit835(claim(1)) + '\ufeff'.encode() + remit835(claim(2), '|', '>', '~\n')):
        ok, lines = dw.leak_check('remit.835', data, remit_copy(data))
        assert not ok and failed(lines) == \
            ["FAIL (1)  remittance file: every transaction is an 835, and every ISA has the first one's separators"]


def test_two_835s_joined_with_the_same_separators_pass():
    data = remit835(claim(1)) + remit835(claim(2))
    ok, lines = dw.leak_check('remit.835', data, remit_copy(data))
    assert ok, failed(lines)
    assert any('(raw 4, copy 4)' in l for l in lines)


def forgiving(monkeypatch, keep_first=False):
    """A de-identifier whose 835 reader doesn't stop on a transaction that isn't an 835 or on a joined 835 written
    with other separators, and reads what it can: only its own read of the raw segments can catch that."""
    real = di.read_835

    def reader(text):
        try:
            return real(text)
        except di.Stopped:
            if keep_first:                              # only the first interchange
                return real(text[:text.index('IEA*1*000000001~') + 16])
            return real(text.replace('ST*837', 'ST*835'))
    monkeypatch.setattr(di, 'read_835', reader)


def test_an_835_reader_that_reads_an_837_is_caught(monkeypatch):
    forgiving(monkeypatch)
    data = remit835(claim(1)).replace(b'ST*835*0001', b'ST*837*0001')
    ok, lines = dw.leak_check('claims.edi', data, remit_copy(data, 'claims.edi'))
    assert not ok and [l for l in failed(lines)] == \
        ["FAIL (1)  remittance file: every transaction is an 835, and every ISA has the first one's separators"]


def test_an_835_reader_that_drops_a_joined_835_is_caught(monkeypatch):
    forgiving(monkeypatch, keep_first=True)
    data = remit835(claim(1)) + remit835(claim(2), '|', '>', '\n')
    ok, lines = dw.leak_check('remit.835', data, remit_copy(data))
    assert not ok and [l for l in failed(lines)] == \
        ["FAIL (1)  remittance file: every transaction is an 835, and every ISA has the first one's separators"]


@pytest.mark.parametrize('patient', ['NM1*QC*1*VANTREE*OSWIN*A***MI*SMPMB1209%02d', 'NM1*QC*1*PROVA*MAREN*A***MI*SMPMB1209%02d'])
def test_a_patient_who_shares_a_name_and_an_initial_with_the_provider_passes(patient):
    data = remit835(claim(1, patient=patient) + claim(2))
    ok, lines = dw.leak_check('remit.835', data, remit_copy(data))
    assert ok, failed(lines)


def test_a_patient_initial_left_beside_a_dropped_name_is_still_caught():
    data = remit835(claim(1) + claim(2))
    rows = list(csv.reader(io.StringIO(remit_copy(data), newline='')))
    rows[1][rows[0].index('Rendering Provider')] = '[name], [name] T'
    buf = io.StringIO()
    csv.writer(buf, lineterminator='\r\n').writerows(rows)
    ok, lines = dw.leak_check('remit.835', data, buf.getvalue())
    assert not ok and any('remittance file: no name word' in l for l in failed(lines))


@pytest.mark.parametrize('ref,payer', [('REF*CE*SAMPLE PLAN', 'N1*PR*SAMPLE PLAN Q'),
                                       ('REF*CE*MEDICARE', 'N1*PR*SAMPLE MEDICARE PLAN')])
def test_a_plan_name_in_a_reference_segment_passes(ref, payer):
    data = remit835(claim(1, extra=[ref]) + claim(2)).replace(b'N1*PR*SAMPLE PLAN Q', payer.encode())
    ok, lines = dw.leak_check('remit.835', data, remit_copy(data))
    assert ok, failed(lines)


def test_a_claim_number_that_matches_a_charge_passes():
    segs = ['CLP*12345*1*12345.50*900*0*12*991100034401*11*1', 'NM1*QC*1*VANTREE*OSWIN****MI*SMPMB120901',
            'SVC*HC:99214*12345.50*900**1', 'DTM*472*20260110']
    data = remit835(segs + claim(2))
    ok, lines = dw.leak_check('remit.835', data, remit_copy(data))
    assert ok, failed(lines)


EIGHT_CODES = ['99213', '99214', '36415', '81002', '85025', '80053', '93000', '90471']


def test_a_small_835_with_varied_procedure_codes_passes():
    segs = [x for n in range(12) for x in claim(n, codes=(EIGHT_CODES[n % 8], EIGHT_CODES[(n + 3) % 8]))]
    data = remit835(segs)
    ok, lines = dw.leak_check('remit.835', data, remit_copy(data))
    assert ok, failed(lines)
    assert any('identifiers: no kept column' in l and l.startswith('PASS') for l in lines)


def check6(header, codes=True):
    text = 'Payer Name,DOS,%s,Pay Amt\n' % header + ''.join(
        'SAMPLE PLAN A,03/%02d/2026,%s,82.00\n' % (n % 28 + 1, v)
        for n, v in enumerate([EIGHT_CODES[n % 8] for n in range(24)] if codes else [str(44100 + n) for n in range(24)]))
    data = text.encode()
    copy = text.replace(',03/', ',').replace('/2026,', ',')     # dates cut to a year by hand, every other cell kept
    copy = '\r\n'.join(l if k == 0 else re.sub(r',[0-9]{2},', ',2026,', l, count=1) for k, l in enumerate(copy.splitlines())) + '\r\n'
    return next(l for l in dw.leak_check('report.csv', data, copy)[1] if 'identifiers: no kept column' in l)


def test_five_digit_codes_count_as_codes_only_under_a_procedure_header():
    for header in ('CPT', 'CPT Code', 'Proc Code', 'Procedure Code', 'HCPCS'):
        assert check6(header).startswith('PASS'), header
    for header in ('Procedure Record', 'CPT Acct No', 'Ref No'):   # record numbers under a header with another word
        assert check6(header, codes=False).startswith('FAIL'), header
