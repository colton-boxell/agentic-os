#!/usr/bin/env python3
import sys
import pandas as pd
from pathlib import Path
import PyPDF2
import re
import pdfplumber

sys.path.insert(0, str(Path(__file__).parent))
from categorize import normalize_desc  # noqa: E402

BASE_DIR      = Path(__file__).resolve().parent.parent
RAW_DIR       = BASE_DIR / "raw"
PROCESSED_DIR = BASE_DIR / "processed"
LEDGER_FILE   = PROCESSED_DIR / "ledger.parquet"

_MONTH_NUMS = {
    'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6,
    'JUL': 7, 'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12,
}
_MON_RE = '|'.join(_MONTH_NUMS.keys())

# Matches description strings that are balance summary rows, not real transactions
_SUMMARY_ROW_RE = re.compile(
    r'^(STARTING|CLOSING)\s*BALANCE|^OVERDRAFT\s*LIMIT|^MINIMUM\s*PAYMENT',
    re.IGNORECASE,
)


def extract_text_from_pdf(pdf_path):
    """Extract all text from a PDF via PyPDF2 (used for mortgage/loan fallback)."""
    try:
        with open(pdf_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            return ''.join(page.extract_text() or '' for page in reader.pages)
    except Exception as e:
        print(f"Error extracting text from {pdf_path}: {e}")
        return ''


# ── Chequing / Savings — text-based PDFs (old monthly TD statement format) ────

def _get_chequing_stmt_period(filepath):
    """
    Derive (start_year, end_year, end_month) from a monthly chequing PDF filename.
    Handles Dec→Jan crossover (e.g. Dec_31-Jan_30_2026 → start 2025, end 2026).
    """
    m = re.search(
        r'_([A-Za-z]{3})_\d+-([A-Za-z]{3})_\d+_(\d{4})$',
        filepath.stem, re.IGNORECASE,
    )
    if not m:
        year = pd.Timestamp.now().year
        return year, year, 12
    start_mon = _MONTH_NUMS.get(m.group(1).upper(), 1)
    end_mon   = _MONTH_NUMS.get(m.group(2).upper(), 12)
    end_year  = int(m.group(3))
    start_year = end_year - 1 if start_mon > end_mon else end_year
    return start_year, end_year, end_mon


def _parse_mmmdd(date_str, start_year, end_year, end_month):
    """
    Parse a 'MMMDD' date string (e.g. 'FEB02') with the correct year.
    Dates with month > end_month belong to the prior calendar year on
    year-crossover statements (e.g. DEC on a statement ending in JAN).
    """
    m = re.match(
        r'^(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{1,2})$',
        date_str.strip().upper(),
    )
    if not m:
        return None
    month = _MONTH_NUMS[m.group(1)]
    day   = int(m.group(2))
    year  = start_year if (start_year != end_year and month > end_month) else end_year
    try:
        return pd.Timestamp(year=year, month=month, day=day)
    except ValueError:
        return None


def _process_chequing_pdf_text(filepath):
    """
    Parse a text-extractable TD chequing/savings PDF (old monthly statement format).

    Column layout: Description | Withdrawals | Deposits | Date | Balance
    Uses x-coordinate word positioning from the header row.
    """
    start_year, end_year, end_month = _get_chequing_stmt_period(filepath)

    def _parse_num(s):
        try:
            return float(s.replace('$', '').replace(',', ''))
        except (ValueError, AttributeError):
            return 0.0

    try:
        all_rows = []
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                words = page.extract_words(
                    keep_blank_chars=False, x_tolerance=3, y_tolerance=3
                )
                if not words:
                    continue

                header_date = next(
                    (w for w in words if w['text'].strip().lower() == 'date'), None
                )
                if not header_date:
                    continue

                header_top = header_date['top']

                def _hx(keyword):
                    w = next((w for w in words
                               if w['text'].strip().lower() == keyword
                               and abs(w['top'] - header_top) < 5), None)
                    return w['x0'] if w else None

                with_x = _hx('withdrawals')
                dep_x  = _hx('deposits')
                date_x = header_date['x0']
                bal_x  = _hx('balance')

                if with_x is None or dep_x is None or bal_x is None:
                    continue

                lines: dict = {}
                for w in words:
                    if w['top'] <= header_top + 2:
                        continue
                    key = round(w['top'] / 3) * 3
                    lines.setdefault(key, []).append(w)

                for top_key in sorted(lines.keys()):
                    line_words = sorted(lines[top_key], key=lambda w: w['x0'])
                    desc_parts = []
                    with_parts = []
                    dep_parts  = []
                    date_parts = []

                    for w in line_words:
                        x, t = w['x0'], w['text'].strip()
                        if not t:
                            continue
                        if x < with_x:
                            desc_parts.append(t)
                        elif x < dep_x:
                            with_parts.append(t)
                        elif x < date_x - 8:
                            dep_parts.append(t)
                        elif x < bal_x:
                            date_parts.append(t)

                    if not date_parts:
                        continue
                    date_str = date_parts[0]
                    desc_str = ' '.join(desc_parts).strip()
                    if not desc_str:
                        continue
                    if _SUMMARY_ROW_RE.search(desc_str.replace(' ', '')):
                        continue

                    dt = _parse_mmmdd(date_str, start_year, end_year, end_month)
                    if dt is None:
                        continue

                    withdrawal = _parse_num(with_parts[0]) if with_parts else 0.0
                    deposit    = _parse_num(dep_parts[0])  if dep_parts  else 0.0
                    amount     = deposit - withdrawal
                    if amount == 0.0:
                        continue

                    all_rows.append({
                        'date':         dt,
                        'description':  desc_str,
                        'amount':       amount,
                        'account_type': 'chequing_savings',
                    })

        if not all_rows:
            print(f"  -> No transaction rows extracted from {filepath.name}")
            return pd.DataFrame()

        df = pd.DataFrame(all_rows)
        df = df.dropna(subset=['date'])
        df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
        df = df.dropna(subset=['amount'])
        print(f"  -> {len(df)} rows from {filepath.name}")
        return df
    except Exception as e:
        print(f"Error processing chequing/savings PDF {filepath}: {e}")
        import traceback; traceback.print_exc()
        return pd.DataFrame()


# ── Chequing / Savings — OCR for browser-printed image PDFs (EasyWeb format) ─

# Pattern: "Jun 5, 2026 TD MORTGAGE $308.09 $4,229.89"
_EWEB_LINE_RE = re.compile(
    r'^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),?\s+(\d{4})\s+'
    r'(.+?)\s+'
    r'(\$[\d,]+\.\d{2})\s+'
    r'(\$[\d,]+\.\d{2})',
    re.IGNORECASE,
)

_EWEB_SKIP_RE = re.compile(
    r'transaction\s+description|withdrawals\s+deposits|'
    r'account\s+overview|printed\s*:|as\s+of\s+|'
    r'all\s+transactions\s+from|reset\s+filters|activity\s+manage|'
    r'https?://',
    re.IGNORECASE,
)


def _process_chequing_pdf_ocr(filepath):
    """
    Parse a browser-printed TD EasyWeb chequing/savings PDF using OCR.

    The EasyWeb account overview page lists transactions in reverse chronological
    order: Date | Description | Withdrawals | Deposits | Balance.  Only one of
    Withdrawals/Deposits is non-empty per row, but the OCR collapses both columns
    into a single line.  Sign is determined from the running balance delta:
        signed_amount[i] = balance[i] - balance[i+1]   (display = reverse-chron)
    """
    from pdf2image import convert_from_path
    import pytesseract

    def _parse_dollar(s):
        return float(s.replace('$', '').replace(',', ''))

    print(f"  OCR processing: {filepath.name}")
    try:
        pages = convert_from_path(str(filepath), dpi=200)
    except Exception as e:
        print(f"  Error converting PDF to images: {e}")
        return pd.DataFrame()

    raw_rows = []
    for img in pages:
        text = pytesseract.image_to_string(img, config='--psm 6')
        for line in text.split('\n'):
            line = line.strip()
            if not line or _EWEB_SKIP_RE.search(line):
                continue
            m = _EWEB_LINE_RE.match(line)
            if not m:
                continue
            try:
                date = pd.Timestamp(
                    year=int(m.group(3)),
                    month=_MONTH_NUMS.get(m.group(1).upper()[:3], 0),
                    day=int(m.group(2)),
                )
            except ValueError:
                continue
            if date.month == 0:
                continue

            tx_amount = _parse_dollar(m.group(5))
            balance   = _parse_dollar(m.group(6))
            desc      = re.sub(r'\s+', ' ', m.group(4)).strip()

            raw_rows.append({
                'date':       date,
                'description': desc,
                'tx_amount':  tx_amount,
                'balance':    balance,
            })

    if not raw_rows:
        print(f"  -> No transactions extracted from {filepath.name}")
        return pd.DataFrame()

    # Rows are in reverse-chronological display order across all pages.
    # signed_amount[i] = balance[i] - balance[i+1]  (positive = deposit)
    all_rows = []
    for i in range(len(raw_rows) - 1):
        row      = raw_rows[i]
        next_row = raw_rows[i + 1]
        amount   = round(row['balance'] - next_row['balance'], 2)
        if amount == 0.0:
            continue
        all_rows.append({
            'date':         row['date'],
            'description':  row['description'],
            'amount':       amount,
            'account_type': 'chequing_savings',
        })
    # Last (oldest) row: sign not determinable without prior balance — skip.

    if not all_rows:
        print(f"  -> No signed amounts resolved from {filepath.name}")
        return pd.DataFrame()

    df = pd.DataFrame(all_rows)
    df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
    df = df.dropna(subset=['amount'])
    df = df[df['amount'] != 0.0]
    df = df.sort_values('date').reset_index(drop=True)
    print(f"  -> {len(df)} rows from {filepath.name}")
    return df


def process_chequing_pdf(filepath):
    """
    Route to the appropriate chequing/savings parser.
    Text-extractable PDFs (old monthly statement format) use word-position parsing.
    Image-only PDFs (EasyWeb browser-print) use OCR + balance-delta sign detection.
    """
    try:
        with pdfplumber.open(filepath) as pdf:
            has_text = any(
                len(page.extract_words()) > 0 for page in pdf.pages[:3]
            )
    except Exception:
        has_text = False

    if has_text:
        print(f"  [chequing — text PDF] {filepath.name}")
        return _process_chequing_pdf_text(filepath)
    else:
        print(f"  [chequing — OCR] {filepath.name}")
        return _process_chequing_pdf_ocr(filepath)


# ── TD Aeroplan Visa ───────────────────────────────────────────────────────────

def process_credit_card_pdf(filepath):
    """
    Parse a TD Aeroplan Visa credit card PDF using text extraction.

    Transaction line format:  MON_DD  MON_DD  DESCRIPTION  $X.XX
    Payment line format:      MON_DD  MON_DD  PAYMENT-THANKYOU  -$X.XX

    The FIRST $X.XX on the line is the transaction amount (lazy regex stops there).
    A leading minus sign indicates a payment/credit → positive ledger entry.
    """
    TX_RE  = re.compile(
        rf'^({_MON_RE})(\d{{1,2}})\s+(?:{_MON_RE})\d{{1,2}}\s+(.+?)\s+(-?\$[\d,]+\.\d{{2}})',
        re.IGNORECASE,
    )
    AMT_RE = re.compile(r'-?\$[\d,]+\.\d{2}')

    try:
        print(f"Processing credit card PDF: {filepath.name}")
        with pdfplumber.open(filepath) as pdf:
            full_text = '\n'.join(page.extract_text() or '' for page in pdf.pages)

        if not full_text.strip():
            print(f"  -> No text extractable from {filepath.name} (scanned image)")
            return pd.DataFrame()

        sd_match = re.search(
            r'STATEMENTDATE[:\s]*(\w+)\s*(\d+)[,\s]+(\d{4})',
            full_text, re.IGNORECASE,
        )
        stmt_year  = int(sd_match.group(3))     if sd_match else pd.Timestamp.now().year
        stmt_month = _MONTH_NUMS.get(
            sd_match.group(1).upper()[:3], 1
        ) if sd_match else 1

        sp_match = re.search(
            r'STATEMENTPERIOD[:\s]*\w+\s*\d+[,\s]+(\d{4})',
            full_text, re.IGNORECASE,
        )
        period_start_year = int(sp_match.group(1)) if sp_match else stmt_year

        all_rows = []
        for line in full_text.split('\n'):
            line = line.strip()
            if not AMT_RE.search(line):
                continue
            m = TX_RE.match(line)
            if not m:
                continue

            tx_month_str = m.group(1).upper()
            tx_day       = int(m.group(2))
            description  = m.group(3).strip()
            amt_str      = m.group(4)
            is_payment   = amt_str.startswith('-')
            try:
                abs_amount = float(re.sub(r'[^\d.]', '', amt_str))
            except ValueError:
                continue

            ledger_amount = abs_amount if is_payment else -abs_amount
            tx_month = _MONTH_NUMS.get(tx_month_str, 1)
            year = (period_start_year
                    if (tx_month > stmt_month and stmt_year != period_start_year)
                    else stmt_year)
            try:
                date = pd.Timestamp(year=year, month=tx_month, day=tx_day)
            except ValueError:
                continue

            all_rows.append({
                'date':         date,
                'description':  description,
                'amount':       ledger_amount,
                'account_type': 'credit_card',
            })

        if not all_rows:
            print(f"  -> No transactions extracted from {filepath.name}")
            return pd.DataFrame()

        df = pd.DataFrame(all_rows)
        df = df.dropna(subset=['date'])
        print(f"  -> {len(df)} transactions from {filepath.name}")
        return df

    except Exception as e:
        print(f"Error processing credit card PDF {filepath}: {e}")
        import traceback; traceback.print_exc()
        return pd.DataFrame()


# ── PC Mastercard ──────────────────────────────────────────────────────────────

def process_pc_mastercard_pdf(filepath):
    """
    Parse a PC World Mastercard PDF statement.

    Transaction format:
        dd/mm  dd/mm  DESCRIPTION  $AMOUNT     ← charge (positive on statement)
        dd/mm  dd/mm  DESCRIPTION  -$AMOUNT    ← payment/credit (negative on statement)
    """
    _PC_MONTHS = {
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
    }
    TX_RE = re.compile(
        r'^(\d{2})/(\d{2})\s+\d{2}/\d{2}\s+(.+?)\s+(-?\$[\d,]+\.\d{2})'
    )
    SKIP_RE = re.compile(
        r'Total\s+payment\s+activity|dd/mm\s+dd/mm|'
        r'Account\s*activity|^\d{4}\s+\d{4}\s+\d{4}',
        re.IGNORECASE,
    )

    try:
        print(f"Processing PC Mastercard PDF: {filepath.name}")
        with pdfplumber.open(filepath) as pdf:
            full_text = '\n'.join(page.extract_text() or '' for page in pdf.pages)

        if not full_text.strip():
            print(f"  -> No text extractable from {filepath.name} (scanned image)")
            return pd.DataFrame()

        period_m = re.search(
            r'Statement period:\s*(\w+\.?)\s+\d+,\s+(\d{4})\s*-\s*(\w+\.?)\s+\d+,\s+(\d{4})',
            full_text, re.IGNORECASE,
        )
        if period_m:
            start_year  = int(period_m.group(2))
            end_year    = int(period_m.group(4))
            start_month = _PC_MONTHS.get(period_m.group(1).lower().rstrip('.')[:3], 1)
            end_month   = _PC_MONTHS.get(period_m.group(3).lower().rstrip('.')[:3], 12)
        else:
            date_m = re.search(
                r'Statement date:\s*(\w+\.?)\s+\d+,\s+(\d{4})',
                full_text, re.IGNORECASE,
            )
            end_year    = int(date_m.group(2)) if date_m else pd.Timestamp.now().year
            end_month   = _PC_MONTHS.get(
                date_m.group(1).lower().rstrip('.')[:3], 12
            ) if date_m else 12
            start_year, start_month = end_year, end_month

        all_rows = []
        for line in full_text.split('\n'):
            line = line.strip()
            if SKIP_RE.search(line):
                continue
            m = TX_RE.match(line)
            if not m:
                continue

            tx_day   = int(m.group(1))
            tx_month = int(m.group(2))
            desc     = m.group(3).strip()
            amt_str  = m.group(4)

            year = start_year if (start_year != end_year and tx_month > end_month) else end_year
            try:
                date = pd.Timestamp(year=year, month=tx_month, day=tx_day)
            except ValueError:
                continue

            is_payment = amt_str.startswith('-')
            try:
                abs_amount = float(re.sub(r'[^\d.]', '', amt_str))
            except ValueError:
                continue

            if abs_amount == 0:
                continue

            ledger_amount = abs_amount if is_payment else -abs_amount
            all_rows.append({
                'date':         date,
                'description':  desc,
                'amount':       ledger_amount,
                'account_type': 'credit_card',
            })

        if not all_rows:
            print(f"  -> No transactions extracted from {filepath.name}")
            return pd.DataFrame()

        df = pd.DataFrame(all_rows)
        df = df.dropna(subset=['date'])
        df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
        df = df.dropna(subset=['amount'])
        print(f"  -> {len(df)} transactions from {filepath.name}")
        return df

    except Exception as e:
        print(f"Error processing PC Mastercard PDF {filepath}: {e}")
        import traceback; traceback.print_exc()
        return pd.DataFrame()


# ── TD Line of Credit (Unsecured Revolving) ───────────────────────────────────

def process_line_of_credit_pdf(filepath):
    """
    Parse a TD unsecured line of credit (LOC) PDF statement.

    Activity section format (on page 2):
        Date  Description  Amount ($)
        Dec30  RENTER'S Z8R5X3  1,350.00     ← charge/advance (positive)
        Jan02  PYT+INS:89286245896  -51.36   ← payment/credit  (negative)
        Dec31  INTEREST  26.64               ← interest expense (positive)
        Dec31  CLOSINGBALANCE  3,079.33      ← skip

    Sign convention (consistent with credit card parsers):
        Positive statement amount → negative in ledger (money leaving / debt taken)
        Negative statement amount → positive in ledger (payment reducing debt)

    Internal transfers (TFR-FR/TFR-TO chequing) appear on both sides of the
    chequing↔LOC relationship and net to zero in the combined ledger.
    """
    # Matches: "Dec30 DESCRIPTION 1,350.00" or "Jan02 DESCRIPTION -51.36"
    # Month may be separated from day by a space (Jan 01) or not (Dec30).
    TX_RE = re.compile(
        r'^([A-Za-z]{3})\s*(\d{1,2})\s+(.+?)\s+([-]?[\d,]+\.\d{2})\s*$'
    )
    _SKIP_DESCS = re.compile(
        r'^(OPENINGBALANCE|CLOSINGBALANCE|CLOSEACCOUNT|OPENINGB|CLOSINGB)',
        re.IGNORECASE,
    )

    try:
        print(f"Processing line of credit PDF: {filepath.name}")
        with pdfplumber.open(filepath) as pdf:
            full_text = '\n'.join(page.extract_text() or '' for page in pdf.pages)

        if not full_text.strip():
            print(f"  -> No text extractable from {filepath.name}")
            return pd.DataFrame()

        # Extract year and end-month from filename — more reliable than PDF text
        # Filename pattern: ..._Mon_DD_YYYY.pdf  e.g. ..._Aug_31_2025.pdf
        fn_m = re.search(
            r'_([A-Za-z]{3})_\d+_(\d{4})\.pdf$',
            filepath.name, re.IGNORECASE,
        )
        if fn_m:
            end_month  = _MONTH_NUMS.get(fn_m.group(1).upper(), 12)
            start_year = end_year = int(fn_m.group(2))
        else:
            # Fallback: flexible text regex (handles compact "2024to" form)
            period_m = re.search(
                r'Statement Period[:\s]*(\w+)\s*\d+,?\s*(\d{4})\s*to\s*(\w+)\s*\d+,?\s*(\d{4})',
                full_text, re.IGNORECASE,
            )
            if period_m:
                start_year = int(period_m.group(2))
                end_year   = int(period_m.group(4))
                end_month  = _MONTH_NUMS.get(period_m.group(3).upper()[:3], 12)
            else:
                end_year   = pd.Timestamp.now().year
                start_year = end_year
                end_month  = 12

        # Only parse lines in the ACTIVITY section
        in_activity = False
        all_rows = []
        for line in full_text.split('\n'):
            line = line.strip()
            if re.match(r'^ACTIVITY', line, re.IGNORECASE):
                in_activity = True
                continue
            if not in_activity:
                continue
            if re.match(r'^(Total\s+New\s+Advances|INTEREST\s+FOR\s+THE)', line, re.IGNORECASE):
                break  # end of activity section

            # Skip header and summary rows
            if re.match(r'^(Activity|Date\s+Description|Activity\s+Date)', line, re.IGNORECASE):
                continue

            m = TX_RE.match(line)
            if not m:
                continue

            month_str = m.group(1).upper()
            month     = _MONTH_NUMS.get(month_str, 0)
            if month == 0:
                continue

            day  = int(m.group(2))
            desc = m.group(3).strip()

            # Remove spaces that pdfplumber collapses (e.g. "OPENINGBALANCE")
            desc_nospace = re.sub(r'\s+', '', desc).upper()
            if _SKIP_DESCS.match(desc_nospace):
                continue

            try:
                stmt_amount = float(m.group(4).replace(',', ''))
            except ValueError:
                continue

            # Year: if statement crosses Dec→Jan, dates > end_month are prior year
            year = start_year if (start_year != end_year and month > end_month) else end_year
            try:
                date = pd.Timestamp(year=year, month=month, day=day)
            except ValueError:
                continue

            # Positive on statement = draw/charge → negative in ledger
            # Negative on statement = payment → positive in ledger
            ledger_amount = -stmt_amount

            if ledger_amount == 0.0:
                continue

            all_rows.append({
                'date':         date,
                'description':  desc,
                'amount':       ledger_amount,
                'account_type': 'line_of_credit',
            })

        if not all_rows:
            print(f"  -> No transactions extracted from {filepath.name}")
            return pd.DataFrame()

        df = pd.DataFrame(all_rows)
        df = df.dropna(subset=['date'])
        df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
        df = df.dropna(subset=['amount'])
        print(f"  -> {len(df)} transactions from {filepath.name}")
        return df

    except Exception as e:
        print(f"Error processing line of credit PDF {filepath}: {e}")
        import traceback; traceback.print_exc()
        return pd.DataFrame()


# ── Mortgage / Consolidation Loan ─────────────────────────────────────────────

def process_mortgage_loan(filepath):
    """Mortgage/loan PDFs — transaction parsing not yet implemented."""
    fn_lower = filepath.name.lower()
    account_type = 'mortgage' if 'mortgage' in fn_lower else 'loan'
    print(f"Skipping {account_type} PDF (transaction parsing not implemented): {filepath.name}")
    return pd.DataFrame()


# ── Main file reader ───────────────────────────────────────────────────────────

def read_all_files():
    """Scan raw/*.pdf (flat) and return a combined, deduplicated DataFrame."""
    all_data = []

    pdf_files = sorted(RAW_DIR.glob('*.pdf'))
    if not pdf_files:
        print(f"No PDF files found in {RAW_DIR}")
        return pd.DataFrame()

    print(f"\nFound {len(pdf_files)} PDF(s) in {RAW_DIR}")

    for file in pdf_files:
        fn       = file.name
        fn_upper = fn.upper()
        fn_lower = fn.lower()

        if (fn_upper.startswith('TD_MINIMUM_CHEQUING_ACCOUNT_')
                or 'SAVINGS_ACCOUNT' in fn_upper
                or 'COMPANION_SAVINGS' in fn_upper
                or (fn_upper.startswith('TD_') and 'SAVINGS' in fn_upper)
                or fn_upper.startswith('TD_CHEQUING_')
                or (fn_upper.startswith('TD_') and 'CHEQUING' in fn_upper)):
            df = process_chequing_pdf(file)

        elif (fn_upper.startswith('TD_AEROPLAN_VISA_INFINITE_')
              or (fn_upper.startswith('TD_') and 'VISA' in fn_upper)):
            print(f"  [credit_card/td_visa] {fn}")
            df = process_credit_card_pdf(file)

        elif fn_upper.startswith('PC_MASTERCARD_') or 'MASTERCARD' in fn_upper:
            print(f"  [credit_card/pc_mc] {fn}")
            df = process_pc_mastercard_pdf(file)

        elif 'LINE_OF_CREDIT' in fn_upper or 'LOC' in fn_upper:
            print(f"  [line_of_credit] {fn}")
            df = process_line_of_credit_pdf(file)

        elif 'mortgage' in fn_lower:
            print(f"  [mortgage] {fn}")
            df = process_mortgage_loan(file)

        elif 'loan' in fn_lower or 'consolidation' in fn_lower:
            print(f"  [loan] {fn}")
            df = process_mortgage_loan(file)

        else:
            print(f"  [unrecognised — skipping] {fn}")
            continue

        if not df.empty:
            all_data.append(df)
        else:
            print(f"    (no rows extracted)")

    if not all_data:
        print("No data files found to process")
        return pd.DataFrame()

    print(f"\nCombining {len(all_data)} DataFrames...")
    combined = pd.concat(all_data, ignore_index=True)

    combined['description'] = combined['description'].astype(str).str.strip()
    combined['date']        = pd.to_datetime(combined['date'], errors='coerce')
    combined = combined.dropna(subset=['date'])
    combined['amount'] = pd.to_numeric(combined['amount'], errors='coerce')
    combined = combined.dropna(subset=['amount'])

    # Dedup: collapse PDF/source variants of the same transaction to the same key
    import re as _re
    _CITY_SUFFIXES = sorted((
        'edmonton', 'calgary', 'vancouver', 'toronto', 'winnipeg',
        'ottawa', 'montreal', 'lethbridge', 'reddeer', 'fortmcmurray',
        'medicinehat', 'leduc', 'sprucegrove', 'strathmore', 'aldersyde',
        'innisfail', 'stpaul', 'nisku', 'redcliff', 'cochrane', 'okotoks',
        'canada', 'alberta', 'ab', 'bc', 'on', 'qc', 'sk', 'mb',
        'stockholm', 'london', 'swe', 'gbp', 'gb', 'us', 'usa',
        'amazonca', 'downtowntor', 'downtown',
    ), key=len, reverse=True)

    def _dedup_key(s):
        s = str(s).lower()
        s = _re.sub(r'g\.co/\S+', '', s)
        k = _re.sub(r'[^a-z]', '', s)
        prev = None
        while k != prev:
            prev = k
            for suffix in _CITY_SUFFIXES:
                if k.endswith(suffix):
                    k = k[:-len(suffix)]
                    break
        return k[:12]

    before = len(combined)
    combined['_dedup_key'] = combined['description'].apply(_dedup_key)
    combined = combined.drop_duplicates(
        subset=['date', '_dedup_key', 'amount'], keep='last'
    )
    combined = combined.drop(columns=['_dedup_key'])
    after = len(combined)
    if before != after:
        print(f"Removed {before - after} duplicate rows")

    combined = combined.sort_values('date').reset_index(drop=True)
    print(f"Total rows after processing: {len(combined)}")
    print(f"Date range: {combined['date'].min().date()} to {combined['date'].max().date()}")
    print(f"Account types: {sorted(combined['account_type'].unique())}")
    return combined


def main():
    print("=== Starting Financial Data Ingestion ===")
    df_new = read_all_files()

    if df_new.empty:
        print("No new data to ingest.")
        return

    print(f"\nRead {len(df_new)} rows from source files")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df_new.to_parquet(LEDGER_FILE, index=False)
    print(f"Ledger written to {LEDGER_FILE}")

    if 'account_type' in df_new.columns:
        print("\n=== Ingestion Summary ===")
        summary = df_new.groupby('account_type').agg(
            transactions=('amount', 'count'),
            total=('amount', 'sum'),
        ).round(2)
        print(summary)
        print(f"\nDate range: {df_new['date'].min().date()} to {df_new['date'].max().date()}")


if __name__ == "__main__":
    main()
