#!/usr/bin/env python3
"""Writes the de-identifier's sample: a made-up CPT payment report for a made-up practice, as a CSV and as an
Excel file with the same rows, and a made-up 835 remittance file (an ERA) from two sample payers. Shaped like a practice-management payment export (title rows above the header,
an encounter number, dates of service and payment), plus the columns a messier export might add (a patient name,
a member ID, an age, a phone number, free-text notes, a status column of fixed words, and typed into payer cells two dates, a member number, a group code after a month word and the patient's name with a zero-width space joining its words) so every rule gets exercised. Sample data, every row.

    python3 tools/make_deid_sample.py
"""
import csv, io, random, zipfile
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / 'sample-data' / 'deid'
HEADER = ['Enc#', 'Patient Name', 'Payer Name', 'DOS', 'CPT', 'Billed Amt', 'Aprv Amt', 'Alwd Amt', 'Tran Dt',
          'Pay Amt', 'Source', 'Sv It Desc', 'Unit Price', 'Fin Class', 'Enc Referring', 'Member ID', 'Age',
          'Remark', 'Notes', 'Pt Phone', 'Still Open?']
TITLE = [['Sample Practice: CPT Payment Report 11/21/2025 to 11/20/2026'],
         ['Sample data. Made-up rows for a made-up practice.'], []]
CODES = [('99213', 'OFFICE O/P EST LOW 20 MIN', 165.00, 92.50), ('99214', 'OFFICE O/P EST MOD 30 MIN', 225.00, 130.10),
         ('99204', 'OFFICE O/P NEW MOD 45 MIN', 310.00, 168.40), ('36415', 'ROUTINE VENIPUNCTURE', 25.00, 3.00),
         ('G2211', 'COMPLEX E/M VISIT ADD ON', 40.00, 16.05), ('81003', 'URINALYSIS AUTO W/O SCOPE', 18.00, 2.25)]
PAYERS = [('SAMPLE PLAN A', 'Commercial'), ('SAMPLE PLAN B', 'Medicare'), ('SAMPLE PLAN C', 'HMO'), ('SAMPLE PLAN D', 'Medi-Cal')]
PROVIDERS = ['SAMPLE PROVIDER ONE MD', 'SAMPLE PROVIDER TWO PA', 'SAMPLE PROVIDER THREE NP']
REMARKS = ['Paid as billed', 'Paid as billed', 'Paid as billed', 'Reduced to fee schedule', 'Denied, no auth',
           'Resubmitted 03/04/2026, called 805-555-0100', 'Applied to deductible']


def rows():
    rnd = random.Random(20261123)
    out = []
    for e in range(1, 31):
        enc = str(4410000 + e * 37)
        payer, fin = PAYERS[e % 4]
        if e == 5:
            payer += ' EFF 14.Mar.2026'              # a date with dots around its month word, typed into a payer cell
        elif e == 11:
            payer += ' EFF 01JAN2026'                # a date run together, typed into a payer cell
        elif e == 22:
            payer += ' MBR M2048193'                 # a member number typed after the plan, a letter touching it
        elif e == 17:
            payer += ' GUAR SAMPLE\u200bPATIENT'     # the patient's name typed in, a zero-width space joining its words
        elif e == 26:
            payer += ' GRP OCT 92134'                # a group code after a month word, which isn't a date
        elif e == 29:
            payer += ' REF 7\u200b03/14/2026'        # a date typed beside a number, a zero-width space between them
        dos = date(2025, 11, 21) + timedelta(days=rnd.randrange(0, 360))
        pay = dos + timedelta(days=rnd.randrange(9, 75))
        age = 92 if e == 7 else rnd.randrange(19, 88)
        for code, desc, billed, allowed in rnd.sample(CODES, rnd.randrange(1, 4)):
            paid = 0.0 if e % 9 == 0 else round(allowed * rnd.choice([1, 1, 1, 0.8]), 2)
            unit = '%.2f' % billed
            if e == 13:
                unit = '2048193\u200b' + unit       # a member number run into the price, a zero-width space between
            out.append([enc, 'SAMPLE PATIENT %02d' % e, payer, dos, code, '%.2f' % billed, '%.2f' % allowed, '%.2f' % allowed,
                        pay, '%.2f' % paid, 'ERA' if e % 5 else 'Paper', desc, unit, fin,
                        PROVIDERS[e % 3], 'SMP%07d' % (e * 7919), str(age), rnd.choice(REMARKS),
                        'Sample note %d: pt called on %s about the bill' % (e, pay.strftime('%m/%d/%Y')),
                        '(805) 555-%04d' % (100 + e), 'Open Balance' if paid == 0 else 'Not in Ins Aging'])
    return out


def write_csv(data):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\r\n')
    w.writerows(TITLE + [HEADER])
    for r in data:
        w.writerow([v.strftime('%m/%d/%Y') if isinstance(v, date) else v for v in r])
    (OUT / 'sample-cpt-payment-report.csv').write_text(buf.getvalue(), newline='')


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def col(i):
    s = ''
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def write_xlsx(data):
    """A minimal workbook: shared strings for the header, inline strings elsewhere, dates as serials in a date style."""
    shared = HEADER
    sheet = []
    allrows = TITLE + [HEADER] + data
    for ri, r in enumerate(allrows, 1):
        cells = []
        for ci, v in enumerate(r):
            ref = '%s%d' % (col(ci), ri)
            if ri == len(TITLE) + 1:
                cells.append('<c r="%s" t="s"><v>%d</v></c>' % (ref, shared.index(v)))
            elif isinstance(v, date):
                cells.append('<c r="%s" s="1"><v>%d</v></c>' % (ref, (v - date(1899, 12, 30)).days))
            elif ri > len(TITLE) + 1 and HEADER[ci] in ('Billed Amt', 'Aprv Amt', 'Alwd Amt', 'Pay Amt', 'Unit Price', 'Age'):
                cells.append('<c r="%s"><v>%s</v></c>' % (ref, v))
            else:
                cells.append('<c r="%s" t="inlineStr"><is><t>%s</t></is></c>' % (ref, esc(v)))
        sheet.append('<row r="%d">%s</row>' % (ri, ''.join(cells)))
    ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rns = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    files = {
        '[Content_Types].xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/></Types>',
        '_rels/.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        'xl/workbook.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="%s" xmlns:r="%s"><sheets>'
            '<sheet name="CPT Payment Report" sheetId="1" r:id="rId1"/></sheets></workbook>' % (ns, rns),
        'xl/_rels/workbook.xml.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/></Relationships>',
        'xl/styles.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="%s"><fonts count="1"><font/></fonts>'
            '<fills count="1"><fill/></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
            '<cellXfs count="2"><xf numFmtId="0"/><xf numFmtId="14" applyNumberFormat="1"/></cellXfs></styleSheet>' % ns,
        'xl/sharedStrings.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><sst xmlns="%s" count="%d" uniqueCount="%d">%s</sst>'
            % (ns, len(shared), len(shared), ''.join('<si><t>%s</t></si>' % esc(s) for s in shared)),
        'xl/worksheets/sheet1.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>'
            % (ns, ''.join(sheet)),
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, text)
    (OUT / 'sample-cpt-payment-report.xlsx').write_bytes(buf.getvalue())


# ---------- an 835 remittance file (an ERA) ----------
# Made-up people whose names share no word with a payer or provider, and the segments a real 835 carries that the
# copy must never hold: reference numbers (REF), addresses (N3, N4), a contact phone (PER) and bank details (BPR).
SURNAMES = ['QUELLWRIGHT', 'VANTREE', 'TAVISHOLT', 'AMBREL', 'ORMSBEL', 'KESTRAVEN', 'MIRELLO', 'DUNSAPP',
            'HOLLIVER', 'PRESKETT', 'CORVANNE', 'LISTWICK']
GIVEN = ['ZORVIA', 'OSWIN', 'BRAMMEL', 'LISANDRA', 'TEOVAN', 'MAREN', 'CALLOWAY', 'JUNETTE', 'PERRIN', 'ODALYS']
REMIT_CODES = [('99213', 92.50), ('99214', 130.10), ('99204', 168.40), ('36415', 3.00), ('81003', 2.25)]


def remit_text():
    """Two payments, one per payer, 24 claims: most with one or two service lines, one denied with none, one
    reversed, one where the payer changed the code, one insured who isn't the patient, one corrected name, a name with
    a zero-width space inside it and an accented one."""
    rnd = random.Random(20261224)
    isa = 'ISA*00*          *00*          *ZZ*SAMPLECLEARING *ZZ*SAMPLEPRACTICE *260515*0900*^*00501*000004417*0*T*:'
    segs = [isa, 'GS*HP*SAMPLECLEARING*SAMPLEPRACTICE*20260515*0900*4417*X*005010X221A1']
    claim = 0
    for st, (payer, paid_on) in enumerate([('SAMPLE PLAN A', '20260515'), ('SAMPLE PLAN B', '20260522')], 1):
        body = ['ST*835*%04d' % st, 'BPR*I*0*C*ACH*CCP*01*999999992*DA*7712093411*1999999999**01*999999993*DA*8801234556*%s'
                % paid_on, 'TRN*1*%s*1999999999' % ('SAMPLEEFT%05d' % (40000 + st * 117)), 'DTM*405*%s' % paid_on,
                'N1*PR*%s' % payer, 'N3*100 SAMPLE PLAZA', 'N4*SAMPLETOWN*CA*93065', 'PER*CX*SAMPLE CLAIMS*TE*8005550134',
                'N1*PE*SAMPLE PRACTICE*XX*1999999984', 'N3*200 SAMPLE AVENUE', 'N4*SAMPLETOWN*CA*93063', 'LX*1']
        for k in range(12):
            claim += 1
            last, first = SURNAMES[(claim * 5) % len(SURNAMES)], GIVEN[(claim * 7) % len(GIVEN)]
            if claim == 4:
                last = 'QUELL\u200bWRIGHT'                 # a zero-width space inside the name
            if claim == 9:
                first = 'ZORVIÑA'
            dos = date(2026, 4, 1) + timedelta(days=rnd.randrange(30))
            lines = [] if claim == 7 else rnd.sample(REMIT_CODES, 1 + (claim % 3 == 0))
            status = '4' if claim == 7 else ('22' if claim == 11 else '1')
            sign = -1 if status == '22' else 1
            billed = sum(round(a * 1.9, 2) for _, a in lines) or 210.00
            paid = 0 if status == '4' else sum(a for _, a in lines)
            pat = 20.00 if status != '4' and claim % 4 == 1 and lines[0][1] > 20 else 0
            body += ['CLP*SMPENC%05d*%s*%.2f*%.2f*%.2f*12*9911%08d*11*1' % (52000 + claim * 13, status, sign * billed,
                     sign * (paid - pat), sign * pat, 7700000 + claim * 31)]
            if claim == 7:
                body += ['CAS*CO*29*210']
            body += ['NM1*QC*1*%s*%s*%s***MI*SMPMB%06d' % (last, first, 'T' if claim % 5 == 0 else '', 300000 + claim * 7)]
            if claim == 5:
                body += ['NM1*IL*1*%s*%s****MI*SMPMB%06d' % (SURNAMES[1], GIVEN[2], 999000 + claim)]
            if claim == 6:
                body += ['NM1*74*1*%s*%s' % (last + 'E', first)]
            body += ['NM1*82*1*PROVIDER %s*SAMPLE****XX*199999%04d' % (['ONE', 'TWO', 'THREE'][claim % 3], claim),
                     'REF*1L*SMPGRP%04d' % (claim * 3), 'REF*EA*SMPMRN%06d' % (500000 + claim * 11),
                     'DTM*050*%s' % (dos + timedelta(days=3)).strftime('%Y%m%d'), 'DTM*232*%s' % dos.strftime('%Y%m%d')]
            if claim % 6 == 2:
                body += ['MOA***MA01*N4']
            for j, (code, allowed) in enumerate(lines):
                charge = round(allowed * 1.9, 2)
                share = pat if j == 0 else 0
                svc = 'SVC*HC:%s%s*%.2f*%.2f**1' % (code, ':25' if code.startswith('992') and len(lines) > 1 else '',
                                                    sign * charge, sign * (allowed - share))
                if claim == 8 and j == 0:
                    svc += '*HC:99215'                      # the payer changed the code
                body += [svc, 'DTM*472*%s' % dos.strftime('%Y%m%d'),
                         'CAS*CO*45*%.2f' % (sign * (charge - allowed))]
                if share:
                    body += ['CAS*PR*3*%.2f' % (sign * share)]
                body += ['AMT*B6*%.2f' % (sign * allowed), 'REF*6R*SMPLN%05d' % (claim * 10 + j)]
                if code == '36415':
                    body += ['LQ*HE*N130']
        body += ['PLB*1999999984*20261231*WO:SMPPLB01*-12.00']
        body += ['SE*%d*%04d' % (len(body) + 1, st)]
        segs += body
    segs += ['GE*2*4417', 'IEA*1*000004417']
    return '~\n'.join(segs) + '~\n'


def write_835():
    (OUT / 'sample-remit.835').write_text(remit_text(), newline='')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    data = rows()
    write_csv(data)
    write_xlsx(data)
    write_835()
    print('Wrote %d sample rows and an 835 to %s' % (len(data), OUT))
