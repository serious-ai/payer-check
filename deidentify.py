#!/usr/bin/env python3
"""De-identifier: turns a practice's billing export into a HIPAA Safe Harbor copy (45 CFR 164.514(b)(2)),
on the practice's own computer.

    python3 deidentify.py "CPT Payment Report.xlsx" --out deidentified

Reads a CSV or an Excel (.xlsx) export (its first visible sheet), or an X12 835 remittance file (an ERA, read as one
line per service line under fixed headers, its reference numbers, addresses and bank details never read), and writes
three files:
  <label>-deidentified.csv     the copy that can be shared
  <label>-deid-record.txt      what was done to every row and column, and the 18 Safe Harbor identifiers checked
  <label>-visit-code-key.csv   original numbers and their visit codes. Keep it at the practice, never send it.
<label> keeps only words from a fixed list (cpt, payment, report and the like), or is export, and the record leaves
out the file and sheet names, since either can hold a patient's name. It stops, quoting no cell, when the file can't be
read, when the row it would take as the headers reads like a line of data, or when a CSV line has more filled cells
than the header row, since its values could sit under the wrong headers. A copy of the header row printed again
further down is left out and counted.

Lines with only one cell filled are left out, and so are lines that fill fewer than half of the columns more than
half the lines fill: totals and footers. When nine in ten of the other lines have a visit number with no space in it
or a readable date, a line with neither is left out too. Each column is handled by its
header, then checked by its contents:
  - Account, encounter, claim, member and similar numbers become random visit codes (164.514(c)): a code is not
    made from anything about the patient, and the key never leaves the practice.
  - Every date becomes its year. When a service date and a payment date sit side by side, the days between them
    are worked out first and added as a column, and the payment date is dropped: a payment year beside the gap
    could narrow down the service date.
  - Names, addresses, phone numbers, birth dates and other direct identifiers are dropped, and so is another person
    named beside a payer word (Insurance Guarantor, Ins Insured).
  - Free text is dropped: any header with a word like note, comment, memo, message, narrative, reason, description,
    remark, response, action or info, a bare Plan (a care plan) unless a payer, name, type, ID or amount word sits
    beside it, and a care, treatment, behavioral or payment plan. These rules come before the provider and payer
    rules, so Provider Comments and Insurance Notes drop too. A reason or remark header with a code word in it (Reason
    Code, Remark Codes, Rsn Cds/Remarks) holds codes, not text: it stays, and every word in a cell that isn't shaped
    like a code (CO-16, N290, MA130) is removed, and bare numbers go too in a cell that had other words. A column it
    doesn't otherwise recognize stays when every filled cell
    is yes, no, y, n, true, false, open or closed (Still open?), or when every filled cell is a few status words with no
    digit from two fixed lists, with at least one from the stand-alone list, whose words are on none of the US Census
    name lists (1990 and 2000 surnames, 1990 given names), as in Open Balance, Not in Ins Aging or Partially Paid, or
    a fixed phrase (On Hold, Past Due, N/A, Zero Balance). A cell that is only yes, no, y, n, true or false drops it. Any other column the header rules keep drops as free text too
    when at least half its cells read as typed in lowercase (and, in a payer or provider column, most cells differ),
    or from 20 rows when most of its cells differ and average over 25 characters.
  - Amounts, codes, payer and provider names are kept. Any dates, phone numbers, emails or long numbers typed inside
    them are replaced, and in a payer column (and text kept by hand) so are a street address with a house number and
    a street word, and a PO box. Up to six capitalized words after a person label and a colon (Patient:, Name:,
    Signature: Jane M. Doe) become [name], and so do two words of one row's names from the file's name columns side
    by side or with a middle name between (DOE JANE), on any row. First and last name columns pair up. A payer cell that says self pay and holds more words (a guarantor's name)
    becomes Self pay, though Self Funded, Self-Insured, Self Administered and Cash Balance plans stay. Any other name
    typed into a kept column stays, a single word of a name included.
  - Columns it doesn't recognize are dropped too, and the record names every dropped column. Use --keep to keep
    one. A column kept by hand over a default drop loses numbers of 4 or 5 digits and is checked for names. When the
    file has a column of names (the patient's, or a guarantor's, relative's or other person's, Guarantor 2 too) with
    a name word in its header or at least one cell that holds more than flags (Y, No, Self, Mother), each word of
    two or more letters of every name in those columns, from any row, becomes [name], in any alphabet. A capitalized
    full name (Jane Doe, Doe, Jane, Jane Q. Doe, J. Doe, Dr. Doe) becomes [name] too, and so does any other word with
    a capital in it except a sentence's first word when only its first letter is a capital, unless the column's header
    names a payer or a code and its description, such as Payer Desc or CPT Description. The record says which checks
    ran and counts what was replaced. A name in lowercase, a single name opening a sentence, or a name in a script
    without capitals can still get through.

Standard library only, Python 3.9 or newer. deidentify.html does the same thing in a browser, line for line,
and tests/test_deidentify.py requires both to write byte-identical files from the same input. The one exception is
run's visit_map, which only the watched folder (deid_watch.py) uses, to give files scrubbed together the same visit
codes; the page scrubs one file at a time.
"""
import argparse, csv, datetime, io, math, re, secrets, sys, unicodedata, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

VERSION = '0.5.3'

# ---------- header words ----------
W = lambda s: set(s.split())
DROP = W('ssn social dob birth birthdate bday address addr street city zip zipcode postal phone tel telephone fax '
         'email mail mailing mobile cell url website ip license lic vehicle vin plate device serial photo picture '
         'image biometric fingerprint face birthday born')
AGE = W('age')
DATE = W('date dt dte dos admit admission discharge death dod expiration posted')
DATE_RANGE = W('from thru through')          # a date only beside a service word
SERVICE = W('service svc srv dos')
NAME_KEEP = W('facility location loc clinic site department dept practice')
PROVIDER = W('provider prov rendering referring attending ordering supervising doctor physician dr npi clinician '
             'practitioner md staff user operator')
ID_SUFFIX = W('id num nbr number no key identifier')
ID_SUFFIX_EXCEPT = W('amt amount total balance bal charge charges units unit qty count cnt days cpt hcpcs code mod '
                     'modifier icd dx pos npi carc rarc')
ID = W('enc encounter visit acct account claim clm mrn chart member subscriber policy group grp auth authorization '
       'ticket invoice inv icn tcn dcn control trace check chk eft ref reference person case episode accession '
       'specimen rx prescription batch transaction trans')
ID_EXCEPT = W('status type reason desc description category source class level count cnt')
AMOUNT = W('amt amount amounts charge charges chg billed allowed alwd allow approved aprv appr paid pay payment '
           'payments pmt balance bal adj adjustment adjustments price fee fees copay coins coinsurance deductible ded '
           'writeoff wo total units unit qty quantity resp responsibility days count cnt rvu rate expected variance')
PAYER = W('payer payor insurance ins carrier plan fin financial class product network contract lob')
NAME = W('name patient pt guarantor insured responsible party first last middle mi fname lname relative spouse '
         'mother father employer emergency contact kin holder policyholder surname')
PERSON = W('patient pt guarantor insured subscriber responsible party relative spouse mother father emergency contact kin '
           'holder policyholder')
OTHER_PERSON = W('guarantor insured subscriber holder policyholder responsible relative spouse mother father emergency '
                 'contact kin')                  # beside a payer word, a person other than the patient: Insurance Guarantor
FREETEXT = W('note notes nte comment comments cmt cmts cmnt memo memos message messages msg text narrative reason '
             'reasons rsn desc descr descrip description descriptions remark remarks rmk explanation explain instruction '
             'instructions complaint summary response responses action actions info information')
CODED_TEXT = W('reason reasons rsn remark remarks rmk')      # Reason Code, Remark Codes, Adj Reason Cd hold codes
MONEY = W('amt amount amounts total balance bal dollars')    # Adj Reason Cd Amt holds amounts, not codes
CODE_HEAD = W('code codes cd cds carc rarc')                  # beside a reason or remark word: Rsn Cds/Remarks
CODES_ONLY = 'reason or remark codes, other words removed'
FLAG_VALUES = W('yes no y n true false open closed')        # a column of these alone holds nothing about the patient
FLAG = 'a yes or no flag'
# A status column (Still open?: Open Balance, Not in Ins Aging): up to six words, no digit. Each cell is a whole phrase
# (STATUS_PHRASES) or holds a STATUS_WORDS word, none of them in the US Census surname lists (1990, 2000) or given-name
# lists (1990). STATUS_JOINS words can be names (In, Due, Balance, Zero), so they never make a cell alone, and yes, no,
# y, n, true and false alone are flags, not status words: a column mixing them with status words drops.
STATUS_WORDS = W('open closed aging aged paid unpaid pending denied appeal appealed settled active inactive voided outstanding resolved unresolved submitted resubmitted rebilled rejected accepted billed unbilled adjusted processed review reviewed writeoff written completed complete insurance partially collections')
STATUS_JOINS = W('not in ins on hold due past current full partial none no yes off balance void process zero write under')
STATUS_PHRASES = {'on hold', 'past due', 'n/a', 'zero balance', 'no balance', 'balance due', 'past due balance', 'in process', 'write off', 'write-off', 'patient balance'}
STATUS = 'status words only, such as Open Balance'
STATUS_CELL = re.compile(r'[A-Za-z]+(?:[ /&-]+[A-Za-z]+){0,5}\.?')


def status_cell(v):
    v = v.strip(' \t\r\n')
    if not STATUS_CELL.fullmatch(v):
        return False
    low = v.lower()
    low = re.sub(' *([/-]) *', r'\1', re.sub(' +', ' ', low[:-1] if low.endswith('.') else low))
    if low in STATUS_PHRASES:
        return True
    ws = re.split(r'[ /&-]+', low)
    return all(w in STATUS_WORDS or w in STATUS_JOINS for w in ws) and any(w in STATUS_WORDS for w in ws)


# a claim adjustment or remark code: CO-16, PR 1, OA23, N290, MA130, M15, B7, a bare group code (CO) or number (97)
# CO-16, PR 1, N290, MA130, B13: a group code, a known prefix (A B D M N P W Y MA) and 1 to 3 digits. Not 94F or F94.
CODE_TOKEN = re.compile(r'^(?:(?:CO|PR|OA|PI|CR)(?:[-: ]?(?:MA|[ABDMNPWY])?[0-9]{1,3})?|(?:MA|[ABDMNPWY])?[0-9]{1,3})$')
CODE_MARKS = '.:()[]*-'                                        # CO-16* and CO- 16 keep their codes
DESCRIBES = W('desc descr descrip description descriptions')
CODE_WORDS = W('cpt hcpcs proc procedure icd dx diagnosis diag drg ndc rev revenue mod modifier modifiers carc rarc sv it '
               'item service svc code codes tos pos')
PLAN_PAIR = (PAYER - W('plan')) | AMOUNT | ID | ID_SUFFIX | W('name code codes type health benefit benefits primary '
                                                               'secondary tertiary')
NAME_SOURCE = (NAME - W('employer')) | W('subscriber')       # the patient's name, and family or household names
CARE = W('care treatment therapy behavioral mental')
PAY_PLAN = W('payment pay pmt')                   # Payment Plan, Pay Plan: an arrangement with the patient
NOT_NAME = W('type status class category kind relationship rel employer')
NAME_HEAD = W('name fname lname nm surname')
NAME_ONLY = NAME_SOURCE | W('nm surname full given family maiden preferred legal nickname alias')
NOT_A_NAME = W('yes no true false none null unknown na self same other spouse mother father child son daughter parent '
               'guardian friend female male')     # flag and relationship words in a person column
CONNECTORS = W('of and the de del la las los le van der von du da di dos das y et')
SELF_PAY = W('self selfpay cash')
SELF_PAY_WHO, SELF_PAY_PAYS = W('private patient pt'), W('pay payment responsibility resp')
SELF_PAY_OK = SELF_PAY | SELF_PAY_WHO | SELF_PAY_PAYS | W('guarantor only')
SELF_FUNDED = W('funded insured insurance fund balance administered')    # after self or cash, a plan type: Self Funded, Cash Balance
LABEL_WORDS = W('cpt payment payments report charge charges remit remits era eras ar aging transaction transactions '
                'detail export billing claims claim denial denials collections production procedure summary ledger')
FOOTER = ('lines that fill fewer than half of the columns most lines fill, such as totals and printed-by lines, and '
          'lines with only one cell filled')
FREE_TEXT = 'free text, which can hold names'
NAME_FIELD = 'a name or person field'
DATEPART = W('month mo week wk day quarter qtr period')
ATTR = W('cpt hcpcs code codes proc procedure mod modifier modifiers icd dx diagnosis diag pos place location loc '
         'facility site clinic department dept specialty status carc rarc denial denied source type category item '
         'service svc sv it tos revenue rev drg ndc method mode flag level tier year')

PREFIXES = 'VKLMNPQRST'
DATE_FMTS = (re.compile(r'^([0-9]{1,2})[/-]([0-9]{1,2})[/-]([0-9]{4}|[0-9]{2})(?:[ T].*)?$'),     # month/day/year
             re.compile(r'^([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})(?:[ T].*)?$'))                     # year-month-day
NUMBER = re.compile(r'^-?\$?[0-9,]*\.?[0-9]+$')
A = re.ASCII
MON = r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?'
MONX = (r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|'
        r'oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?![a-z])\.?')        # a month word, not the start of a longer word
DATES_IN_TEXT = (r'(?<![a-z])' + MONX + r'[-/., ]{0,2}(?:(?:19|20)[0-9]{2}|(?:0?[1-9]|[12][0-9]|3[01])(?:st|nd|rd|th)?'
                 r'(?:[-/., ]{1,2}[0-9]{2}|[-/., ]{0,2}(?:19|20)[0-9]{2})?)(?![0-9])'
                 # Mar 4, Mar4, Mar/4/1962, March.4.1962, Mar 4th, 2026, Mar42026, March 1962: a day from 1 to 31 or a
                 # year, so a code after a month word stays (Oct 92134)
                 r'|(?<![-a-z0-9])[0-9]{1,2}(?:st|nd|rd|th)?(?: of)?[-/., ]{0,2}' + MONX + r'(?:[-/., ]{0,2}(?:[0-9]{4}|[0-9]{2})(?![0-9]))?'
                 # 4 Mar, 4-Mar-26, 4.Mar.1962, 4th of March 1962, 4MAR2026 (not CO-16 Mar, a code beside a month)
                 r'|(?<![0-9a-z])(?:19|20)[0-9]{2}[-/., ]{0,2}' + MONX + r'(?:[-/., ]{0,2}[0-9]{1,2}(?![0-9]))?'   # 2026 Mar, 2026Mar, 1962-Mar-04
                 r'|(?<![0-9a-z])(?:[0-9]{1,2}_[0-9]{1,2}_(?:19|20)[0-9]{2}|(?:19|20)[0-9]{2}_[0-9]{1,2}_[0-9]{1,2})(?![0-9a-z])'   # 2026_03_04
                 r'|\b(?:19|20)[0-9]{2} [0-9]{1,2} [0-9]{1,2}\b'                    # 1962 03 04
                 r'|\b' + MON + r' [0-9]{1,2}(?:st|nd|rd|th)?,? [0-9]{4}\b'        # Mar 4, 2026
                 r'|\b[0-9]{1,2}(?:st|nd|rd|th)?[- ]' + MON + r'[- ,]+(?:[0-9]{4}|[0-9]{2})\b'   # 4-Mar-2026, 4th March 2026
                 r'|\b[0-9]{1,2}' + MON + r'(?:[0-9]{4}|[0-9]{2})\b'                 # 4MAR2026
                 r'|\b' + MON + r'-[0-9]{1,2}-(?:[0-9]{4}|[0-9]{2})\b'               # Mar-4-2026
                 r'|\b[0-9]{1,2}\.[0-9]{1,2}\.(?:19|20)[0-9]{2}\b|\b[0-9]{1,2} [0-9]{1,2} (?:19|20)[0-9]{2}\b'   # 3.4.2026
                 r'|\b(?:19|20)[0-9]{2}\.[0-9]{1,2}\.[0-9]{1,2}\b'                   # 2026.03.04
                 r'|(?<![0-9.])(?:0?[1-9]|[12][0-9]|3[01])[-/.](?:0?[1-9]|[12][0-9]|3[01])[-/.](?:[0-9]{4}|[0-9]{2})(?![0-9]|\.[0-9])'   # 3.4.26, 3/4.2026 (not an IP)
                 r'|\b[0-9]{1,2}[/-][0-9]{1,2}[/-](?:[0-9]{4}|[0-9]{2})\b'          # 03/04/2026
                 r'|\b[0-9]{4}[/-][0-9]{1,2}[/-][0-9]{1,2}\b'                      # 2026-03-04, 2026/03/04
                 r'|\b' + MON + r' [0-9]{1,2}(?:st|nd|rd|th)?\b'                   # Mar 4
                 r'|\b[0-9]{1,2}/[0-9]{1,2}\b'                                     # 3/4
                 r'|\b[0-9]{8}\b')                                                 # 20260304
# a house number, up to four words and a street word (1234 Elm Street, 77 N Oak Ave Apt 4), or a PO box
STREET = (r"\b[0-9]{1,6}(?:-?[A-Za-z](?![A-Za-z])|[ \t]+1/2)?(?:[ \t]+(?:[NSEW]|NE|NW|SE|SW)\.?)?"
          r"(?:[ \t]+[A-Za-z0-9][A-Za-z0-9'.\-]*){1,4}?[ \t]+"
          r"(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|way|court|ct|place|pl|parkway|pkwy|highway|hwy|"
          r"circle|cir|terrace|ter|trail|trl|loop|plaza|plz|square|sq)\b\.?"
          r"(?:[ \t,]+(?:apt|apartment|unit|suite|ste|#)\.?[ \t]*[A-Za-z0-9\-]+)?"
          r"|\b(?:P\.?[ \t]*O\.?|Post[ \t]+Office)[ \t]+Box[ \t]+[0-9]+\b")
AMOUNT_LIKE = re.compile(r'^-?\$?[0-9,]*\.[0-9]+$|^-?\$[0-9,]+$|^-?[0-9]{1,3}(?:,[0-9]{3})+$|^-?[0-9]{1,5}$')
INLINE = ((re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', A), '[email]', 'emails'),
          (re.compile(r'(?:[Hh][Tt][Tt][Pp][Ss]?://|[Ww][Ww][Ww]\.)[^ \t\r\n]+', A), '[link]', 'web links'),
          (re.compile(r'\b[0-9]{3}-[0-9]{2}-[0-9]{4}\b', A), '[number]', 'social security numbers'),
          (re.compile(r'(?:\([0-9]{3}\) ?|\b[0-9]{3}[-. ])[0-9]{3}[-. ][0-9]{4}\b', A), '[phone]', 'phone numbers'),
          (re.compile(STREET, A | re.I), '[address]', 'street addresses'),
          (re.compile(DATES_IN_TEXT, A | re.I), '[date]', 'dates'),
          (re.compile(r'\b[0-9]{1,3}(?:\.[0-9]{1,3}){3}\b', A), '[number]', 'IP addresses'),
          (re.compile(r'(?<![0-9])[0-9]{6,}(?![0-9])', A), '[number]', 'long numbers'))   # beside letters too (M1234567)


LETTER = r'A-Za-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u024F'             # the Latin alphabet, accents included
UPPER, LOWER = r'A-Z\u00C0-\u00D6\u00D8-\u00DE\u0100-\u024F', r'a-z\u00DF-\u00F6\u00F8-\u00FF\u0100-\u024F'
PART = r'[%s][%s]+(?:[%s][%s]+)?' % (UPPER, LOWER, UPPER, LOWER)          # Doe, McDoe, DeShawn
CAP_WORD = r"(?:%s|[%s]'%s)(?:-%s)?" % (PART, UPPER, PART, PART)       # and O'Doe, Doe-Roe
INITIAL = r'(?:[%s]|Mr|Mrs|Ms|Dr)\.' % UPPER


def letter_ranges(cats=('L', 'M')):
    """Every letter and combining mark (or, with cats, every character of those categories) in this Python's Unicode
    tables, as regex ranges: a word is a run of them, in any alphabet. A letter added to Unicode after those tables
    reads as a gap between words."""
    out, start = [], None
    for cp in range(sys.maxunicode + 2):
        ok = cp <= sys.maxunicode and (unicodedata.category(chr(cp)) in cats or unicodedata.category(chr(cp))[0] in cats)
        if ok and start is None:
            start = cp
        elif not ok and start is not None:
            out.append('\\U%08X-\\U%08X' % (start, cp - 1) if cp - 1 > start else '\\U%08X' % start)
            start = None
    return ''.join(out)


LETTERS, CAPITALS = letter_ranges(), letter_ranges(('Lu', 'Lt'))   # the page uses \p{L}\p{M} and \p{Lu}\p{Lt}
NAME_WORD = re.compile('[%s]+' % LETTERS)
PERSON_LABELS = ['signature', 'signed by', 'signed', 'patient name', 'patient', 'pt', 'name', 'guarantor', 'parent',
                 'mother', 'father', 'guardian', 'spouse', 'insured', 'subscriber', 'responsible party']


def any_case(word):
    return ''.join('[%s%s]' % (ch, ch.upper()) if ch.isalpha() else '[ \\t]+' if ch == ' ' else ch for ch in word)


# a person label and a colon, then up to six capitalized words or initials, with joining words like de or van between:
# Signature: Jane M. Doe, Signature: J.Doe, Name: Doe , Jane, Patient: Jane de la Doe
CAP_TOKEN = "[%s][%s'\\-]*(?:\\.[%s][%s'\\-]*)*\\.?" % (CAPITALS, LETTERS, CAPITALS, LETTERS)
SPACE = '[ \\t\\u00a0]'
JOINS = '|'.join(any_case(w) for w in sorted(CONNECTORS))
LABELED = re.compile('((?:^|[^%s])(?:%s)%s*:%s*)(%s(?:(?:%s+(?:(?:%s)%s+)*|%s*,%s*)%s){0,5})' % (
    LETTERS, '|'.join(any_case(w) for w in PERSON_LABELS), SPACE, SPACE, CAP_TOKEN, SPACE, JOINS, SPACE, SPACE, SPACE,
    CAP_TOKEN))
# a ZIP code or short account number, but not an amount ($45000, 45000.00, 12,345) or a decimal's digits (0.12345)
SHORT_NUMBER = re.compile(r'(^|[^0-9.$]|(?:^|[^0-9$])\.)([0-9]{4,5})(?![0-9]|\.[0-9]|,[0-9]{3}(?![0-9]))')
# a capitalized full name: Jane Doe, Doe, Jane, Jane Q. Doe, J. Doe, Dr. Doe
NAME_RUN = re.compile(r"(^|[^%s'])(?:(?:%s )*%s(?:,? (?:%s )*%s)+|(?:%s )+%s)(?![%s])"
                      % (LETTER, INITIAL, CAP_WORD, INITIAL, CAP_WORD, INITIAL, CAP_WORD, LETTER))


def tokens(header):
    header = re.sub(r'([a-z])([A-Z])', r'\1 \2', header)            # PatientDOB reads as patient dob
    return re.sub(r'[^a-z0-9]+', ' ', header.lower().replace('#', ' num ')).split()


def classify(header):
    """(action, reason) from the header alone. Actions: code, year, age, keep, drop."""
    tl = tokens(header)
    t = set(tl)
    if t & DROP:
        return 'drop', 'a direct identifier (' + ', '.join(sorted(t & DROP)) + ')'
    if t & AGE:
        return 'age', 'ages over 89 become 90+'
    if t & DATE or (t & DATE_RANGE and t & SERVICE):
        return 'year', 'a date'
    # free text and patient names before provider and payer: Provider Comments is free text, Patient Payer Name a name
    if t & FREETEXT and t & FREETEXT <= CODED_TEXT and t & CODE_HEAD and not t & (NAME | PERSON | ID_SUFFIX | MONEY):
        return 'keep', CODES_ONLY               # Reason Code, Remark Codes, Rsn Cds/Remarks, Adj Reason Cd
    words = [w for w in tl if not w.isdigit()]
    if t & FREETEXT:
        return 'drop', FREE_TEXT
    if 'plan' in t and (t & CARE or not t & PLAN_PAIR or (words[-1] == 'plan' and t & PAY_PLAN)):
        return 'drop', FREE_TEXT                # a bare Plan, a care or treatment plan, or a payment plan
    if 'name' in t and t & PERSON:
        return 'drop', NAME_FIELD
    if t & PROVIDER:
        return 'keep', 'provider details, not the patient'
    if 'name' in t and t & NAME_KEEP:
        return 'keep', 'a code or description'
    if 'name' in t and not t & PAYER:
        return 'drop', NAME_FIELD
    if (t & ID_SUFFIX and not t & ID_SUFFIX_EXCEPT) or (t & ID and not t & ID_EXCEPT and not t & AMOUNT):
        return 'code', 'an identifying number'
    if t & AMOUNT:
        return 'keep', 'an amount or count'
    if t & PAYER and t & OTHER_PERSON:
        return 'drop', NAME_FIELD               # Insurance Guarantor, Ins Insured: a person, not the payer
    if t & PAYER:
        return 'keep', 'payer or plan details'
    if t & NAME:
        return 'drop', NAME_FIELD
    if t & DATEPART:
        return 'drop', 'a date part finer than the year'
    if t & ATTR:
        return 'keep', 'a code or description'
    return 'drop', 'not recognized'


# ---------- dates, all in whole days ----------
def ymd(y, m, d):
    try:
        return datetime.date(y, m, d)
    except ValueError:
        return None


def parse_date(cell):
    """A date from a cell: an Excel date serial, or text like 11/21/2025, 11-21-25 or 2025-11-21."""
    v, serial = cell[0], cell[1]
    if serial is not None:
        return serial
    s = v.strip()
    m = DATE_FMTS[0].match(s)
    if m:
        y = int(m.group(3))
        if len(m.group(3)) == 2:
            y += 2000 if y <= 69 else 1900
        return ymd(y, int(m.group(1)), int(m.group(2)))
    m = DATE_FMTS[1].match(s)
    if m:
        return ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


# ---------- readers: rows of (text, date or None) ----------
csv.field_size_limit(2 ** 31 - 1)          # a long cell is read whole, as the page reads it


# A CSV that isn't UTF-8 or UTF-16 is read as Windows-1252, the character set Windows programs save in, so its curly
# quotes, dashes and bullets (bytes 0x80 to 0x9F) read as the punctuation they are and still part two words. The five
# bytes that set leaves unused read as the control characters at those places, as a browser reads them.
WINDOWS_1252 = dict(zip(range(0x80, 0xa0), '\u20ac\x81\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\x8d\u017d\x8f'
                                           '\x90\u2018\u2019\u201c\u201d\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\x9d\u017e\u0178'))


def decode_text(data):
    """Text: UTF-16 with its byte order mark (as some Windows tools save a CSV), else UTF-8, else Windows-1252."""
    try:
        if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
            return data.decode('utf-16')
        try:
            return data.decode('utf-8-sig')
        except UnicodeDecodeError:
            return data.decode('latin-1').translate(WINDOWS_1252)
    except UnicodeDecodeError:
        raise Stopped(UNREADABLE) from None


def read_csv(data):
    """Comma-separated text, decoded as decode_text does."""
    text = decode_text(data)
    try:
        return [[(v, None) for v in r] for r in csv.reader(io.StringIO(text, newline=''))]
    except csv.Error:
        raise Stopped(UNREADABLE) from None


# ---------- X12 835 remittance files (ERAs) ----------
# An 835 becomes a table with one line per service line, under fixed headers that the column rules below then handle
# like any export's: names drop, claim, member and check numbers become codes, dates become the year, amounts and
# codes stay. A claim with no service lines gives one line. Reference numbers (REF), addresses and provider-level
# adjustments (PLB) aren't read, so they never reach the copy.
X12 = ('X12 835',)                  # stands in for the sheet name: the input was an 835
X12_INPUT = ('Input: an X12 835 remittance file (an ERA), read as one line per service line, or one for a claim with '
             'none. Its name is left out of these files, since a file name can hold a patient\'s name. Reference numbers '
             '(REF), addresses, contact lines, bank details and provider-level adjustments (PLB) aren\'t read.')
X12_START = re.compile(r'ISA(?=[\x00-\x7f])([^A-Za-z0-9 \t\r\n])[0-9]{2}\1')     # ISA*00*: the separator, then two digits
X12_ANY = re.compile(X12_START.pattern)            # searched for after the first ISA, for an 835 joined on
X12_HEAD = ['Claim #', 'Payer Name', 'Patient Name', 'Member ID', 'Insured Name', 'Insured ID', 'Corrected Name',
            'Payer Claim #', 'Rendering Provider', 'Claim Status', 'Place Of Serv', 'DOS', 'Received Date', 'Check Date',
            'Check #', 'CPT', 'Submitted Code', 'Modifiers', 'Units', 'Billed Amt', 'Pay Amt', 'Alwd Amt', 'Pat Amt']
X12_TAIL = ['Remark Cds', 'Claim Remark Cds', 'Claim Adj Reason Cds', 'Claim Adj Amt']
X12_SOMETIMES = {'Insured Name', 'Insured ID', 'Corrected Name', 'Payer Claim #', 'Submitted Code', 'Alwd Amt', 'Pat Amt',
                 'Remark Cds', 'Claim Remark Cds', 'Claim Adj Reason Cds', 'Claim Adj Amt'}   # left out when no line has one


def is_x12(text):
    return bool(X12_START.match(text.lstrip(' \t\r\n')))


def x12_cents(s):
    """An amount as whole cents, or None. X12 amounts have at most two places."""
    m = re.fullmatch(r'(-?)([0-9]*)(?:[.]([0-9]{0,2}))?', s)
    if not m or not (m.group(2) or m.group(3)) or len(m.group(2)) > 12:     # past 12 digits it isn't an amount
        return None
    c = int(m.group(2) or '0') * 100 + int(((m.group(3) or '') + '00')[:2])
    return -c if m.group(1) else c


def x12_amount(c):
    return ('-' if c < 0 else '') + '%d.%02d' % (abs(c) // 100, abs(c) % 100)


def x12_date(s):
    """CCYYMMDD as MM/DD/CCYY, or blank."""
    return '%s/%s/%s' % (s[4:6], s[6:8], s[:4]) if re.fullmatch(r'[0-9]{8}', s) else ''


def x12_seps(t, start):
    """The element separator, component separator and segment terminator of the ISA at t[start:], or None when they
    can't be read. A line break before the component separator, or between it and the terminator, is a wrap. A line
    break after it ends the ISA when a segment (or nothing) follows it."""
    el, at = t[start + 3:start + 4], start + 3
    for _ in range(15):                 # the sixteenth separator, wherever the ISA's padding puts it
        at = t.find(el, at + 1) if el else -1
        if at < 0:
            return None
    k = at + 1
    while t[k:k + 1] in ('\r', '\n'):
        k += 1
    cm, j = t[k:k + 1], k + 1
    while t[j:j + 1] in ('\r', '\n'):
        j += 1
    term = t[k + 1:k + 2] if j > k + 1 and not re.match(r'[^A-Za-z]', t[j:j + 1]) else t[j:j + 1]
    if not cm or not term or el in (cm, term) or cm == term or re.search(r'[A-Za-z0-9 \r\n]|[^\x00-\x7f]', el + cm) \
            or re.search(r'[A-Za-z0-9 ]|[^\x00-\x7f]', term):
        return None
    return el, cm, term


def read_835(text):
    """The rows of an 835: a header row, then one row per service line. Separators come from the ISA segment: the
    element separator after ISA, and the component separator and segment terminator after its sixteenth element. A
    file wrapped at a fixed width has line breaks inside its segments, so when the terminator isn't a line break, line
    breaks are taken out first. A file that holds another transaction (an 837 claim, say), or a second 835 written with
    other separators, stops."""
    t = text.lstrip(' \t\r\n')
    seps = x12_seps(t, 0)
    if seps is None:
        raise Stopped(X12_UNREADABLE)
    el, cm, term = seps
    if term not in ('\r', '\n'):
        t = t.replace('\r', '').replace('\n', '')
    for m in X12_ANY.finditer(t, 3):    # a later ISA, at the start of a segment or run on from the one before
        if not re.match(r'[A-Za-z]', t[m.start() - 1]) and x12_seps(t, m.start()) != seps:
            raise Stopped(X12_MIXED)    # another interchange, written with other separators
    segs = []
    for raw in t.split(term):
        raw = raw.strip('\r\n\t ')
        if not raw:
            continue
        seg = [e.split(cm) for e in raw.split(el)]
        if raw[:3] == 'ISA' and not re.match(r'[A-Za-z0-9]', raw[3:4]) and \
                (raw[3:4] != el or len(seg) != 17 or seg[16] != ['', '']):
            raise Stopped(X12_MIXED)    # another interchange, written with other separators
        segs.append(seg)

    def v(seg, i, j=1):
        return seg[i][j - 1].strip(' ') if i < len(seg) and j - 1 < len(seg[i]) else ''

    def person(seg):
        last, first, middle = v(seg, 3), v(seg, 4), v(seg, 5)
        if v(seg, 2) == '2' or not first:
            return last
        return ('%s, %s %s' % (last, first, middle)).strip(' ')

    rows, slots = [], 1
    payer = check = pay_date = made = ''
    claim = line = None

    def end_line():
        nonlocal line
        if line is not None:
            rows.append(line)
            claim['lines'] += 1
            line = None

    def end_claim():
        nonlocal claim
        end_line()
        if claim is not None and not claim['lines']:      # a claim with no service lines: its own amounts, one line
            rows.append(dict(claim_row(), **{'Billed Amt': claim['billed'], 'Pay Amt': claim['paid'],
                                             'Pat Amt': claim['pat'], 'DOS': claim['dos']}))
        claim = None

    def claim_row():
        c = claim
        return {'Claim #': c['acct'], 'Payer Name': payer, 'Patient Name': c['patient'], 'Member ID': c['member'],
                'Insured Name': '; '.join(c['insured']), 'Insured ID': '; '.join(c['insured_id']),
                'Corrected Name': c['corrected'], 'Payer Claim #': c['icn'], 'Rendering Provider': c['provider'],
                'Claim Status': c['status'], 'Place Of Serv': c['pos'], 'Received Date': c['received'],
                'Check Date': x12_date(pay_date) or x12_date(made), 'Check #': check,
                'Claim Remark Cds': ' '.join(c['remarks']), 'Claim Adj Reason Cds': ' '.join(c['adj']),
                'Claim Adj Amt': x12_amount(c['adj_amt']) if c['adj'] else ''}

    for seg in segs:
        sid = v(seg, 0)
        if sid in ('ST', 'SE', 'GE', 'IEA', 'ISA', 'GS'):
            end_claim()
            if sid == 'ST':
                if v(seg, 1) != '835':
                    raise Stopped(X12_NOT_835)
                payer = check = pay_date = made = ''
        elif sid == 'BPR':
            pay_date = v(seg, 16)
        elif sid == 'TRN':
            check = v(seg, 2)
        elif sid == 'N1' and claim is None and v(seg, 1) == 'PR':
            payer = v(seg, 2)
        elif sid == 'DTM' and claim is None:
            if v(seg, 1) == '405':
                made = v(seg, 2)
        elif sid == 'CLP':
            end_claim()
            claim = dict(acct=v(seg, 1), status=v(seg, 2), billed=v(seg, 3), paid=v(seg, 4), pat=v(seg, 5),
                         icn=v(seg, 7), pos=v(seg, 8), patient='', member='', insured=[], insured_id=[], corrected='',
                         provider='', received='', dos='', remarks=[], adj=[], adj_amt=0, lines=0)
            claim['row'] = None
        elif claim is None:
            continue
        elif sid in ('LX', 'PLB'):
            end_claim()
        elif line is None and sid == 'NM1':
            who = v(seg, 1)
            if who == 'QC':
                claim['patient'], claim['member'] = person(seg), v(seg, 9)
            elif who in ('IL', 'GB'):
                if person(seg):
                    claim['insured'].append(person(seg))
                if v(seg, 9):
                    claim['insured_id'].append(v(seg, 9))
            elif who == '74':
                claim['corrected'] = person(seg)
            elif who == '82':
                claim['provider'] = person(seg)
        elif line is None and sid == 'DTM':
            if v(seg, 1) == '050':
                claim['received'] = x12_date(v(seg, 2))
            elif v(seg, 1) == '232' and not claim['dos']:
                claim['dos'] = x12_date(v(seg, 2))
        elif line is None and sid == 'CAS':
            for i in range(2, 19, 3):
                if v(seg, i):
                    claim['adj'].append('%s-%s' % (v(seg, 1), v(seg, i)))
                    claim['adj_amt'] += x12_cents(v(seg, i + 1)) or 0
        elif sid in ('MOA', 'MIA'):
            for i in ((3, 4, 5, 6, 7) if sid == 'MOA' else (5, 20, 21, 22, 23)):
                if v(seg, i):
                    claim['remarks'].append(v(seg, i))
        elif sid == 'SVC':
            end_line()
            if claim['row'] is None:
                claim['row'] = claim_row()
            base = claim['row'] if not claim['lines'] else dict(claim['row'], **{'Claim Adj Reason Cds': '',
                                                                                'Claim Adj Amt': ''})
            mods = [m for m in (v(seg, 1, j) for j in range(3, 7)) if m]
            line = dict(base, **{'CPT': v(seg, 1, 2), 'Submitted Code': v(seg, 6, 2), 'Modifiers': ' '.join(mods),
                                 'Units': v(seg, 5) or '1', 'Billed Amt': v(seg, 2), 'Pay Amt': v(seg, 3), 'DOS': claim['dos'],
                                 'Alwd Amt': '', 'Pat Amt': '', 'Remark Cds': '', 'adj': []})
            line['pr'] = None
        elif line is None:
            continue
        elif sid == 'DTM' and v(seg, 1) in ('472', '150'):
            line['DOS'] = x12_date(v(seg, 2)) or line['DOS']
        elif sid == 'CAS':
            for i in range(2, 19, 3):
                if v(seg, i):
                    line['adj'].append(('%s-%s' % (v(seg, 1), v(seg, i)), v(seg, i + 1)))
                    if v(seg, 1) == 'PR':
                        line['pr'] = (line['pr'] or 0) + (x12_cents(v(seg, i + 1)) or 0)
            slots = max(slots, len(line['adj']))
        elif sid == 'AMT' and v(seg, 1) == 'B6':
            line['Alwd Amt'] = v(seg, 2)
        elif sid == 'LQ' and v(seg, 1) == 'HE':
            line['Remark Cds'] = (line['Remark Cds'] + ' ' + v(seg, 2)).strip(' ')
    end_claim()
    for r in rows:
        if r.get('pr') is not None:
            r['Pat Amt'] = x12_amount(r['pr'])
        for n, (code, amt) in enumerate(r.get('adj', []), 1):
            r['Adj Reason Cd %d' % n], r['Adj Amt %d' % n] = code, amt
    head = X12_HEAD + [h for n in range(1, slots + 1) for h in ('Adj Reason Cd %d' % n, 'Adj Amt %d' % n)] + X12_TAIL
    head = [h for h in head if h not in X12_SOMETIMES or any(r.get(h) for r in rows)]
    return [[(h, None) for h in head]] + [[(r.get(h, ''), None) for h in head] for r in rows]


BUILTIN_DATE_FMTS = set(range(14, 23)) | set(range(27, 37)) | set(range(45, 48)) | set(range(50, 59))


def is_date_format(code):
    code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', '', code)
    return bool(re.search(r'[dy]', code, re.I))


def local(tag):
    return tag.rsplit('}', 1)[-1]


def rich_text(el):
    """The text of a string item: its own <t>, or the <t> of each run. Phonetic guides (<rPh>) are left out."""
    out = ''
    for ch in el:
        if local(ch.tag) == 't':
            out += ch.text or ''
        elif local(ch.tag) == 'r':
            out += ''.join(t.text or '' for t in ch if local(t.tag) == 't')
    return out


def serial_ok(v):
    """An Excel date serial from 1 (Jan 1, 1900) to 2958465 (Dec 31, 9999)."""
    v = v.strip()
    if not re.match(r'^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$', v):
        return False
    try:
        return 1 <= math.floor(float(v)) <= 2958465
    except OverflowError:
        return False


def col_index(ref):
    n = 0
    for ch in re.match(r'[A-Z]*', ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    names = set(z.namelist())
    wb = ET.fromstring(z.read('xl/workbook.xml'))
    epoch = datetime.date(1899, 12, 30)
    for el in wb.iter():
        if local(el.tag) == 'workbookPr' and el.get('date1904') in ('1', 'true'):
            epoch = datetime.date(1904, 1, 1)
    sheets = [el for el in wb.iter() if local(el.tag) == 'sheet']
    sheets = [el for el in sheets if el.get('state') not in ('hidden', 'veryHidden')] or sheets   # the first one shown
    rid = next(v for k, v in sheets[0].attrib.items() if local(k) == 'id')
    rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    target = next(el.get('Target') for el in rels.iter() if el.get('Id') == rid)
    path = target.lstrip('/') if target.startswith('/') else 'xl/' + target
    strings = []
    if 'xl/sharedStrings.xml' in names:
        for si in ET.fromstring(z.read('xl/sharedStrings.xml')):
            strings.append(rich_text(si))
    date_styles = []
    if 'xl/styles.xml' in names:
        st = ET.fromstring(z.read('xl/styles.xml'))
        custom = {el.get('numFmtId'): el.get('formatCode') or '' for el in st.iter() if local(el.tag) == 'numFmt'}
        for el in st:
            if local(el.tag) == 'cellXfs':
                for xf in el:
                    fid = xf.get('numFmtId') or '0'
                    date_styles.append(int(fid) in BUILTIN_DATE_FMTS if fid not in custom else is_date_format(custom[fid]))
    rows = []
    for row in ET.fromstring(z.read(path)).iter():
        if local(row.tag) != 'row':
            continue
        out, nxt = [], 0
        for c in row:
            if local(c.tag) != 'c':
                continue
            ref = (c.get('r') or '').upper()
            i = col_index(ref) if re.match('[A-Z]', ref) else nxt
            if i > 16383:                                  # past column XFD, the last one Excel has
                raise ValueError('column out of range')
            nxt = i + 1
            t, s = c.get('t'), int(c.get('s') or 0)
            v = next((x.text or '' for x in c if local(x.tag) == 'v'), '')
            if t == 's':
                if v != '' and not (re.fullmatch('[0-9]+', v) and int(v) < len(strings)):
                    raise ValueError('no such shared string')
                val = (strings[int(v)] if v != '' else '', None)
            elif t == 'inlineStr':
                val = (next((rich_text(x) for x in c if local(x.tag) == 'is'), ''), None)
            elif t in (None, 'n') and s < len(date_styles) and date_styles[s] and serial_ok(v):
                val = (v, epoch + datetime.timedelta(days=math.floor(float(v))))
            elif t == 'b':
                val = ('TRUE' if v == '1' else 'FALSE', None)
            elif t in (None, 'n') and re.fullmatch('-?[0-9]+[.]0', v):
                val = (v.split('.')[0], None)                # a whole number written 99214.0 reads as 99214
            else:
                val = (v, None)
            while len(out) <= i:
                out.append(('', None))
            out[i] = val                                    # by its column letter, wherever it sits in the row
        rows.append(out)
    return rows, sheets[0].get('name') or 'Sheet1'


# ---------- random codes ----------
def mulberry32(seed):
    state = [seed & 0xFFFFFFFF]

    def nxt(n):
        state[0] = (state[0] + 0x6D2B79F5) & 0xFFFFFFFF
        t = state[0]
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        t = (t ^ (t >> 14)) & 0xFFFFFFFF
        return math.floor(t / 4294967296 * n)
    return nxt


def shuffled(items, rand):
    a = list(items)
    for i in range(len(a) - 1, 0, -1):
        j = rand(i + 1)
        a[i], a[j] = a[j], a[i]
    return a


# ---------- the run ----------
def is_blank(cell):
    return cell[0].strip() == '' and cell[1] is None


class Stopped(ValueError):
    """The file can't be scrubbed as it is. The message is one of the fixed texts below, or EXTRA_CELLS with a row
    number, and quotes no cell."""


class NoHeaderRow(Stopped):
    """The row taken as the column headers reads as a line of data. Its message quotes no cell."""


NO_HEADER_FOUND = "couldn't find the row of column headers in the first 30 rows"
NO_HEADER = ("the first full row doesn't read as column names (it holds a date, a long number, a name or a value "
             "repeated below it, or too few words that name a column, such as Date, Amt, Payer or Code). If the file "
             "has no header row, add a row of column names above the first line and run it again. If it has one, "
             "rename a few of its columns with words like those and run it again")
NO_ROWS = 'the file has no rows'
UNREADABLE = ("the file couldn't be read as an Excel (.xlsx) or CSV file. It may be damaged, password-protected or "
              "saved in another format: open it in Excel, save it again as .xlsx or .csv, and run it again")
EXTRA_CELLS = ("row %d of the file has more cells than the header row, so its values may sit under the wrong column "
               "names (a comma inside a name or note needs quotes around the value). Export or save the file again "
               "and run it again")
X12_UNREADABLE = ("the file starts like an 835 remittance file (an ERA), but its first segment (ISA) couldn't be read. "
                  "It may be damaged or cut off: download it again from the clearinghouse or payer portal, and run it again")
X12_NOT_835 = ("the file is an X12 file, but not an 835 remittance file (an ERA): it holds another kind of transaction, such "
               "as a claim (837) or a claim status (277). Download the 835 from the clearinghouse or payer portal, and run "
               "it again")
X12_MIXED = ("the file holds more than one 835 joined together, and a later one is written with other separators, so it "
             "can't be read the same way. Save each 835 as its own file, and run them one at a time")
STOPS = (NO_HEADER, NO_HEADER_FOUND, NO_ROWS, UNREADABLE, X12_UNREADABLE, X12_NOT_835, X12_MIXED)


def stop_text(e):
    """The message of a Stopped error, checked: one of the fixed texts or EXTRA_CELLS with a row number, else the
    text for no header row. Nothing else is ever printed, since a reader's own error can quote a cell."""
    s = str(e)
    if s in STOPS or re.fullmatch(re.escape(EXTRA_CELLS).replace('%d', '[0-9]+'), s):
        return s
    return NO_HEADER_FOUND
# A word that names a column. A real export's header row holds several; a patient's line rarely does.
HEADER_WORDS = W('amt amount amounts date dates dt dos name nm payer payers payor cpt hcpcs code codes cd cds desc descr '
                 'description charges payments adjustments procedures visits '
                 'id num number nbr enc encounter acct account type status bal balance qty units unit dx diag diagnosis '
                 'pos modifier mod svc service proc procedure ins insurance carrier patient pt mrn claim tran transaction '
                 'rendering referring prov provider loc location facility dept remark remarks reason rsn price fee charge '
                 'chg allowed alwd aprv adj ded copay coins dob ssn phone address city zip email sex gender age '
                 'notes note comment comments memo contact responsible relationship language activity')
PERSONAL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|(?:^|[^0-9])[0-9]{3}-[0-9]{2}-[0-9]{4}(?![0-9])'
                      r'|(?:\([0-9]{3}\) ?|(?:^|[^0-9])[0-9]{3}[-. ])[0-9]{3}[-. ][0-9]{4}(?![0-9])')
NAME_PARTS = W('primary secondary tertiary state st suffix gender sex seq sequence other')   # Payer Name, Primary
HEADER_STREET = re.compile(STREET, A | re.I)                # a street address or PO box, short street words too
OTHER_LETTER = re.compile('[%s]' % LETTERS)                 # after a to z are taken out: a word in another alphabet
# A date in any written shape: the page's text dates, a month word beside a digit with any or no punctuation between
# (14MAR1962, 14/Mar/1962, Mar-14-1962, 14th March 1962), or three groups of digits (3 14 1962, 1962.03.14, 3.14.26).
HEADER_DATE = re.compile(DATES_IN_TEXT + r'|(?<![A-Za-z])' + MON + r'[^A-Za-z0-9]*[0-9]'
                         r'|[0-9](?:st|nd|rd|th)?[^A-Za-z0-9]*' + MON + r'(?![a-z])'
                         r'|(?<![0-9])[0-9]{1,4}[^A-Za-z0-9]+[0-9]{1,2}[^A-Za-z0-9]+[0-9]{2,4}(?![0-9])', A | re.I)


def odd_words(v):
    """True when a header cell holds a word no header rule knows, or a word outside a to z."""
    return bool(OTHER_LETTER.search(re.sub('[A-Za-z]', '', v))) or any(
        classify(w)[1] == 'not recognized' and w not in NAME_PARTS for w in tokens(v) if not w.isdigit())


def trimmed(row):
    out = [c[0].strip() for c in row]
    while out and not out[-1]:
        out.pop()
    return out


def data_like(rows, h):
    """True when the row taken as the column headers reads as a patient's line: a cell holding a date in any written
    shape, five or more digits in a row, an email, phone, Social Security number or street address shape, or a comma or semicolon
    with a word no header rule knows (Last, First and City, State Zip are headers; Day, Priya is not); a
    cell whose value turns up again in its own column below (a header repeated on each page doesn't count); or fewer
    than two of its cells, or fewer than half of those with a letter in them, holding a word that names a column
    (HEADER_WORDS), since a patient's line can hold one such word, like claim, among names and plan names."""
    head = trimmed(rows[h])
    below = [r for r in rows[h + 1:] if trimmed(r) != head]
    named = 0
    for i, v in enumerate(head):
        if not v:
            continue
        if (parse_date((v, None)) is not None or HEADER_DATE.search(v) or re.search('[0-9]{5}', v) or PERSONAL.search(v)
                or HEADER_STREET.search(v)
                or (re.search('[,;]', v) and odd_words(v))
                or any(i < len(r) and r[i][0].strip() == v for r in below)):
            return True
        if set(tokens(v)) & HEADER_WORDS:
            named += 1
    return named < 2 or 2 * named < sum(1 for v in head if any(ch.isalpha() for ch in v))


def find_header(rows):
    counts = [sum(1 for c in r if not is_blank(c)) for r in rows[:200]]
    most = max(counts or [0])
    for i, r in enumerate(rows[:30]):
        filled = [c for c in r if not is_blank(c)]
        words = [c for c in filled if c[1] is None and not NUMBER.match(c[0].strip()) and parse_date(c) is None]
        if len(filled) >= max(2, math.ceil(0.6 * most)) and all(c[1] is None for c in filled) and 2 * len(words) >= len(filled):
            if data_like(rows, i):
                raise NoHeaderRow(NO_HEADER)
            return i
    raise NoHeaderRow(NO_HEADER_FOUND)


def names_only(header):
    """A column named for a payer or a code and its description (Payer Desc, CPT Description, a bare Plan). Kept by
    hand, it loses the name words of the file's name columns, and its capitalized words stay, since they name payers
    and procedures."""
    t = {w for w in tokens(header) if not w.isdigit()}
    return bool(t & (PAYER | CODE_WORDS)) and t <= PAYER | CODE_WORDS | DESCRIBES


def name_header(header):
    """A header for a column of names, such as Patient Name, Last Name, Patient Nm or a bare or numbered Guarantor
    (Guarantor 2), and not one that only describes a person, such as Patient Sex or Last Activity."""
    t = {w for w in tokens(header) if not w.isdigit()}
    if t & NOT_NAME:
        return False
    return bool((classify(header)[1] == NAME_FIELD and (t & NAME_HEAD or (t and t <= NAME_ONLY)))
                or (t & NAME_HEAD and t & PERSON))        # Patient Name Info drops as free text, and holds names


def key(word):
    return unicodedata.normalize('NFC', word).lower()


def words_of(text):
    return [key(w) for w in NAME_WORD.findall(text)]


def name_words(text):
    """The words of a name cell that show it holds a name: two or more letters, and not a flag or a relationship (Y,
    No, Self, Mother). A column feeds the name check only when one of its cells gives such a word, and then every word
    of two or more letters in it feeds the check, so a patient named Son or Self is still hidden. A header with a name
    word (Last Name, Patient Nm) always feeds it."""
    return [w for w in words_of(text) if len(w) >= 2 and w not in NOT_A_NAME]


def typed(text):
    """A cell typed by a person: three or more words, one of them all lowercase and not a connector like of or de."""
    ws = NAME_WORD.findall(text)
    return len(ws) >= 3 and any(w == w.lower() and w != w.upper() and len(key(w)) >= 2 and key(w) not in CONNECTORS
                                for w in ws)


def codes_only(text, counts):
    """A reason or remark code cell with every word that isn't shaped like a code removed (CO-16 N290 stays, a typed
    note or a name beside it goes). When anything was removed from a cell, its bare numbers go too (CO-16 DOB 3 14 62
    keeps CO-16), since beside typed text a number can be a date, an age or part of an account number."""
    pieces = [p for p in re.split(r'[ \t\r\n,;/|]+', text) if p]
    keep = [p for p in pieces if CODE_TOKEN.match(p.strip(CODE_MARKS).upper())]
    if len(keep) < len(pieces):                 # typed text was there, so a bare number may be a date, age or account
        keep = [p for p in keep if re.search(r'[A-Z]', p.upper())]
        counts['non-code words in a code column'] = counts.get('non-code words in a code column', 0) + len(pieces) - len(keep)
    return ' '.join(p.strip(CODE_MARKS).upper() for p in keep)


def safe_label(stem):
    """Output names keep only words from a short fixed list, so a file name can't carry a patient's name out."""
    return '-'.join([w.lower() for w in re.findall(r'[A-Za-z]+', stem) if w.lower() in LABEL_WORDS][:3]) or 'export'


def main_columns(body):
    """The columns that more than half the lines fill."""
    width = len(body[0]) if body else 0
    return [i for i in range(width) if 2 * sum(1 for r in body if not is_blank(r[i])) > len(body)]


def anchored(row, codes, dates):
    """A visit number with no space in it, or a readable date."""
    return (any(not is_blank(row[i]) and not re.search('[ \t]', row[i][0].strip()) for i in codes)
            or any(parse_date(row[i]) is not None for i in dates))


def date_column(cells):
    filled = [c for c in cells if not is_blank(c)]
    return bool(filled) and 5 * sum(1 for c in filled if parse_date(c) is not None) >= 4 * len(filled)


def data_row(row, main):
    """A data row has two or more cells filled and fills at least half of the columns most lines fill. A total,
    printed-by or report footer line fills fewer, and a line under a grouped visit fills them all."""
    if sum(1 for c in row if not is_blank(c)) <= 1:
        return False
    return 2 * sum(1 for i in main if not is_blank(row[i])) >= len(main)


def self_pay(text, counts, also=()):
    """A self-pay payer cell with more words than self pay (SELF PAY, a guarantor's name) becomes Self pay, and so does
    one where any of also says so: the cell's other readings as it was read, where characters that show nothing were
    taken out from between two letters (CASH<zero-width space>DOE)."""
    for t in (text,) + tuple(also):
        seq = words_of(t)
        ws = set(seq)
        alone = [w for k, w in enumerate(seq) if w in SELF_PAY and not (k + 1 < len(seq) and seq[k + 1] in SELF_FUNDED)]
        if not (alone or (ws & SELF_PAY_WHO and ws & SELF_PAY_PAYS)):
            continue
        if ws <= SELF_PAY_OK and not re.search(r'[0-9]', t):
            continue
        counts['self-pay payer cells with more words than self pay'] = counts.get('self-pay payer cells with more words than self pay', 0) + 1
        return 'Self pay'
    return text


def capital_spans(text):
    """Where each word of two or more letters with a capital in it sits, except a sentence's first word when only its
    first letter is a capital (Paid as billed). Each becomes [name]."""
    out, at, first = [], 0, True
    for m in NAME_WORD.finditer(text):
        w = m.group(0)
        if re.search(r'[.!?\n]', text[at:m.start()]):
            first = True
        letters = list(unicodedata.normalize('NFC', w))
        title = len(letters) and ''.join(letters[1:]) == ''.join(letters[1:]).lower()
        if len(letters) >= 2 and w != w.lower() and not (first and title):
            out.append(m.span())
        at, first = m.end(), False
    return out


def counted_words(text):
    """The words of one name cell that make pairs. Split at commas into parts. A joining word like de or van counts
    only when it ends its part or its part holds nothing else (Das, Le, Van Le), not when it leads into another word
    (De La Zorvia, Zorvia and Ambrel). A row whose names give fewer than two counted words (Van Zorvia) falls back to
    pairing all its words except two joining words together."""
    out = []
    for part in text.split(','):
        ws = [w for w in words_of(part) if len(w) >= 2]
        only = all(w in CONNECTORS for w in ws)
        out += [w for k, w in enumerate(ws) if w not in CONNECTORS or only or k == len(ws) - 1]
    return out


NAME_GAP = re.compile("[ \t,.'\\-\u2010-\u2015\u2018\u2019]*")       # with dashes and curly apostrophes


def name_spans(text, pairs):
    """Where full_names finds a name in text: the start and end of each word it hides, in order."""
    every = [m for m in NAME_WORD.finditer(text) if len(key(m.group(0))) >= 2]
    hit = {}
    for ms in (every, [m for m in every if key(m.group(0)) not in CONNECTORS]):
        for k in range(len(ms)):
            for b in ms[k + 1:k + 3]:                   # side by side, or with one middle name between
                a = ms[k]
                if (key(a.group(0)), key(b.group(0))) in pairs and NAME_GAP.fullmatch(NAME_WORD.sub('', text[a.end():b.start()])):
                    hit[a.start()], hit[b.start()] = a.end(), b.end()
    return sorted(hit.items())


def full_names(text, pairs, counts):
    """Two counted words of one row's names from the file's name columns, side by side or with one middle name
    between (and only spaces, commas, periods, hyphens or dashes, apostrophes or initials otherwise), become [name]. A
    second look skips joining words, so they may sit between (QUENNA DE LA ZORVIA). A single word stays, so a payer
    word that is also a surname (Cross) stays."""
    spans = name_spans(text, pairs)
    if not spans:
        return text
    counts['names'] = counts.get('names', 0) + len(spans)
    out, at = [], 0
    for start, end in spans:
        out += [text[at:start], '[name]']
        at = end
    return ''.join(out) + text[at:]


def read_at(text, spaces):
    """text with a space put in at each of the offsets spaces (in order), and, for each character of the result, that
    character's offset in text (-1 for a space put in)."""
    parts, src, at = [], [], 0
    for b in spaces:
        parts += [text[at:b], ' ']
        src += list(range(at, b)) + [-1]
        at = b
    parts.append(text[at:])
    src += range(at, len(text))
    return ''.join(parts), src


def readings(text, breaks):
    """The ways to read a cell's text where characters that show nothing were taken out (breaks, from hidden_breaks):
    each one read as nothing, as inside a word or a number (Pri<zero-width space>ya, 03/1<zero-width space>4/1962), or
    as a space, as between two (Priya<zero-width space>Quorvel, 7<zero-width space>03/14/1962). Every combination when
    a cell has up to four, otherwise all as nothing or all as spaces. Each reading is a pair from read_at. The first
    reading is text as it is."""
    if len(breaks) <= 4:
        picks = [[b for k, b in enumerate(breaks) if mask >> k & 1] for mask in range(1 << len(breaks))]
    else:
        picks = [[], list(breaks)]
    return [read_at(text, pick) for pick in picks]


MOST_BREAKS = 32       # name_reading leaves a word with more than this many alone, since its cost grows with their cube


def name_reading(text, breaks, names, most=False):
    """The offsets among breaks to read as spaces so that as many letters of each word of text as can be fall in words
    of the file's names, so a cell with many characters that show nothing, inside two names and between them, still
    reads as two names. A tie parts a word fewer times or, with most, into more words of names first (DE LA ZORVIA
    rather than DE LAZORVIA, where the file's names hold both). A word with more than MOST_BREAKS is left as it is."""
    out = []
    for m in NAME_WORD.finditer(text):
        points = [m.start()] + [b for b in breaks if m.start() < b < m.end()] + [m.end()]
        if len(points) == 2 or len(points) > MOST_BREAKS + 2:
            continue
        best = [(0, 0, 0, [])] + [None] * (len(points) - 1)     # for each start of the word: (letters, words, -parts, offsets)
        for j in range(1, len(points)):
            for i in range(j):
                piece = text[points[i]:points[j]]
                w = key(piece)
                hit = len(w) >= 2 and w in names
                score = (best[i][0] + (len(piece) if hit else 0), best[i][1] + (1 if hit and most else 0),
                         best[i][2] - (1 if i else 0), best[i][3] + ([points[i]] if i else []))
                if best[j] is None or score[:3] > best[j][:3]:
                    best[j] = score
        out += best[-1][3]
    return out


def cell_texts(cell):
    """A cell's text and, when characters that show nothing were taken out from between two of its letters, its
    other readings."""
    return [cell[0]] if len(cell) < 3 else [t for t, _ in readings(cell[0], letter_breaks(cell[0], cell[2]))]


def hidden_names(text, breaks, pairs, names, single, counts):
    """A kept cell's text, after scrub, where characters that show nothing were taken out (at breaks), looked at in
    the other readings of those between two letters and in the two name_reading gives, so a name that only such
    characters joined or split is still found. A name found in any reading becomes [name]: with single (a column kept
    by hand) any word of a name, otherwise two words of one row's names, as full_names finds them."""
    breaks = letter_breaks(text, breaks)
    if not breaks:
        return text
    marked = set()
    views = readings(text, breaks)[1:] + [read_at(text, name_reading(text, breaks, names, most)) for most in (False, True)]
    for view, src in views:
        spans = ([m.span() for m in NAME_WORD.finditer(view) if key(m.group(0)) in names] if single
                 else name_spans(view, pairs))
        for start, end in spans:
            marked |= {src[p] for p in range(start, end) if src[p] >= 0}
    if not marked:
        return text
    out, n, k = [], 0, 0
    while k < len(text):
        if k in marked:
            while k in marked:
                k += 1
            out.append('[name]')
            n += 1
        else:
            out.append(text[k])
            k += 1
    counts['names'] = counts.get('names', 0) + n
    return ''.join(out)


def each_way(pat, text, breaks, keep=False):
    """Where pat matches text in any of its readings (see readings), as spans of text in order, from the end of the
    match's first group with keep (a label stays before the name it replaces), and as one span where matches found in
    different readings overlap."""
    if not breaks:
        return [((m.end(1) if keep else m.start()), m.end()) for m in pat.finditer(text)]
    found = []
    for view, src in readings(text, breaks):
        for m in pat.finditer(view):
            real = [src[p] for p in range((m.end(1) if keep else m.start()), m.end()) if src[p] >= 0]
            if real:
                found.append((real[0], real[-1] + 1))
    spans = []
    for start, end in sorted(found):
        if spans and start < spans[-1][1]:
            spans[-1] = (spans[-1][0], max(end, spans[-1][1]))
        else:
            spans.append((start, end))
    return spans


def put_in(text, breaks, spans, repl):
    """text with each of spans (in order, apart) replaced by repl, and breaks moved to fit: one inside a span goes
    with it."""
    out, at = [], 0
    for start, end in spans:
        out += [text[at:start], repl]
        at = end
    out.append(text[at:])
    moved, k, shift = [], 0, 0
    for b in breaks:
        while k < len(spans) and spans[k][1] <= b:
            shift += len(repl) - (spans[k][1] - spans[k][0])
            k += 1
        if k == len(spans) or b <= spans[k][0]:
            moved.append(b + shift)
    return ''.join(out), tuple(moved)


def scrub(cell, counts, amounts=False, names=None, runs=True, short=False, streets=False):
    """A kept cell with any date, phone, email, link or long number inside it replaced, and capitalized words after a
    person label and a colon. An Excel date cell becomes [date]. A plain amount passes through, and in an amount column
    so does any number, unless characters that show nothing were taken out of the cell (it has a third part), since one
    could have run a number into an amount (5125550134<zero-width space>.50). With streets (a column kept by hand or a
    payer column), a street address or PO box becomes [address]. With short (a column kept by hand), numbers of 4 or 5
    digits become [number] too. With names (the words of every name in the file's name columns), each of those words
    becomes [name], and unless runs is False so does a capitalized full name and any other word with a capital in it
    that doesn't open a sentence. Where characters that show nothing were taken out of the cell (its third part, from
    hidden_breaks), each rule but the name rules reads it in each of its readings (see readings and each_way), so one
    beside a date or inside one can't hide it. The name rules read it as it is, where a word that such a character
    joined to another still has its capital, and hidden_names reads it the other ways afterwards. Returns the text and
    those offsets, moved to fit it."""
    text, breaks = cell[0], (cell[2] if len(cell) > 2 else ())
    if cell[1] is not None:
        counts['dates'] = counts.get('dates', 0) + 1
        return '[date]', ()
    if not short and len(cell) < 3 and (AMOUNT_LIKE.match(text.strip()) or (amounts and NUMBER.match(text.strip()))):
        return text, breaks
    rules = [(pat, repl, what, False) for pat, repl, what in INLINE
             if streets or what != 'street addresses']   # a code, provider or place cell keeps CT, DR or St
    rules.append((LABELED, '[name]', 'labeled names', True))
    if short:
        rules.append((SHORT_NUMBER, '[number]', 'numbers of 4 or 5 digits', True))
    for pat, repl, what, keep in rules:
        spans = each_way(pat, text, breaks, keep)
        if spans:
            text, breaks = put_in(text, breaks, spans, repl)
            counts[what] = counts.get(what, 0) + len(spans)
    if names is not None:
        n = 0
        finds = [lambda t: [m.span() for m in NAME_WORD.finditer(t) if key(m.group(0)) in names]]
        if runs:
            finds += [lambda t: [(m.end(1), m.end()) for m in NAME_RUN.finditer(t)], capital_spans]
        for find in finds:
            spans = find(text)
            if spans:
                text, breaks = put_in(text, breaks, spans, '[name]')
                n += len(spans)
        if n:
            counts['names'] = counts.get('names', 0) + n
    return text, breaks


SECOND_DATE = ('a second date. The days column carries the gap, and this year beside the service year could narrow '
               'down the service date')


# Characters that show nothing are taken out of every cell, so one inside a name can't hide it from the name checks:
# control characters other than tab and line breaks, format characters (a zero-width space, a soft hyphen, a direction
# mark, a byte order mark) and the rest of what Unicode lists as default-ignorable (variation selectors, fillers, tags).
# Other kinds of space read as a space.
HIDDEN_CHARS = re.compile(r'[\x00-\x08\x0e-\x1b\x7f-\x84\x86-\x9f\u00ad\u034f\u0600-\u0605\u061c\u06dd\u070f\u0890\u0891'
                          r'\u08e2\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164'
                          r'\ufe00-\ufe0f\ufeff\uffa0\ufff0-\ufffb\U000110bd\U000110cd\U00013430-\U0001343f'
                          r'\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e0fff]')
ODD_SPACES = re.compile(r'[\x0b\x0c\x1c-\x1f\x85\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]')


HIDDEN_RUN = re.compile(HIDDEN_CHARS.pattern + '+')
LETTER = re.compile('[%s]' % LETTERS)
SPACE_CHAR = re.compile('[ \t\n\r]|' + ODD_SPACES.pattern)        # what clean leaves as a space, a tab or a line break


def clean(v):
    return ODD_SPACES.sub(' ', HIDDEN_CHARS.sub('', v))


def hidden_breaks(v):
    """The offsets in clean(v) where clean took characters that show nothing out from between two characters that
    aren't spaces. Such a character can sit inside a word or a number or between two, so the rules for kept cells and
    the name checks read the cell both ways (see readings)."""
    parts = HIDDEN_RUN.split(v)
    out, at = [], 0
    for k in range(len(parts) - 1):
        at += len(parts[k])
        if parts[k] and parts[k + 1] and not SPACE_CHAR.match(parts[k][-1]) and not SPACE_CHAR.match(parts[k + 1][0]):
            out.append(at)
    return tuple(out)


def letter_breaks(text, breaks):
    """The breaks that sit between two letters of text, the ones that can run two words of a name together."""
    return [b for b in breaks if LETTER.match(text[b - 1]) and LETTER.match(text[b])]


def read_rows(data):
    """(rows, sheet name) from an Excel file, (rows, None) from a CSV, every cell cleaned. A cell that had characters
    that show nothing taken out carries, as a third part, the offsets of those taken out from between two others
    (hidden_breaks), which may be none. A file the reader can't read stops with UNREADABLE, which quotes nothing from
    it, since a parser's own error can quote a cell."""
    if data[:2] == b'PK':
        try:
            rows, sheet = read_xlsx(data)
        except Exception:
            raise Stopped(UNREADABLE) from None
    elif is_x12(decode_text(data)):
        rows, sheet = read_835(decode_text(data)), X12
    else:
        rows, sheet = read_csv(data), None
    out = []
    for r in rows:
        row = []
        for v, d in r:
            t = clean(v)
            b = hidden_breaks(v) if t != v else ()
            row.append((t, d, b) if b or HIDDEN_RUN.search(v) else (t, d))
        out.append(row)
    return out, sheet


def code_value(v):
    """A value as it is coded: trimmed, and a whole number without a trailing .0, so 12345 from one export and
    12345.0 from a copy saved by another program get one code."""
    v = v.strip()
    return v.split('.')[0] if re.fullmatch('-?[0-9]+[.]0', v) else v


def wide_row(rows, h):
    """The number (from 1) of the first CSV row under the header row with a filled cell past the header row's last
    cell, or None. A CSV cell has no column letter, so a comma left unquoted shifts the rest of its row."""
    for k in range(h + 1, len(rows)):
        if any(not is_blank(c) for c in rows[k][len(rows[h]):]):
            return k + 1
    return None


def parse(data):
    """The file read into (sheet name, header row index, headers, data lines, number of lines left out, number of
    copies of the header row left out)."""
    rows, sheet = read_rows(data)
    if not rows:
        raise Stopped(NO_ROWS)
    h = 0 if sheet is X12 else find_header(rows)
    k = wide_row(rows, h) if sheet is None else None
    if k:
        raise Stopped(EXTRA_CELLS % k)
    width = max(len(r) for r in rows)
    headers, seen = [], {}
    for i in range(width):
        name = rows[h][i][0].strip() if i < len(rows[h]) else ''
        name = name or 'Column %d' % (i + 1)
        seen[name] = seen.get(name, 0) + 1
        headers.append(name if seen[name] == 1 else '%s (%d)' % (name, seen[name]))
    body = [r + [('', None)] * (width - len(r)) for r in rows[h + 1:]]
    body = [r for r in body if not all(is_blank(c) for c in r)]
    if sheet is X12:            # every line read from an 835 is a service line: no titles, totals or header copies
        return sheet, h, headers, body, 0, 0
    head = trimmed(rows[h])
    copies = sum(1 for r in body if trimmed(r) == head)        # the header printed again on a later page
    body = [r for r in body if trimmed(r) != head]
    main = main_columns(body)
    lines = [r for r in body if data_row(r, main)]
    codes = [i for i, n in enumerate(headers) if classify(n)[0] == 'code']
    dates = [i for i, n in enumerate(headers) if classify(n)[0] == 'year' or date_column([r[i] for r in body])]
    if lines and (codes or dates) and 10 * sum(1 for r in lines if anchored(r, codes, dates)) >= 9 * len(lines):
        lines = [r for r in lines if anchored(r, codes, dates)]   # nearly every line has one, so a line without is a footer
    footers, body = len(body) - len(lines), lines
    return sheet, h, headers, body, footers, copies


def visit_values(data):
    """The header of the file's first coded column (its visit or encounter number) and that column's distinct raw
    values in file order, or (None, []) when it has none. The watched folder uses it to give files scrubbed in one run
    the same visit codes."""
    sheet, h, headers, body, footers, copies = parse(data)
    for i, n in enumerate(headers):
        if classify(n)[0] == 'code':
            seen, out = set(), []
            for r in body:
                v = code_value(r[i][0])
                if v and v not in seen:
                    seen.add(v)
                    out.append(v)
            return n, out
    return None, []


def shared_visit_map(values, seed=None):
    """One random code per distinct visit value across several files: V plus a number from a shuffled order, so a
    code says nothing about the visit and two files from one run can be matched on it. With no seed the order comes
    from the system's random source (the watched folder); a seed makes it repeatable for the tests."""
    distinct, known = [], set()
    for v in values:
        if v not in known:
            known.add(v)
            distinct.append(v)
    width_n = max(4, len(str(len(distinct))))
    if seed is None:
        order = list(range(len(distinct)))
        secrets.SystemRandom().shuffle(order)
    else:
        order = shuffled(range(len(distinct)), mulberry32((seed ^ 0x5BD1E995) & 0xFFFFFFFF))
    return {distinct[k]: 'V' + str(n + 1).zfill(width_n) for n, k in enumerate(order)}


def run(filename, data, overrides=None, seed=None, visit_map=None):
    """Returns {output file name: text}. overrides maps a column header to keep, drop, code or year. visit_map, from
    shared_visit_map, codes the first coded column for several files alike (the watched folder only)."""
    overrides = overrides or {}
    stem = safe_label(re.sub(r'\.(csv|xlsx|txt|835|edi|era|x12|rmt)$', '', Path(filename).name, flags=re.I))
    sheet, h, headers, body, footers, copies = parse(data)

    cols = []
    for i, name in enumerate(headers):
        action, reason = classify(name)
        filled = [r[i] for r in body if not is_blank(r[i])]
        dates = sum(1 for c in filled if parse_date(c) is not None)
        if action in ('keep', 'drop') and filled and dates >= 0.8 * len(filled) and reason != 'provider details, not the patient':
            if action == 'keep':
                action, reason = 'year', 'holds dates'
            elif reason in ('not recognized', 'a date part finer than the year'):
                reason = 'holds dates of an unknown kind, which could be birth dates (set to Year only if not)'
        if (action, reason) == ('drop', 'not recognized') and filled and all(c[1] is None for c in filled):
            if all(c[0].strip(' \t\r\n').lower() in FLAG_VALUES for c in filled):
                action, reason = 'keep', FLAG
            elif all(status_cell(c[0]) for c in filled):
                action, reason = 'keep', STATUS
        if action == 'keep' and reason not in (CODES_ONLY, FLAG, STATUS):         # a flag or status word is not typed text
            texts = [c[0] for c in filled if not NUMBER.match(c[0].strip())]
            varied = 2 * len(set(texts)) > len(texts)
            names = reason in ('payer or plan details', 'provider details, not the patient')   # their values repeat
            if texts and ((2 * sum(1 for x in texts if typed(x)) >= len(texts) and (varied or not names)) or
                          (len(filled) >= 20 and varied and sum(len(x) for x in texts) > 25 * len(texts))):
                action, reason = 'drop', FREE_TEXT
        auto = action
        coded = classify(name)[1] == CODES_ONLY                # kept by hand or not, a code column holds codes only
        if name in overrides:
            action, reason = overrides[name], 'set by hand' + (', ' + CODES_ONLY if coded and overrides[name] == 'keep' else '')
        cols.append({'i': i, 'name': name, 'action': action, 'reason': reason, 'filled': len(filled),
                     'codes': coded and action == 'keep',
                     'scan': auto == 'drop' and action == 'keep',
                     'runs': not (names_only(name) and classify(name)[1] == FREE_TEXT),
                     'named': name_header(name) and bool((set(tokens(name)) & NAME_HEAD and filled) or any(name_words(c[0]) for c in filled)),
                     'payer': action == 'keep' and classify(name)[1] == 'payer or plan details'})

    if seed is None:
        seed = secrets.randbits(32)                     # the page keeps one per chosen file, so codes hold across changes
    key_rows, prefix_at = [], 0
    for c in cols:
        if c['action'] != 'code':
            continue
        distinct = []
        known = set()
        for r in body:
            v = code_value(r[c['i']][0])
            if v and v not in known:
                known.add(v)
                distinct.append(v)
        width_n = max(4, len(str(len(distinct))))
        prefix = PREFIXES[prefix_at % len(PREFIXES)] + ('' if prefix_at < len(PREFIXES) else str(prefix_at // len(PREFIXES)))
        prefix_at += 1
        c['distinct'] = len(distinct)
        if visit_map is not None and prefix_at == 1:   # the visit column, coded alike across the files of one run
            if any(v not in visit_map for v in distinct):
                raise ValueError('a visit value is missing from the shared visit codes')
            c['map'] = {v: visit_map[v] for v in distinct}
            c['rank'] = {v: int(visit_map[v][1:]) for v in distinct}
            c['shared'] = True
            for v in distinct:
                key_rows.append((c['name'], v, c['map'][v]))
            continue
        order = shuffled(range(len(distinct)), mulberry32((seed + 0x9E3779B9 * (c['i'] + 1)) & 0xFFFFFFFF))
        c['map'] = {distinct[k]: prefix + str(n + 1).zfill(width_n) for n, k in enumerate(order)}
        c['rank'] = {distinct[k]: n for n, k in enumerate(order)}
        for v in distinct:
            key_rows.append((c['name'], v, c['map'][v]))

    # Days between a service date and a payment date, before both are cut to the year
    year_cols = [c for c in cols if c['action'] == 'year']
    svc = next((c for c in year_cols if set(tokens(c['name'])) & W('dos service svc from')), None)
    pay = next((c for c in year_cols if c is not svc and set(tokens(c['name'])) & W(
        'tran trans transaction paid pay payment pmt posted post deposit check remit era process processed')), None)
    derived = 'Days from %s to %s' % (svc['name'], pay['name']) if svc and pay else None
    if derived:                                         # a second year beside the gap could narrow the service date
        for c in year_cols:
            if c is not svc:
                c['action'], c['reason'] = 'drop', SECOND_DATE

    inline, missing_days, unreadable = {}, 0, {}
    out_rows = []
    name_cols = [c['i'] for c in cols if c['named']]
    names, pairs = set(), set()                         # every name in the file, not only the row's own
    for r in body:
        texts = [t for i in name_cols for t in cell_texts(r[i])]   # a cell with characters that show nothing, each way
        every = [w for t in texts for w in words_of(t) if len(w) >= 2]
        names |= set(every)
        ws = [w for t in texts for w in counted_words(t)]   # First Name and Last Name pair up across columns
        if len(set(ws)) >= 2:                           # each distinct word once, so a long cell stays quick
            pairs |= {(a, b) for a in set(ws) for b in set(ws) if a != b}
        else:                                           # too few counted words (Van Zorvia): pair all but two joining words
            pairs |= {(a, b) for a in set(every) for b in set(every) if a != b and not (a in CONNECTORS and b in CONNECTORS)}
    for idx, r in enumerate(body):
        out = []
        for c in cols:
            cell, a = r[c['i']], c['action']
            if a == 'drop':
                continue
            v = cell[0]
            if a == 'code':
                v = c['map'].get(code_value(v), '')
            elif a == 'year':
                d = parse_date(cell)
                if d is None and not is_blank(cell):
                    unreadable[c['name']] = unreadable.get(c['name'], 0) + 1
                v = str(d.year) if d else ''
            elif a == 'age':
                m = re.match(r'\s*([0-9]+)', v) if cell[1] is None else None
                v = ('90+' if int(m.group(1)) > 89 else m.group(1)) if m else ''
            else:
                v, breaks = scrub(cell, inline, c['reason'] == 'an amount or count', names if c['scan'] else None,
                                  c['runs'], c['scan'], c['scan'] or c['payer'])
                if breaks and (names if c['scan'] else pairs):
                    v = hidden_names(v, breaks, pairs, names, c['scan'], inline)
                if not c['scan'] and pairs:
                    v = full_names(v, pairs, inline)
                if c['payer']:
                    lb = letter_breaks(cell[0], cell[2]) if len(cell) > 2 and cell[1] is None else ()
                    v = self_pay(v, inline, [t for t, _ in readings(cell[0], lb)[1:]] if lb else ())
                if c['codes']:
                    v = codes_only(v, inline)
            out.append(v)
        if derived:
            a, b = parse_date(r[svc['i']]), parse_date(r[pay['i']])
            if a and b:
                out.append(str((b - a).days))
            else:
                out.append('')
                missing_days += 1
        first = next((c for c in cols if c['action'] == 'code'), None)
        rank = first['rank'].get(code_value(r[first['i']][0]), -1) if first else None
        out_rows.append((rank, idx, out))
    if any(c['action'] == 'code' for c in cols):
        out_rows.sort(key=lambda x: (x[0], x[1]))
    else:
        order = shuffled(range(len(out_rows)), mulberry32(seed))
        out_rows = [out_rows[k] for k in order]

    out_headers = [c['name'] for c in cols if c['action'] != 'drop'] + ([derived] if derived else [])
    files = {
        stem + '-deidentified.csv': to_csv([out_headers] + [o for _, _, o in out_rows]),
        stem + '-deid-record.txt': record(sheet, h, footers, copies, body, cols, derived, missing_days, inline, unreadable),
        stem + '-visit-code-key.csv': to_csv([['column', 'original value', 'visit code']] +
                                             sorted([list(k) for k in key_rows], key=lambda k: (k[0], k[2]))),
    }
    return files


def to_csv(rows):
    buf = io.StringIO()
    csv.writer(buf, lineterminator='\r\n').writerows(rows)
    return buf.getvalue()


def plural(n, one, many=None):
    return '%s %s' % (format(n, ','), one if n == 1 else (many or one + 's'))


def record(sheet, h, footers, copies, body, cols, derived, missing_days, inline, unreadable):
    has_names = any(c['named'] for c in cols)
    L = ['De-identification record', '',
         'Tool: Serious AI de-identifier v%s. It runs on the computer it is opened on, and nothing is uploaded.' % VERSION,
         'Method: HIPAA Safe Harbor, 45 CFR 164.514(b)(2).',
         (X12_INPUT if sheet is X12 else
          'Input: an Excel (.xlsx) file, its first visible sheet. The file and sheet names are left out of these files, since '
          'either can hold a patient\'s name.' if sheet is not None else 'Input: a CSV file. Its name is left out of '
          'these files, since a file name can hold a patient\'s name.'),
         'Rows: %s, one per service line.' % format(len(body), ',') if sheet is X12 else
         'Rows: %s, under the header row. %s above it left out (report titles).%s%s' % (
             format(len(body), ','), plural(h, 'row'), ' %s under it left out (%s).' % (plural(footers, 'row'), FOOTER)
             if footers else '', ' %s of the header row left out (the header printed again further down).'
             % plural(copies, 'copy', 'copies') if copies else ''),
         '', 'Column by column']
    for c in cols:
        a, n = c['action'], c['name']
        if a == 'code':
            line = 'replaced with random codes, %s. Codes are not made from anything about the patient, and the key stays at the practice.' % plural(c['distinct'], 'distinct value')
            if c.get('shared'):
                line += ' The codes are shared with the other files scrubbed in the same run, so their rows can be matched.'
        elif a == 'year':
            line = 'cut to the year, %s' % plural(c['filled'], 'cell')
            if unreadable.get(n):
                line += ' (%s not readable as a date, left blank)' % format(unreadable[n], ',')
            line += '.'
        elif a == 'age':
            line = 'kept, with ages over 89 shown as 90+.'
        elif a == 'keep':
            line = 'kept (%s).' % c['reason']
        else:
            line = 'dropped (%s).' % c['reason']
        if c['reason'] == 'set by hand':
            line = line.replace(' (set by hand).', '.').rstrip('.') + '. Set by hand.'
        if c['scan'] and not has_names and not c['runs']:
            line += (' It would drop by default. No name check ran: no patient name column was found, and it names a '
                     'payer or code, so its capitalized words stay. Numbers of 4 or 5 digits became [number].')
        elif c['scan']:
            line += ' It would drop by default, so it was checked for names. ' + (
                ('Every name word found in the file\'s name columns became [name], in any alphabet. ' if has_names
                 else 'No patient name column was found to check it against. ') +
                (('So did any capitalized full name and any other word with a capital in it, except the first word of a '
                  'sentence when only its first letter is a capital. ' if has_names else
                  'Any capitalized full name in it became [name], and so did any other word with a capital in it, '
                  'except the first word of a sentence when only its first letter is a capital. ')
                 if c['runs'] else 'It names a payer or code, so its other capitalized words stay. ')
                + 'Numbers of 4 or 5 digits became [number]. Other names can remain.')
        L.append('- %s: %s' % (n, line))
    if derived:
        L.append('- %s: added, worked out before the dates were cut%s. Only the service year sits beside it, so the '
                 'gap can\'t be combined with a second year to narrow down a date.' % (
            derived, ', left blank on %s missing a date' % plural(missing_days, 'row') if missing_days else ''))
    L.append('')
    if inline:
        L.append('Inside kept columns, replaced: ' + ', '.join('%s %s' % (format(v, ','), k) for k, v in inline.items()) + '.')
    else:
        L.append('Inside kept columns: no dates, phone numbers, emails, links or long numbers found.')

    kept = [c for c in cols if c['action'] != 'drop']
    def by(words):
        return [c['name'] for c in cols if c['action'] == 'drop' and set(tokens(c['name'])) & W(words)]
    def note(dropped, none):
        return 'dropped: %s.' % ', '.join(dropped) if dropped else none
    coded = [c['name'] for c in cols if c['action'] == 'code']
    years = [c['name'] for c in cols if c['action'] == 'year']
    L += ['', 'The 18 Safe Harbor identifiers',
          '1. Names: ' + note([c['name'] for c in cols if c['action'] == 'drop' and c['reason'] == NAME_FIELD],
                              'no name column found.')
          + (' In every kept column, two words of one row\'s names from the file\'s name columns that sit side by side, '
             'or with a middle name or joining words like de between, became [name]. A joining word counts only at the '
             'end of its part of a name, unless a row\'s names give fewer than two other words, and then every word pairs '
             'except two joining words together, so a joining word beside the name goes too. A name word on its own, or '
             'two far apart, stays. When a name column holds an organization (a plan, a fund), its words are hidden there too.'
             if has_names else '')
          + ' Capitalized words and initials after a person label and a colon (Patient:, Name:, Signature: and the '
            'like), up to six with joining words like de between, became [name] in every kept column. A label followed '
            'by lowercase words, or a seventh word, stays.'
          + (' A kept payer cell that says self pay and holds more words (a guarantor\'s name, say) became Self pay.'
             if any(c['payer'] for c in cols) else '')
          + (' Any other name typed into a kept payer or provider column stays, so read those columns before sending.'
             if any(c['payer'] or c['reason'] == 'provider details, not the patient' for c in kept) else ''),
          '2. Addresses, cities and ZIP codes: ' + note(by('address addr street city zip zipcode postal'), 'none found.')
          + ' A street address with a house number and a street word (Street, Ave, Rd and the like), and a PO box, '
            'typed inside text kept by hand or a payer cell are replaced. The city, state and ZIP after it, other address '
            'shapes and addresses in other kept columns are not.',
          '3. Dates: ' + ('cut to the year in %s.' % ', '.join(years) if years else 'no date column found.')
          + (' Dropped beside the days column: %s.' % ', '.join(c['name'] for c in cols if c['reason'] == SECOND_DATE)
             if derived else '')
          + (' Birth dates dropped: %s.' % ', '.join(by('dob birth birthdate bday')) if by('dob birth birthdate bday') else '')
          + (' Ages over 89 shown as 90+.' if any(c['action'] == 'age' for c in cols) else ''),
          '4-5. Phone and fax numbers: ' + note(by('phone tel telephone fax mobile cell'), 'no column found') + ('' if by('phone tel telephone fax mobile cell') else '. Any inside kept text are replaced.'),
          '6. Email addresses: ' + note(by('email mail mailing'), 'no column found') + ('' if by('email mail mailing') else '. Any inside kept text are replaced.'),
          '7. Social security numbers: ' + note(by('ssn social'), 'no column found') + ('' if by('ssn social') else '. Any inside kept text are replaced.'),
          '8-11. Medical record, health plan, account, certificate and license numbers, and 18. any other unique number: '
          + ('replaced with random codes in %s.' % ', '.join(coded) if coded else 'no such column found.')
          + ' Long numbers inside kept text are replaced.',
          '12-13. Vehicle and device identifiers: ' + note(by('vehicle vin plate device serial'), 'none found.'),
          '14-15. Web links and IP addresses: ' + note(by('url website ip'), 'no column found') + ('' if by('url website ip') else '. Any inside kept text are replaced.'),
          '16-17. Biometric identifiers and photos: ' + note(by('biometric fingerprint face photo picture image'), 'none in a remittance file.' if sheet is X12 else 'none in a spreadsheet export.'),
          '', 'Columns in the de-identified copy: %s.' % (', '.join(c['name'] for c in kept) or 'none'),
          'Columns dropped: %s.' % (', '.join(c['name'] for c in cols if c['action'] == 'drop') or 'none'),
          '', 'Still the practice\'s call (Safe Harbor\'s second condition, 164.514(b)(2)(ii)): software can\'t know what '
          'the practice knows. Before sending, confirm nobody at the practice knows of a way the remaining details '
          '(a rare procedure, a very small payer) could point to a particular patient. Keep the visit-code key at '
          'the practice and never send it.', '']
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file', help='the CSV or .xlsx export')
    ap.add_argument('--out', default='deidentified', help='folder for the three files (default: deidentified)')
    for a in ('keep', 'drop', 'code', 'year'):
        ap.add_argument('--' + a, action='append', default=[], metavar='COLUMN', help='%s this column, whatever its header says' % a)
    ap.add_argument('--seed', type=int, help=argparse.SUPPRESS)       # tests only: repeatable codes
    args = ap.parse_args(argv)
    overrides = {c: a for a in ('keep', 'drop', 'code', 'year') for c in getattr(args, a)}
    path = Path(args.file)
    data = path.read_bytes()
    try:
        files = run(path.name, data, overrides, args.seed)
    except Stopped as e:
        print('Stopped: %s. Nothing was written.' % stop_text(e), file=sys.stderr)
        return 1
    except Exception as e:      # never print the error's own text: a reader's error can quote a cell
        print("Stopped: the de-identifier hit an error it doesn't expect (%s). Nothing was written." % type(e).__name__,
              file=sys.stderr)
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (out / name).write_bytes(text.encode('utf-8'))
    print('\n'.join(files[next(n for n in files if n.endswith('-deid-record.txt'))].split('\n')[8:]))
    print('Wrote %s to %s. Share only the -deidentified.csv. Keep the key at the practice.' % (', '.join(files), out))


if __name__ == '__main__':
    sys.exit(main())
