#!/usr/bin/env python3
"""Hands-off scrub for a Business Associate's own laptop: a watched folder that turns each raw billing export into
a Safe Harbor copy with deidentify.py, checks that copy again with an independent leak check, and releases it only
if every check passes. No AI and no network: standard library only, and nothing here reads the network.

    python3 deid_watch.py run-once            # what launchd runs when a file lands in the inbox
    python3 deid_watch.py status              # folders, gate, last runs (counts only)

Folders (override with --root / --outbox):
  ~/PHI-Work/inbox                drop the raw export here (or point the PHI browser profile's downloads here)
  ~/PHI-Work/keys-for-practice    the visit-code key, to hand back to the practice (never to an AI tool)
  ~/PHI-Work/quarantine           raw file + outputs when any check fails, for a person to look at
  ~/Serious-AI/deid-outbox        ONLY passing -deidentified.csv, -deid-record.txt and -leak-check.txt land here

Gate: nothing runs until ~/PHI-Work/ARMED exists (one line: the date the Readiness Notice went out). Without it a
raw file is left untouched in the inbox. That keeps BAA section 4.4 in the tool, not in anyone's memory.

What leaves ~/PHI-Work: the de-identified copy, its record, and a leak-check report that holds counts and column
headers only, never a cell value. Output files are named by run time and words from a fixed list, so a raw file
name can't carry a patient name into the outbox, and the leak check confirms the copy and record are the same
whatever the file and its sheets are called.

Files that land together are linked: when two or more files in one run lead with the same visit or claim number
header (Enc#, say; never MRN, account or member numbers), that column gets one set of random codes across them, so a
denial report and a payment report can be matched visit by visit. The shared codes come from the system's random
source, not from the visit numbers, each file's key holds its own rows and stays in keys-for-practice, and each record
and leak-check report says the codes are shared. A run waits until the inbox has been quiet for SETTLE_SECONDS, so
files moved in together run together. Drop one practice's files at a time, and a file alone for codes of its own.
"""
import argparse, csv, hashlib, io, os, re, secrets, shutil, string, subprocess, sys, time, unicodedata, zipfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import deidentify as di  # noqa: E402

WATCH_VERSION = '0.4.3'
SETTLE_SECONDS = 20                 # a file must sit unchanged this long (a download still in progress is skipped)
PARTIAL = re.compile(r'\.(crdownload|download|part|partial|tmp)$|^~\$|^\.', re.I)
OK_EXT = re.compile(r'\.(csv|xlsx|txt|835|edi|era|x12|rmt)$', re.I)

# ---------- the independent leak check ----------
# Written separately from deidentify.py's own rules on purpose: it doesn't ask how a column was classified, it
# compares the copy against the raw file and against patterns, so a mistake in one is caught by the other.
MONTH_WORD = r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|' \
             r'oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?'
DATE_IN_TEXT = re.compile(
    r'\b[0-9]{1,2}[/-][0-9]{1,2}[/-](?:[0-9]{4}|[0-9]{2})\b|\b(?:19|20)[0-9]{2}[/-][0-9]{1,2}[/-][0-9]{1,2}\b'
    r'|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.? [0-9]{1,2}(?:st|nd|rd|th)?\b'
    r'|\b[0-9]{1,2}[- ](?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|\b(?:19|20)[0-9]{6}\b'
    # 14th March, 14MAR2026, Mar-14, and three groups of digits around a dot or a space (3.14.2026, 2026.03.14)
    r'|\b[0-9]{1,2}(?:st|nd|rd|th)[- ]?' + MONTH_WORD + r'(?![a-z])|\b[0-9]{1,2}' + MONTH_WORD + r'[0-9]{2,4}\b'
    r'|\b' + MONTH_WORD + r'-[0-9]{1,2}\b'
    r'|\b[0-9]{1,2}[. ][0-9]{1,2}[. ](?:19|20)[0-9]{2}\b|\b(?:19|20)[0-9]{2}[. ][0-9]{1,2}[. ][0-9]{1,2}\b'
    # a month word beside a day or a year, whatever of / . , - or a space sits between (Mar/14/1962, 14.Mar.1962,
    # Mar14, 14th of March, 2026 Mar), not beside a code (Oct 92134, 99213 may be billed), and three groups of digits
    # joined by underscores (2026_03_14)
    r'|(?<![a-z])' + MONTH_WORD + r'(?![a-z])[-/., ]{0,2}(?:(?:19|20)[0-9]{2}|(?:0?[1-9]|[12][0-9]|3[01])(?:st|nd|rd|th)?'
    r'(?:[-/., ]{1,2}[0-9]{2}|[-/., ]{0,2}(?:19|20)[0-9]{2})?)(?![0-9])'
    r'|(?<![-a-z0-9])(?:[0-9]{1,2}(?:st|nd|rd|th)?(?: of)?|(?:19|20)[0-9]{2})[-/., ]{0,2}' + MONTH_WORD + r'(?![a-z])'
    r'|(?<![0-9a-z])(?:[0-9]{1,2}_[0-9]{1,2}_(?:19|20)[0-9]{2}|(?:19|20)[0-9]{2}_[0-9]{1,2}_[0-9]{1,2})(?![0-9a-z])'
    r'|(?<![0-9.])(?:0?[1-9]|[12][0-9]|3[01])[-/.](?:0?[1-9]|[12][0-9]|3[01])[-/.](?:[0-9]{4}|[0-9]{2})(?![0-9]|\.[0-9])'   # 3.14.26, 3/14.2026
    r'|\b[0-9]{1,2}/[0-9]{1,2}\b', re.I)                              # and a month and day alone (3/14)
PATTERNS = {
    'email address': re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'),
    'web link': re.compile(r'https?://|www\.', re.I),
    'social security number': re.compile(r'\b[0-9]{3}-[0-9]{2}-[0-9]{4}\b'),
    'phone number': re.compile(r'(?:\([0-9]{3}\) ?|\b[0-9]{3}[-. ])[0-9]{3}[-. ][0-9]{4}\b'),
    'IP address': re.compile(r'\b[0-9]{1,3}(?:\.[0-9]{1,3}){3}\b'),
    'full or partial date': DATE_IN_TEXT,
    # a house number and a street word written out in full. Short forms (St, Ct, Dr, Ln) also name procedures and
    # providers (UNLISTED CT PROCEDURE), and a PO box in a payer cell is the payer's, so neither is checked here.
    'street address': re.compile(
        r'\b[0-9]{1,6}\s+(?:[\w.\'-]+\s+){1,5}?(?:street|avenue|road|boulevard|drive|lane|court|parkway|highway|circle|'
        r'terrace|trail)\b', re.I),
}
TOKENS = re.compile(r'\[(?:name|date|phone|email|link|number|address)\]')    # what the de-identifier writes in place
# a column of names: a name word with a person word (First Name, PatientName, Guarantor Name), or person words alone
# (Guarantor 2, Pt First, Surname), never an employer. Headers split into words at case changes and underscores.
NAME_WORDS = {'name', 'nm', 'fname', 'lname', 'surname'}
PERSON_WORDS = {'patient', 'pt', 'pat', 'guarantor', 'insured', 'subscriber', 'holder', 'policyholder', 'responsible',
                'party', 'relative', 'spouse', 'mother', 'father', 'emergency', 'contact', 'kin', 'first', 'last',
                'middle', 'full', 'legal', 'preferred', 'given', 'member', 'client'}
BARE_WORDS = {'patient', 'pt', 'pat', 'guarantor', 'insured', 'subscriber', 'responsible', 'party', 'emergency',
              'contact', 'spouse', 'relative', 'name', 'first', 'last', 'middle', 'given', 'fname', 'lname', 'surname'}


def header_words(h):
    h = re.sub(r'([a-z])([A-Z])', r'\1 \2', h)
    return [w for w in re.split(r'[^a-z0-9]+', h.lower()) if w and not w.isdigit()]


def name_column(h):
    ws = set(header_words(h))
    return bool(ws) and 'employer' not in ws and bool((ws & NAME_WORDS and ws & (PERSON_WORDS | {'name'}))
                                                      or ws <= BARE_WORDS)
PROC_WORDS = {'cpt', 'cpts', 'hcpcs', 'proc', 'procedure', 'procedures'}
REASON_WORDS = {'reason', 'reasons', 'rsn', 'remark', 'remarks', 'rmk'}
CODE_HDR_WORDS = {'code', 'codes', 'cd', 'cds', 'carc', 'rarc'}
DESC_WORDS = {'desc', 'descr', 'descrip', 'description', 'descriptions'}
# CO-16, N290, MA130, B13, CO, 97: a group code, a known letter prefix and 1 to 3 digits. Not 94F or F94 (ages).
REASON_CODE = re.compile(r'^(?:(?:CO|PR|OA|PI|CR)[-:]?)?(?:MA|[ABDMNPWY])?[0-9]{1,3}$|^(?:CO|PR|OA|PI|CR)$')
# A whole word of the header, so Payer, Account and Discharge are not amount columns
AMOUNT_WORDS = set('amt amts amount amounts billed allowed alwd aprv approved paid pay payment payments pmt pymt charge '
                   'charges chg price fee fees total totals balance bal unit units qty quantity days count rvu rvus rate '
                   'rates adj adjustment adjustments copay coins coinsurance deduct deductible ded'.split())



def amount_header(h):
    return bool(set(header_words(h)) & AMOUNT_WORDS)


# Check 12 asks the other way round, which lines left out hold an amount, so there a broad test is the safe side and a
# run-together header (PAIDAMT) still counts.
AMOUNT_ANYWHERE = re.compile(r'amt|amount|billed|allowed|alwd|aprv|paid|pay|charge|price|fee|total|balance|bal|units?\b|qty|'
                             r'days|count|rvu|rate|adj|copay|coins|deduct', re.I)
MONEY = re.compile(r'^-?\(?\$?[0-9,]*\.[0-9]{1,2}\)?$')
LONG_INT = re.compile(r'(?<![0-9.])[0-9]{6,}(?![0-9]*\.[0-9])')
# a raw cell that held characters that show nothing is never an amount (check 4b), so any run of six or more digits
HELD_PATTERNS = list(PATTERNS.values()) + [re.compile(r'(?<![0-9])[0-9]{6,}(?![0-9])')]
TOKEN = re.compile(r'[a-z0-9]{5,}')
CODE_VALUE = re.compile(r'^[A-Z][0-9]*[0-9]{4,}$')
PERSON_HDR = re.compile(r'patient|\bpt\b|dob|birth|ssn|social|phone|fax|e-?mail|address|street|city|zip|postal|'
                        r'member|subscriber|insured|guarantor|(?:\b|policy)holder\b|responsible|\brelative\b|\bspouse\b|'
                        r'\bemergency\b|mrn|chart|'
                        r'policy|first|last|middle', re.I)
ALLOWED_HDR = re.compile(r'payer|payor|provider|referring|rendering|facility|location|clinic|plan|insurance|ins\b', re.I)
# a person other than the patient, which a payer word beside it doesn't excuse: Insurance Guarantor, Ins Insured
OTHER_HDR = re.compile(r'guarantor|insured|subscriber|holder|responsible|relative|spouse|emergency|\bkin\b', re.I)
PAYER_HDR = re.compile(r'payer|payor|insurance|\bins\b|plan|\bfin\b|financial|class|carrier', re.I)
SELF_PAY_CELL = re.compile(r'\b(?:self|selfpay|cash)\b(?![\W_]+(?:funded|insured|insurance|fund|balance|administered)\b)'
                           r'|\b(?:private|patient|pt)\b.*\b(?:pay|payment|responsibility|resp)\b', re.I)
SELF_PAY_ONLY = re.compile(r'^[\W_]*(?:(?:self|selfpay|cash|private|patient|pt|pay|payment|responsibility|resp|guarantor|only)'
                           r'[\W_]*)+$', re.I)


# Characters that show nothing come out of the raw cells and of the copy before any check, so one inside a name
# (Pri<zero-width space>ya) can't hide it from the name checks, and any other kind of space reads as a space. Found by
# Unicode category here, apart from the de-identifier's own list: control (but tab and line breaks), format,
# private-use, unassigned and surrogate characters, plus the ignorable marks and fillers that sit in other categories.
# One between two words (Priya<zero-width space>Quorvel) would join them, so the name checks also read each cell with
# every such character as a space, and fail on either reading. One beside a date or a number (7<zero-width space>
# 03/14/1962) would run it into the next word, so the pattern checks read each raw kept cell both ways too (check 4b).
UNSEEN_MARKS = re.compile('[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u3164\ufe00-\ufe0f\uffa0\U000e0100-\U000e01ef]')


def unseen_out(v, gap=''):
    """v with characters that show nothing taken out, or with gap, each one read as gap."""
    if v.isascii() and v.isprintable():
        return v
    out = []
    for ch in v:
        if ch in '\t\n\r':
            out.append(ch)
        elif ch.isspace():
            out.append(' ')
        elif UNSEEN_MARKS.match(ch) or unicodedata.category(ch) in ('Cc', 'Cf', 'Co', 'Cn', 'Cs'):
            out.append(gap)
        else:
            out.append(ch)
    return ''.join(out)


def unseen_cuts(v):
    """The offsets in unseen_out(v) where it took characters that show nothing out."""
    cuts, at = [], 0
    for ch in v:
        if ch in '\t\n\r' or ch.isspace() or not (UNSEEN_MARKS.match(ch) or unicodedata.category(ch) in ('Cc', 'Cf', 'Co', 'Cn', 'Cs')):
            at += 1
        elif not cuts or cuts[-1] != at:
            cuts.append(at)
    return tuple(cuts)


def raw_rows(data):
    """The raw file's cells as the de-identifier's readers give them, but cleaned only by unseen_out, so a mistake in
    its own cleaning can't hide the same thing from both. A cell that held characters that show nothing carries a
    third part, its text with each of them read as a space, and a fourth, where they were taken out (unseen_cuts). A
    file the readers can't read stops with UNREADABLE."""
    if data[:2] == b'PK':
        try:
            rows = di.read_xlsx(data)[0]
        except Exception:
            raise di.Stopped(di.UNREADABLE) from None
    elif is_835(data):
        rows = di.read_835(di.decode_text(data))
    else:
        rows = di.read_csv(data)
    out = []
    for r in rows:
        row = []
        for v, d in r:
            a, b = unseen_out(v), unseen_out(v, ' ')
            row.append((a, d) if a == b else (a, d, b, unseen_cuts(v)))
        out.append(row)
    return out


# ---------- 835 remittance files ----------
# The copy of an 835 is made from the de-identifier's own table of it (read_835), and checks 1 to 12 read that table
# too. Check 13 reads the raw segments again, written apart from that reader, for what names or numbers a patient or
# a claim, so a reader mistake that put one in a kept column is caught here. The rendering provider, payers and the
# payee may be named in the copy, and so may the codes and amounts the copy keeps, so words and values found there
# are not counted.
REMIT_START = re.compile(r'[ \t\r\n]*ISA(?P<el>[\x00-\x08\x0b\x0c\x0e-\x1f!-/:-@\[-`{-\x7f])[0-9][0-9](?P=el)')   # ASCII
LATER_ISA = re.compile(r'(?<![A-Za-z])ISA([\x00-\x08\x0b\x0c\x0e-\x1f!-/:-@\[-`{-\x7f])[0-9][0-9]\1')
NAMED_OK = {'82', 'PR', 'TT', 'PE'}     # NM1 entity codes the copy may name: the rendering provider, payers, the payee
KEPT_SEGS = {'SVC', 'CAS', 'AMT', 'QTY', 'LQ', 'MOA', 'MIA'}      # segments whose values the copy may keep


def remit_text(data):
    """The text of a file, decoded apart from the de-identifier: UTF-16 with its byte order mark, else UTF-8, else
    Latin-1, which reads every byte. Only the punctuation in bytes 0x80 to 0x9F can read otherwise there."""
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return data.decode('utf-16', errors='replace')
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return data.decode('latin-1')


def is_835(data):
    return data[:2] != b'PK' and bool(REMIT_START.match(remit_text(data)))


def remit_tokens(text, keep_order=False):
    """The letter and number runs of a cell, lowercased, with the de-identifier's [name]-style marks taken out."""
    toks = re.findall(r'[^\W_]+', unicodedata.normalize('NFC', TOKENS.sub(' ', text)).lower())
    return toks if keep_order else set(toks)


def remit_secrets(data):
    """From an 835's raw segments: the name words of every person NM1 that isn't the rendering provider, a payer or
    the payee (words), each such person's words (people), claim, member, check, bank account and reference numbers
    (ids, and long_ids for those of more than one word), the procedure codes of its service lines (codes), the rows
    the copy should have, and what doesn't fit one reading of the file (odd): a transaction that isn't an 835, or a
    later ISA with other separators. A value the raw file also holds where the copy may keep it is left out of each."""
    t = remit_text(data).lstrip(' \t\r\n')

    def seps_of(text):
        """The separators of the ISA text starts with, or None."""
        parts = text.split(text[3], 16)                 # the ISA's sixteenth element starts the seventeenth part
        m = re.match(r'[\r\n]*([^\r\n])([\r\n]*)(.?)', parts[16], re.S) if len(parts) == 17 else None
        if not m or not (m.group(2) or m.group(3)):
            return None
        cm, breaks, after = m.groups()                  # a line break before the component separator is a wrap
        # A line break after it ends the ISA when a segment id or the end of the file comes next. Else the file is
        # wrapped at a fixed width, and the terminator comes after the break.
        return text[3], cm, breaks[0] if breaks and (after == '' or after in string.ascii_letters) else after
    first = seps_of(t)
    if first is None:
        raise di.Stopped(di.X12_UNREADABLE)
    el, cm, term = first
    if term not in ('\r', '\n'):
        t = re.sub(r'[\r\n]', '', t)                    # wrapped: every line break is taken out
    pieces = [x.strip(' \t\r\n') for x in t.split(term)]
    segs = [[e.split(cm) for e in x.split(el)] for x in pieces if x]
    # A later ISA must be written the same way: one that starts a segment, and one anywhere, run on from the segment
    # before. Each way finds the same ISA at a segment's start, so the larger count is how many.
    odd = max(sum(1 for x in pieces if x.startswith('ISA') and len(x) > 3 and not x[3].isalnum()
                  and (x[3] != el or x.count(el) != 16 or not x.endswith(el + cm))),
              sum(1 for m in LATER_ISA.finditer(t, 3) if seps_of(t[m.start():]) != first))

    def val(seg, i):
        return seg[i] if i < len(seg) else []

    def readings(v):
        return {unseen_out(v).strip(), unseen_out(v, ' ').strip()} - {''}
    people, ids, kept_words, kept_vals, codes = [], set(), set(), set(), set()
    rows, lines = 0, None                               # lines: service lines in the open claim, None outside one
    for seg in segs:
        sid = ''.join(val(seg, 0)).strip()
        if sid == 'ST' and ''.join(val(seg, 1)).strip() != '835':
            odd += 1
        if sid in ('CLP', 'LX', 'PLB', 'ST', 'SE', 'GS', 'GE', 'ISA', 'IEA'):
            rows += lines == 0                          # the claim before had no service line: it is one row
            lines = 0 if sid == 'CLP' else None
        if sid == 'SVC' and lines is not None:
            lines += 1
            rows += 1
            codes |= {v for i in (1, 6) for v in readings(val(seg, i)[1] if len(val(seg, i)) > 1 else '')}
        if sid == 'NM1':
            names = {w for i in (3, 4, 5, 7) for c in val(seg, i) for v in readings(c)
                     for w in re.findall(r'[^\W\d_]+', unicodedata.normalize('NFC', v).lower())}
            if ''.join(val(seg, 1)).strip() in NAMED_OK:
                kept_words |= names
            else:
                people.append(frozenset(names))
                ids |= {v for c in val(seg, 9) for v in readings(c)}
        elif sid == 'N1':
            kept_words |= {w for c in val(seg, 2) for v in readings(c) for w in remit_tokens(v)}
        elif sid in KEPT_SEGS or sid == 'CLP':
            for i, e in enumerate(seg[1:], 1):
                if sid == 'CLP' and i in (1, 7):
                    ids |= {v for c in e for v in readings(c)}
                else:
                    kept_vals |= {v.lower() for c in e for v in readings(c)}
        elif sid in ('REF', 'TRN'):
            ids |= {v for c in val(seg, 2) for v in readings(c)}
        elif sid == 'BPR':
            ids |= {v for i in (7, 9, 13, 15) for c in val(seg, i) for v in readings(c)}
    rows += lines == 0
    kept_words |= {w for v in kept_vals for w in remit_tokens(v)}
    ids = {v.lower() for v in ids if len(v) >= 3 and not re.fullmatch(r'-?[0-9]{1,4}', v)} - kept_vals
    ids = {v for v in ids if not remit_tokens(v) <= kept_words}   # a plan name in REF*CE, or a charge's dollars
    words = set().union(*people) - kept_words if people else set()
    split = {v for v in ids if len(remit_tokens(v)) != 1}
    # A word that isn't kept fails on its own (words), so a full name only needs looking for among the kept ones. An
    # initial that is kept doesn't make a full name: a patient and a rendering provider can share a first name and one.
    people = [{w for w in ws & kept_words if len(w) > 1} for ws in people]
    return {'words': words, 'people': [ws for ws in people if len(ws) >= 2], 'rows': rows,
            'codes': codes, 'odd': odd,
            'ids': {next(iter(remit_tokens(v))) for v in ids - split},
            'long_ids': {' '.join(remit_tokens(v, keep_order=True)) for v in split if remit_tokens(v)}}


MOST_CUTS = 32     # a raw cell with characters that show nothing in more places than this fails: no export holds that many


def holds_any(text, found, lengths):
    """Whether text holds any of the strings in found, whose lengths are lengths: each piece of text of one of those
    lengths is looked up, so a long column takes one pass rather than one per string."""
    return any(text[k:k + n] in found for n in lengths for k in range(len(text) - n + 1))


def inner_cuts(cell):
    """Where characters that show nothing came out of a raw cell from between two characters that aren't spaces."""
    text = cell[0]
    return [c for c in cell[3] if 0 < c < len(text) and not text[c - 1].isspace() and not text[c].isspace()]


def cut_views(cell):
    """For a raw cell that held characters that show nothing, each way to read it: each place between two characters
    that aren't spaces where they came out (inner_cuts) read as nothing or as a space, every combination when there are
    up to four such places, otherwise none and all as spaces and each one alone the other way. Each reading comes with,
    for each of its characters, its offset in the cell's text (-1 for a space put in). None when there are more than
    MOST_CUTS such places."""
    text, cuts = cell[0], inner_cuts(cell)
    if len(cuts) > MOST_CUTS:
        return None
    if len(cuts) <= 4:
        picks = [[c for k, c in enumerate(cuts) if mask >> k & 1] for mask in range(1 << len(cuts))]
    else:
        picks = [[], cuts] + [[c] for c in cuts] + [[c for c in cuts if c != x] for x in cuts]
    out = []
    for pick in picks:
        view, src, at = [], [], 0
        for c in pick:
            view.append(text[at:c] + ' ')
            src += list(range(at, c)) + [-1]
            at = c
        view.append(text[at:])
        src += range(at, len(text))
        out.append((''.join(view), src))
    return out


def both_ways(cell):
    """A raw cell's text with characters that show nothing taken out, and, if it held any, read as spaces."""
    return cell[0:3:2] if len(cell) > 2 else cell[:1]


def cut_pieces(cell):
    """For a raw cell that held characters that show nothing, each run of letters they were taken out of, cut at them
    in every way (Zo<soft hyphen>r<soft hyphen>via gives Zo, Zor, Zorvia, r, rvia and via), so a name that reads
    neither with all of them taken out nor with all of them read as spaces (De La<soft hyphen>Zo<soft hyphen>rvia) is
    still read whole. None when a run holds more than MOST_CUTS."""
    if len(cell) < 4:
        return set()
    text, cuts, out, k = cell[0], cell[3], set(), 0
    while k < len(text):
        j = k
        while j < len(text) and (text[j].isalpha() or unicodedata.category(text[j])[0] == 'M'):
            j += 1
        points = [k] + [p for p in cuts if k < p < j] + [j]
        if len(points) > MOST_CUTS + 2:
            return None                                 # too many to cut every way, so the name check fails
        if len(points) > 2:
            out |= {text[p:q] for n, p in enumerate(points) for q in points[n + 1:]}
        k = max(j, k + 1)
    return out


def raw_table(name, data):
    return table_of(raw_rows(data), 0 if is_835(data) else None)


def wide_lines(data):
    """How many CSV lines under the header row have a filled cell past the header row's last cell. A CSV cell has
    no column letter, so a comma left unquoted shifts the rest of its line under the wrong headers."""
    if data[:2] == b'PK' or is_835(data):
        return 0
    rows = raw_rows(data)
    h = di.find_header(rows)
    return sum(1 for r in rows[h + 1:] if any(not di.is_blank(c) for c in r[len(rows[h]):]))


def table_of(rows, h=None):
    h = di.find_header(rows) if h is None else h
    width = max(len(r) for r in rows)
    headers, seen = [], {}
    for i in range(width):
        n = rows[h][i][0].strip() if i < len(rows[h]) else ''
        n = n or 'Column %d' % (i + 1)
        seen[n] = seen.get(n, 0) + 1
        headers.append(n if seen[n] == 1 else '%s (%d)' % (n, seen[n]))
    body = [r + [('', None)] * (width - len(r)) for r in rows[h + 1:]]
    body = [r for r in body if not all(di.is_blank(c) for c in r)]
    return headers, body


# Words that name a column, written apart from the de-identifier's own list. A raw header row holds several.
HEADER_TERMS = set('amt amount amounts date dates dt dos name names payer payers payor cpt code codes cd cds desc id num '
                   'number nbr no enc encounter acct account type status bal balance units unit dx diag pos provider '
                   'claim insurance ins patient pt charge charges payment payments adjustment adjustments price fee tran '
                   'reason remark remarks first last middle city state zip service svc procedure procedures visits '
                   'description descr source class fin financial place serv rendering referring notes note comment '
                   'comments memo contact responsible relationship language activity'.split())
# A Last, First shape is a header only when every word in it is a header word (Last, First; City, State Zip)
# A header with a comma or semicolon is a header only when every word in it is a header word, in a to z
# (Last, First, MI; City, State, Zip; Charges, Total; Date, Posted).
COMMA_WORDS = HEADER_TERMS | set('primary secondary tertiary st suffix gender sex mi initial other total posted post '
                                 'address addr description'.split())
MONTH = r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|' \
        r'nov(?:ember)?|dec(?:ember)?)\.?'
# a date in any written shape, beyond the cell patterns: a month word beside a digit (14mar1962, mar-14-1962,
# 14th march 1962) or three groups of digits with any separator (3 14 1962, 1962.03.14)
# a house number, one to four words and a street word, short forms included (12 Elm St), or a PO box
HEADER_STREET = re.compile(r'\b[0-9]{1,6}[a-z]?(?: +[a-z0-9.\'-]+){1,4}? +(?:st|ave|rd|dr|ln|ct|blvd|way|pl|cir|ter|hwy|pkwy|'
                           r'street|avenue|road|drive|lane|court|place)\b|\bp\.? ?o\.? box +[0-9]+')
HEADER_DATES = re.compile(r'(?<![a-z])' + MONTH + r'[^a-z0-9]*[0-9]|[0-9](?:st|nd|rd|th)?[^a-z0-9]*' + MONTH +
                          r'(?![a-z])|(?<![0-9])[0-9]{1,4}[^a-z0-9]+[0-9]{1,2}[^a-z0-9]+[0-9]{2,4}(?![0-9])')


def header_copy(rh):
    """A test for a raw line that is the header row printed again (on a later page), case aside."""
    raw = [h.strip().lower() for h in rh]
    names = [re.sub(r' \([0-9]+\)$', '', h) for h in raw]          # a second Payer is Payer (2) in the table
    blank = [bool(re.fullmatch(r'column [0-9]+', h)) for h in raw]

    def reprint(row):
        r = [c[0].strip().lower() for c in row]
        return all((r[i] if i < len(r) else '') in (('',) if blank[i] else (raw[i], names[i])) for i in range(len(raw)))
    return reprint


def header_faults(rh, every):
    """How many raw headers read as a cell of a patient's line: a date, five or more digits, a comma or semicolon
    with a word that isn't a header word or isn't in a to z, an email, phone, SSN, link or IP shape, or a value that turns up again in its own
    column below (a header printed again on a later page doesn't count). A header row in which fewer than two
    headers, or fewer than half of those with a letter in them, hold a word that names a column counts as one, since a
    patient's line can hold one such word (claim) among names. Written apart from the de-identifier's own test, so a fault there can't hide one here."""
    raw = [h.strip().lower() for h in rh]
    names = [re.sub(r' \([0-9]+\)$', '', h) for h in raw]          # a second Payer is Payer (2) in the table
    blank = [bool(re.fullmatch(r'column [0-9]+', h)) for h in raw]
    reprint = header_copy(rh)
    body = [[c[0].strip().lower() for c in row] for row in every if not reprint(row)]
    n = sum(1 for i, h in enumerate(names) if h and not blank[i] and (
        re.search(r'[0-9]{5}', h) or HEADER_DATES.search(h) or HEADER_STREET.search(h)
        or any(p.search(h) for p in PATTERNS.values())
        or (re.search('[,;]', h) and (re.search(r'[^\W\d_]', re.sub('[a-z]', '', h))
                                      or any(w not in COMMA_WORDS for w in header_words(rh[i]))))
        or any(i < len(r) and r[i] == h for r in body)))
    shown = [i for i in range(len(rh)) if names[i] and not blank[i] and any(ch.isalpha() for ch in names[i])]
    named = sum(1 for i in shown if set(header_words(rh[i])) & HEADER_TERMS)
    return n + (0 if named >= 2 and 2 * named >= len(shown) else 1)


def neutral_sheet(data):
    """The same workbook with every sheet renamed, in order, Sheet1, Sheet2 and so on (the one read may not be the
    first, when the first is hidden)."""
    src, buf = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
    k = [0]

    def renamed(m):
        k[0] += 1
        return m.group(1) + b'"Sheet%d"' % k[0]
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as out:
        for info in src.infolist():
            b = src.read(info.filename)
            if info.filename == 'xl/workbook.xml':
                b = re.sub(rb'(<(?:[A-Za-z0-9_]+:)?sheet\b[^>]*?\bname\s*=\s*)(?:"[^"]*"|\'[^\']*\')', renamed, b)
            out.writestr(info, b)
    return buf.getvalue()


def leak_check(name, data, deid_csv, record=None, seed=None, visit_map=None):
    """Returns (passed, report lines). Report lines hold counts and column headers only. With the record and the
    seed the copy was made with, it also checks that neither depends on the file name or holds the sheet name."""
    rh, every = raw_table(name, data)
    n = header_faults(rh, every)
    if n:                                               # stop before any header is quoted in the report
        return False, ['FAIL (%d)  headers: the raw header row reads as a line of data, so nothing else was checked' % n]
    remit = is_835(data)
    sec = remit_secrets(data) if remit else None       # check 13 reads the raw segments itself
    reprint = header_copy(rh)
    copies = 0 if remit else sum(1 for r in every if reprint(r))
    every = every if remit else [r for r in every if not reprint(r)]   # the header printed again later is not a line
    copy = list(csv.reader(io.StringIO(deid_csv, newline='')))
    out = [[unseen_out(v) for v in r] for r in copy]
    oh, orows = out[0], out[1:]
    spaced = [[unseen_out(v, ' ') for v in r] for r in copy[1:]]     # the copy with those characters read as spaces

    # A data line fills at least half of the columns that most lines fill, and two or more cells, and when nine in ten
    # such lines have a coded visit number or a date, it has one too. Check 12 asks a different question of the rest.
    def has(c):
        return bool(c[0].strip()) or c[1] is not None
    busy = [i for i in range(len(rh)) if 2 * sum(1 for r in every if has(r[i])) > len(every)]

    def is_data(r):
        return sum(1 for c in r if has(c)) > 1 and 2 * sum(1 for i in busy if has(r[i])) >= len(busy)
    coded = [i for i, h in enumerate(rh) if h in oh and
             (lambda vals: bool(vals) and all(CODE_VALUE.match(v) for v in vals))(
                 [o[oh.index(h)].strip() for o in orows if oh.index(h) < len(o) and o[oh.index(h)].strip()])]
    dated = [i for i in range(len(rh)) if (lambda f: bool(f) and sum(1 for c in f if di.parse_date(c) is not None) >= 0.8 * len(f))(
        [r[i] for r in every if has(r[i])])]

    def visit_or_date(r):
        return any(has(r[i]) and not re.search(r'[ \t]', r[i][0].strip()) for i in coded) or \
            any(di.parse_date(r[i]) is not None for i in dated)
    lines = [r for r in every if is_data(r)]
    if lines and (coded or dated) and 10 * sum(1 for r in lines if visit_or_date(r)) >= 9 * len(lines):
        lines = [r for r in lines if visit_or_date(r)]       # nearly every line has one, so a line without is a footer
    if remit:
        lines = every                                        # every line read from an 835 is a service line
    in_lines = {id(x) for x in lines}                        # by identity, in one pass rather than one per line
    footers = [r for r in every if id(r) not in in_lines]
    body = lines
    paid = [i for i, h in enumerate(rh) if AMOUNT_ANYWHERE.search(h)]
    checks = []

    def check(label, failures, detail=''):
        checks.append((label, failures, detail))

    # 1. rows reconcile
    check('rows: every raw data row has one output row (raw %d, totals and footer lines left out %d, %soutput %d)'
          % (len(every), len(footers), 'copies of the header row left out %d, ' % copies if copies else '', len(orows)),
          0 if len(body) == len(orows) else abs(len(body) - len(orows)))

    # 1b. no CSV line holds more cells than the header row: the rest of such a line would sit under the wrong headers
    check('cells: no CSV line has more cells than its header row', wide_lines(data))

    # 2. headers: nothing that names a person-level field, and no other person's field beside a payer word
    def all_codes(j):
        vals = [o[j].strip() for o in orows if j < len(o) and o[j].strip()]
        return all(CODE_VALUE.match(v) or re.fullmatch(r'(19|20)[0-9]{2}|90\+|[0-9]{1,2}', v) for v in vals)
    bad_h = [h for j, h in enumerate(oh) if PERSON_HDR.search(h) and (not ALLOWED_HDR.search(h) or OTHER_HDR.search(h))
             and not amount_header(h) and not all_codes(j)]
    check('headers: no patient-level field kept in the clear (coded or year-only columns are fine)', len(bad_h), ', '.join(bad_h))

    # 3. raw values from every column that was NOT passed through verbatim must not reappear anywhere. Output rows
    # are reordered, so "passed through verbatim" compares the column's values as a bag, not row by row.
    def transformed(j):
        vals = [o[j].strip() for o in orows if j < len(o) and o[j].strip()]
        return bool(vals) and (sum(1 for v in vals if CODE_VALUE.match(v)) >= 0.9 * len(vals) or
                               all(re.fullmatch(r'(19|20)[0-9]{2}|90\+|[0-9]{1,2}', v) for v in vals))
    kept_same = {h for h in rh if h in oh and not transformed(oh.index(h))}
    # A value shaped like an amount counts too (a visit number another program saved as 95005.0). A real amount that
    # turns up again in the copy is in a kept column of a data line, which kept_vals leaves out.
    kept_vals = {r[i][0].strip().lower() for i, h in enumerate(rh) if h in kept_same for r in body}
    kept_tokens = {t for v in kept_vals for t in TOKEN.findall(v)}
    secret, secret_tokens = set(), set()
    for i, h in enumerate(rh):
        for r in body + footers:                        # a footer's text is removed from every column, kept or not
            if h in kept_same and r not in footers:
                continue
            v = r[i][0].strip().lower()
            if len(v) >= 3 and v not in kept_vals and not re.fullmatch(r'-?[0-9]{1,4}', v):
                secret.add(v)
                secret_tokens |= {t for t in TOKEN.findall(v) if t not in kept_tokens and not re.fullmatch(r'(19|20)[0-9]{2}', t)}
    hits = 0
    cols_hit = set()
    for o in orows:
        for j, cell in enumerate(o):
            c = TOKENS.sub(' ', cell).strip().lower()
            if c and (c in secret or any(t in secret_tokens for t in TOKEN.findall(c))):
                hits += 1
                cols_hit.add(oh[j] if j < len(oh) else '?')
    check('raw values from removed, coded or date columns: none reappear (%s values, %s word and number pieces checked)'
          % (format(len(secret), ','), format(len(secret_tokens), ',')), hits, ', '.join(sorted(cols_hit)))

    # 4. patterns in every output cell (amount columns may hold plain money)
    for label, pat in PATTERNS.items():
        n, cols = 0, set()
        for o in orows:
            for j, cell in enumerate(o):
                if cell and not MONEY.match(cell.strip()) and pat.search(cell):
                    n += 1
                    cols.add(oh[j] if j < len(oh) else '?')
        check('patterns: no %s in any cell' % label, n, ', '.join(sorted(cols)))
    n, cols = 0, set()
    for o in orows:
        for j, cell in enumerate(o):
            h = oh[j] if j < len(oh) else ''
            if cell and not amount_header(h) and LONG_INT.search(cell):
                n += 1
                cols.add(h)
    check('patterns: no number of 6 or more digits outside amount columns', n, ', '.join(sorted(cols)))

    # 4b. the same patterns in each kept raw cell that held characters that show nothing, read both ways where one sat
    # between two others (cut_views): what they find in any reading must not reach that column of the copy, so such a
    # character beside a date or a number (7<zero-width space>03/14/1962) can't hide it from check 4. Such a cell never
    # counts as an amount, since one could have run a number into an amount (5125550134<zero-width space>.50), so
    # every run of six or more digits in it is looked for, whatever follows it. A cell with such characters in more
    # than MOST_CUTS places between two others fails.
    n, cols, too_many, many_cols = 0, set(), 0, set()
    for i, h in enumerate(rh):
        if h not in oh:
            continue
        j, found = oh.index(h), set()
        for r in body:
            cell = r[i]
            if len(cell) < 4:
                continue
            views = cut_views(cell)
            if views is None:
                too_many += 1
                many_cols.add(h)
                continue
            for view, src in views:
                for pat in HELD_PATTERNS:
                    for m in pat.finditer(view):
                        real = [src[p] for p in range(m.start(), m.end()) if src[p] >= 0]
                        if real:
                            found.add(cell[0][real[0]:real[-1] + 1].strip().lower())
        found.discard('')
        lengths = {len(f) for f in found}
        bad = sum(1 for o in orows if j < len(o) and holds_any(o[j].lower(), found, lengths)) if found else 0
        if bad:
            n += bad
            cols.add(h)
    check('patterns: none beside a character that shows nothing in a kept raw cell, read both ways', n,
          ', '.join(sorted(cols)))
    check('patterns: no kept raw cell holds too many characters that show nothing to read', too_many,
          ', '.join(sorted(many_cols)))

    # 5. columns that held dates in the raw file now hold a 4-digit year or nothing
    n, cols = 0, set()
    for i, h in enumerate(rh):
        filled = [r[i] for r in body if not di.is_blank(r[i])]
        if h not in oh or not filled:
            continue
        if sum(1 for c in filled if di.parse_date(c) is not None) < 0.8 * len(filled):
            continue
        j = oh.index(h)
        for o in orows:
            v = o[j].strip() if j < len(o) else ''
            if v and not (re.fullmatch(r'(19|20)[0-9]{2}', v)):
                n += 1
                cols.add(h)
    check('dates: every date column holds a year only', n, ', '.join(sorted(cols)))

    # 6. a kept column must not look like an identifier (many distinct long numbers). A five-digit value in a column
    # named for procedure codes is a CPT code, and so is a code an 835's own service lines hold.
    n, cols = 0, []
    codes = sec['codes'] if remit else set()
    for j, h in enumerate(oh):
        vals = [o[j].strip() for o in orows if j < len(o) and o[j].strip()]
        if len(vals) < 20 or amount_header(h):
            continue
        ws = set(header_words(h))                       # CPT, Proc Code, HCPCS: no other word
        proc = bool(ws & PROC_WORDS) and ws <= PROC_WORDS | {'code', 'codes', 'cd', 'cds'}
        idlike = [v for v in vals if re.fullmatch(r'[A-Za-z]{0,3}-?[0-9]{5,}', v) and not CODE_VALUE.match(v)
                  and v not in codes and not (proc and re.fullmatch(r'[0-9]{5}', v))]
        if len(idlike) >= 0.5 * len(vals) and len(set(idlike)) >= 0.3 * len(idlike):
            n += 1
            cols.append(h)
    check('identifiers: no kept column looks like a list of account, encounter or member numbers', n, ', '.join(cols))

    # 6b. a column of reason or remark codes holds code-shaped words and nothing else: no typed note, no name
    n, cols = 0, []
    for j, h in enumerate(oh):
        ws = set(header_words(h))
        if not (ws & REASON_WORDS and ws & CODE_HDR_WORDS) or ws & DESC_WORDS:
            continue
        bad = sum(1 for o in orows if j < len(o) and any(not REASON_CODE.match(w) for w in o[j].split()))
        if bad:
            n += bad
            cols.append(h)
    check('codes: a reason or remark code column holds codes only', n, ', '.join(cols))

    # 7. ages over 89
    n = 0
    for j, h in enumerate(oh):
        if re.search(r'\bage\b', h, re.I):
            n += sum(1 for o in orows if j < len(o) and o[j].strip().isdigit() and int(o[j]) > 89)
    check('ages: none over 89 (shown as 90+)', n)

    # 8. person-name words from removed name-like columns don't appear in kept text
    name_cols = [i for i, h in enumerate(rh) if re.search(r'name|patient|guarantor|insured|subscriber|holder|responsible', h, re.I)
                 and (not ALLOWED_HDR.search(h) or OTHER_HDR.search(h)) and h not in kept_same]
    words = set()
    for i in name_cols:
        for r in body:
            for t in both_ways(r[i]):
                words |= {w for w in re.findall(r'[a-z]{3,}', t.lower())}
    kept_words = {w for v in kept_vals for w in re.findall(r'[a-z]{3,}', v)}
    words -= kept_words
    n = 0
    if words:
        for o, sp in zip(orows, spaced):
            for cell, other in zip(o, sp):
                if any(w in words for t in {cell, other} for w in re.findall(r'[a-z]{3,}', TOKENS.sub(' ', t).lower())):
                    n += 1
    check('names: no word from a removed name column appears (%s words checked)' % format(len(words), ','), n)

    # 8b. no full name from a raw column of names, on any row, appears anywhere in the copy: two words of one row's
    # names (First Name and Last Name together) anywhere in one cell. Nothing is subtracted for words that also sit
    # in kept columns.
    joins = {'of', 'and', 'the', 'de', 'del', 'la', 'las', 'los', 'le', 'van', 'der', 'von', 'du', 'da', 'di', 'dos', 'das', 'y', 'et'}

    def name_tokens(text):
        return set(re.findall(r'[^\W\d_]{2,}', unicodedata.normalize('NFC', TOKENS.sub(' ', text)).lower()))

    def name_parts(text):
        # a joining word counts at the end of its comma part, or when its part holds nothing else (Das, Van Le), not
        # when it leads into another word (De La Zorvia)
        out = set()
        for part in text.split(','):
            ws = re.findall(r'[^\W\d_]{2,}', unicodedata.normalize('NFC', part).lower())
            out |= {w for k, w in enumerate(ws) if w not in joins or k == len(ws) - 1 or all(x in joins for x in ws)}
        return out
    person_cols = [i for i, h in enumerate(rh) if name_column(h) and h not in kept_same]
    people = set()                                      # (words, whether two joining words together count)
    too_cut = 0
    for r in every:
        texts = [t for i in person_cols for t in both_ways(r[i])]
        pieces = [cut_pieces(r[i]) for i in person_cols]
        too_cut += sum(1 for ps in pieces if ps is None)
        cut = frozenset(w for ps in pieces for p in ps or () for w in name_tokens(p) if w not in joins)
        ws = frozenset(w for t in texts for w in name_parts(t)) | cut
        if len(ws) >= 2:
            people.add((ws, True))
        else:                                           # too few counted words (Van Zorvia): all its words, but two
            ws = frozenset(w for t in texts for w in name_tokens(t)) | cut     # joining words never pair
            if len(ws) >= 2:
                people.add((ws, False))
    people = list(people)
    owner = {}
    for k, (ws, _) in enumerate(people):
        for w in ws:
            owner.setdefault(w, set()).add(k)
    # A word of the copy that no kept cell of the raw file holds, read with those characters as spaces, could be two
    # words of a name that taking one out from between them ran together (PriyaQuorvel), even where a name column
    # holds the same two words run together the same way.
    raw_words = {t for i, h in enumerate(rh) if h in kept_same for r in body for t in name_tokens(both_ways(r[i])[-1])}

    def run_together(t):
        """Whether t is two or more words of one row's names run together, not joining words alone."""
        spelled = [{} for _ in range(len(t) + 1)]      # spelled[p]: {row: a word that isn't a joining word spells t[:p]}
        for p in range(len(t) - 1):
            if p and not spelled[p]:
                continue
            for q in range(p + 2, len(t) + 1):
                rows = owner.get(t[p:q])
                if not rows:
                    continue
                plain = t[p:q] not in joins
                for k in (rows if not p else rows & spelled[p].keys()):
                    before = spelled[p].get(k, False)
                    if p and q == len(t):
                        if plain or before or people[k][1]:
                            return True
                    elif q < len(t):
                        spelled[q][k] = spelled[q].get(k, False) or plain or before
        return False
    n = 0
    for o, sp in zip(orows, spaced):
        for cell, other in zip(o, sp):
            tokens = name_tokens(cell)
            seen = {}
            for w in tokens | (name_tokens(other) if other != cell else set()):
                for k in owner.get(w, ()):
                    seen.setdefault(k, set()).add(w)
            # two counted words of one row's names in one cell, read either way, not two joining words alone under the
            # fallback, or such words run together
            if any(len(ws) >= 2 and (people[k][1] or ws - joins) for k, ws in seen.items()) or \
                    any(run_together(t) for t in tokens if t not in raw_words):
                n += 1
    check('names: no full name from a raw column of names appears anywhere in the copy (%s names checked)'
          % format(len(people), ','), n)
    check('names: no name cell holds too many characters that show nothing to read every way', too_cut)

    # 9. a kept payer cell that says self pay holds nothing more, such as a guarantor's name
    n, cols = 0, set()
    for j, h in enumerate(oh):
        if PAYER_HDR.search(h):
            for o in orows:
                v = o[j] if j < len(o) else ''
                if SELF_PAY_CELL.search(v) and not SELF_PAY_ONLY.match(v):
                    n += 1
                    cols.add(h)
    check('self-pay: no kept payer cell that says self pay holds more words', n, ', '.join(sorted(cols)))

    # 12. no line left out as a total or footer looks like a real line: one holding a date and an amount, as a
    # payment line does, or one filling at least half of the columns most lines fill. Either stops the run, so a real
    # line can't be dropped from a released copy without a person looking.
    n = sum(1 for r in footers if sum(1 for c in r if has(c)) > 1 and (
        (any(di.parse_date(r[i]) is not None for i in dated)
         and any(MONEY.match(r[i][0].strip()) or re.fullmatch(r'-?[0-9]+', r[i][0].strip()) for i in paid))
        or 2 * sum(1 for i in busy if has(r[i])) >= len(busy)))
    check('left out: no line left out as a total or footer holds a date and an amount or fills most columns', n)

    # 13. an 835's raw segments, read again apart from the de-identifier's reader (remit_secrets): no name word of a
    # patient or insured, no two words of one such name in one cell, no claim, member, check or reference number, and
    # one copy row per service line, or per claim with none
    if remit:
        owner, first = {}, {}                          # by word: the people it names; by first word: long numbers
        for p, ws in enumerate(sec['people']):
            for w in ws:
                owner.setdefault(w, []).append(p)
        for x in sec['long_ids']:
            first.setdefault(x.split(' ')[0], []).append(' %s ' % x)
        n = m = k = 0
        for o, sp in zip(orows, spaced):
            for cell, other in zip(o, sp):
                toks = remit_tokens(cell) | remit_tokens(other)
                if toks & sec['words']:
                    n += 1
                seen = {}
                for w in toks:
                    for p in owner.get(w, ()):
                        seen[p] = seen.get(p, 0) + 1
                if any(c >= 2 for c in seen.values()):
                    m += 1
                joined = ' %s ' % ' '.join(remit_tokens(cell, keep_order=True))
                if toks & sec['ids'] or any(x in joined for w in toks for x in first.get(w, ())):
                    k += 1
        check('remittance file: no name word of a patient or insured from its NM1 segments appears (%s words checked)'
              % format(len(sec['words']), ','), n)
        check('remittance file: no two words of one patient\'s or insured\'s name share a cell (%s names whose words '
              'the copy may hold elsewhere checked)' % format(len(sec['people']), ','), m)
        check('remittance file: no claim, member, check or reference number from its segments appears (%s checked)'
              % format(len(sec['ids']) + len(sec['long_ids']), ','), k)
        check('remittance file: one copy row per service line, or per claim with none, and at least one (raw %d, copy %d)'
              % (sec['rows'], len(orows)), abs(sec['rows'] - len(orows)) + (sec['rows'] == 0))
        check('remittance file: every transaction is an 835, and every ISA has the first one\'s separators', sec['odd'])
    else:
        check('remittance file: not an 835, so no segment checks', 0)

    if record is not None:
        # 10. the copy and the record are the same whatever the raw file is called
        neutral = di.run('export.xlsx' if data[:2] == b'PK' else 'export.csv', data, None, seed, visit_map)
        same = (next(v for k, v in neutral.items() if k.endswith('-deidentified.csv')) == deid_csv and
                next(v for k, v in neutral.items() if k.endswith('-deid-record.txt')) == record)
        check('file name: the copy and the record are the same whatever the raw file is called', 0 if same else 1)
        # 11. the same whatever the sheets are called
        if data[:2] == b'PK':
            other = di.run('export.xlsx', neutral_sheet(data), None, seed, visit_map)
            same = (next(v for k, v in other.items() if k.endswith('-deidentified.csv')) == deid_csv and
                    next(v for k, v in other.items() if k.endswith('-deid-record.txt')) == record)
            check('sheet name: the copy and the record are the same whatever the sheets are called', 0 if same else 1)
        else:
            check('sheet name: not an Excel file, so no sheet name', 0)

    passed = all(f == 0 for _, f, _ in checks)
    lines = ['%s  %s%s' % ('PASS' if f == 0 else 'FAIL (%s)' % format(f, ','), label,
                           (' [columns: %s]' % d) if f and d else '') for label, f, d in checks]
    return passed, lines


# ---------- the run ----------
def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


safe_label = di.safe_label                             # only words from a short fixed list survive


def period_months(stem):
    ds = re.findall(r'([0-9]{1,2})[-/.]([0-9]{1,2})[-/.]([0-9]{4})', stem)
    if len(ds) >= 2:
        try:
            a, b = [datetime(int(y), int(m), int(d)) for m, d, y in ds[:2]]
        except ValueError:                              # day-first or impossible dates: just say unknown
            return None
        return round(((b - a).days + 1) / 30.4375, 1)
    return None


def notify(msg):
    if sys.platform == 'darwin':
        subprocess.run(['osascript', '-e', 'display notification "%s" with title "De-identifier"' % msg.replace('"', "'")],
                       capture_output=True)


def log(paths, line):
    with open(paths['log'], 'a') as f:
        f.write('%s  %s\n' % (now(), line))


def folders(root, outbox):
    p = dict(root=root, inbox=root / 'inbox', keys=root / 'keys-for-practice', quarantine=root / 'quarantine',
             gate=root / 'ARMED', log=root / 'deid-watch.log', outbox=outbox)
    for k in ('root', 'inbox', 'keys', 'quarantine'):
        p[k].mkdir(parents=True, exist_ok=True)
        os.chmod(p[k], 0o700)
    outbox.mkdir(parents=True, exist_ok=True)
    return p


def atomic_write(path, text):
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(text)
    os.replace(tmp, path)


def process(p, f, seed=None, visit_map=None, linked=0):
    data = f.read_bytes()
    stem = re.sub(r'\.(csv|xlsx|txt|835|edi|era|x12|rmt)$', '', f.name, flags=re.I)
    run_id = datetime.now().strftime('%Y%m%d-%H%M%S')
    base, n = 'deid-%s-%s' % (run_id, safe_label(stem)), 1
    while any((d / (base + suffix)).exists() for d, suffix in ((p['keys'], '-visit-code-key.csv'),
               (p['outbox'], '-deidentified.csv'), (p['outbox'], '-BLOCKED.txt'))) or (p['quarantine'] / base).exists():
        n += 1                                          # two files in the same second never share a name
        base = 'deid-%s-%d-%s' % (run_id, n, safe_label(stem))
    sha = hashlib.sha256(data).hexdigest()
    tool_sha = hashlib.sha256((HERE / 'deidentify.py').read_bytes()).hexdigest()
    seed = secrets.randbits(32) if seed is None else seed      # the leak check re-runs with it under a neutral name
    try:
        files = di.run(f.name, data, None, seed, visit_map)
        deid = next(v for k, v in files.items() if k.endswith('-deidentified.csv'))
        rec = next(v for k, v in files.items() if k.endswith('-deid-record.txt'))
        key = next(v for k, v in files.items() if k.endswith('-visit-code-key.csv'))
        passed, lines = leak_check(f.name, data, deid, rec, seed, visit_map)
        err = None
    except di.Stopped as e:         # a fixed text, or one with a row number, which quotes no cell
        passed, lines, err = False, ['FAIL  %s: %s' % ('headers' if isinstance(e, di.NoHeaderRow) else 'file',
                                                       di.stop_text(e))], e
    except Exception as e:          # never print the exception text: a parser error can quote a cell
        passed, lines, err = False, ['FAIL  the de-identifier or the leak check stopped (%s)' % type(e).__name__], e
    months = period_months(stem)
    report = ['Leak check: %s' % ('PASSED, copy released' if passed else 'BLOCKED, nothing released'),
              'Run: %s, %s' % (run_id, base),
              'Tools: deid_watch %s, deidentify %s (sha256 %s)' % (WATCH_VERSION, di.VERSION, tool_sha[:16]),
              'Raw file sha256 (for the configuration record, not reversible): %s' % sha[:16],
              'Report period: %s months' % (months if months else 'unknown'),
              'Visit codes: %s' % ('shared with %d other file(s) scrubbed in this run, so rows can be matched' % linked
                                   if linked else 'this file only'),
              ''] + lines + ['', 'This report holds counts and column headers only, never a cell value.']
    text = '\n'.join(report) + '\n'
    if passed:
        atomic_write(p['keys'] / (base + '-visit-code-key.csv'), key)
        os.chmod(p['keys'] / (base + '-visit-code-key.csv'), 0o600)
        atomic_write(p['outbox'] / (base + '-deidentified.csv'), deid)
        atomic_write(p['outbox'] / (base + '-deid-record.txt'), rec)
        atomic_write(p['outbox'] / (base + '-leak-check.txt'), text)
        f.unlink()
        log(p, 'PASS %s: copy released, key kept for the practice, raw file deleted' % base)
        notify('Scrub passed. De-identified copy is in the outbox; key is in keys-for-practice.')
    else:
        q = p['quarantine'] / base
        q.mkdir(parents=True, exist_ok=True)
        os.chmod(q, 0o700)
        shutil.move(str(f), str(q / f.name))
        if err is None:
            atomic_write(q / (base + '-deidentified.csv'), deid)
            atomic_write(q / (base + '-visit-code-key.csv'), key)
        atomic_write(q / (base + '-leak-check.txt'), text)
        atomic_write(p['outbox'] / (base + '-BLOCKED.txt'), text)
        log(p, 'BLOCKED %s: raw file and outputs moved to quarantine' % base)
        notify('Scrub BLOCKED. Nothing was released. Open quarantine in PHI-Work.')
    return passed, base


VISIT_HEAD = set('enc encounter visit claim clm ticket invoice inv'.split())
PATIENT_HEAD = set('mrn chart acct account member patient pt subscriber policy person guarantor'.split())


def run_once(p, seed=None, settle=SETTLE_SECONDS):
    if not p['gate'].exists():
        waiting = sorted('%s|%d' % (f.name, f.stat().st_mtime) for f in p['inbox'].iterdir()
                         if f.is_file() and not PARTIAL.search(f.name))
        seen = p['root'] / '.not-armed-seen'
        before = set(seen.read_text().splitlines()) if seen.exists() else set()
        if set(waiting) - before:                       # say it once per file, not every minute
            log(p, 'NOT ARMED: %d file(s) left untouched in the inbox (no Readiness Notice on file)' % len(waiting))
            notify('Not armed: no Readiness Notice on file, so the file was left untouched.')
        seen.write_text('\n'.join(waiting))
        return []
    if time.time() - p['inbox'].stat().st_mtime < settle:
        return []                                       # a file just landed: wait, so files moved in together run together
    ready = []
    for f in sorted(p['inbox'].iterdir()):
        if not f.is_file() or PARTIAL.search(f.name):
            continue
        if not OK_EXT.search(f.name):
            log(p, 'SKIPPED a file that is not .csv, .xlsx, .txt or an 835 (.835, .edi, .era, .x12, .rmt)')
            continue
        if time.time() - f.stat().st_mtime < settle:
            continue                                    # still downloading; launchd runs again
        ready.append(f)
    # Files that land together and share a visit column header get the same visit codes, so a denial report and a
    # payment report from one practice can be matched line by line. The codes stay random, and each key stays here.
    heads = {}
    if len(ready) > 1:
        for f in ready:
            try:
                heads[f] = di.visit_values(f.read_bytes())
            except Exception:                           # an unreadable file is scrubbed alone, and blocked there
                heads[f] = (None, [])
    groups = {}
    for f, (h, vals) in heads.items():
        if h is not None:                               # Enc# and Enc # are one header
            ws = set(header_words(h))
            if ws & VISIT_HEAD and not ws & PATIENT_HEAD:   # a visit or claim number, never a patient-level one (MRN)
                groups.setdefault(re.sub(r'[^a-z0-9]', '', h.lower()), []).append(f)
    shared = {}
    for h, fs in groups.items():
        if len(fs) > 1:
            vm = di.shared_visit_map([v for f in fs for v in heads[f][1]], seed)   # no seed: the system's random source
            for f in fs:
                shared[f] = (vm, len(fs) - 1)
    done = []
    for f in ready:
        vm, linked = shared.get(f, (None, 0))
        done.append(process(p, f, seed, vm, linked))
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=['run-once', 'status'])
    ap.add_argument('--root', default=str(Path.home() / 'PHI-Work'))
    ap.add_argument('--outbox', default=str(Path.home() / 'Serious-AI' / 'deid-outbox'))
    ap.add_argument('--settle', type=int, default=SETTLE_SECONDS)
    a = ap.parse_args(argv)
    p = folders(Path(a.root).expanduser(), Path(a.outbox).expanduser())
    if a.command == 'status':
        print('armed: %s' % (p['gate'].read_text().strip() if p['gate'].exists() else 'NO (create %s)' % p['gate']))
        print('inbox files waiting: %d' % sum(1 for f in p['inbox'].iterdir() if f.is_file()))
        print('keys waiting to go back to the practice: %d' % sum(1 for f in p['keys'].iterdir() if f.is_file()))
        print('quarantined runs: %d' % sum(1 for f in p['quarantine'].iterdir() if f.is_dir()))
        if p['log'].exists():
            print('last log lines:\n' + ''.join(p['log'].read_text().splitlines(True)[-5:]))
        return
    for passed, base in run_once(p, settle=a.settle):
        print('%s %s' % ('PASS' if passed else 'BLOCKED', base))


if __name__ == '__main__':
    main()
