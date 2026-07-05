#!/usr/bin/env python3
"""
Personal finance pipeline: maps the transaction ledger to the personal
wealth taxonomy, reconciles the balance sheet, and emits a validated JSON
report conforming to the output schema.

Taxonomy leaf-nodes (Section 2 of the pipeline spec):
  Balance Sheet  →  Liquid / Investment / Use Assets,
                    Short-Term / Long-Term Liabilities
  Cash Flow      →  Gross Inflows, Fixed / Variable / Discretionary /
                    Tax Outflows, Financing Inflows
"""
import re
import sys
import json
import yaml
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from categorize import categorize_transaction  # noqa: E402

BASE_DIR      = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "processed"
LEDGER_FILE   = PROCESSED_DIR / "ledger.parquet"
CONDO_FILE    = BASE_DIR / "condo_value.yaml"
BALANCE_FILE  = BASE_DIR / "balance.yaml"
OUTPUT_FILE   = BASE_DIR / "output" / "pipeline_output.json"

# Amount below which an unexplained NW delta is accepted as rounding / timing.
NET_WORTH_TOLERANCE = 50.0

# ── Taxonomy sets ─────────────────────────────────────────────────────────────

# Operating inflows: used for savings-rate and net-cash-flow calculations.
# Revenue_Loan_Proceeds is deliberately excluded — it is a financing inflow
# (borrowed money) and would distort the savings rate if included here.
INFLOW_CATS = {
    'Revenue_Salary',
    'Revenue_Other_Income',
    'Revenue_Refunds',
    'Revenue_Education_Funding',
    'Revenue_Interest_Income',
    'Revenue_Other',
}

# Financing inflows: loan / line-of-credit draws — tracked separately.
FINANCING_INFLOW_CATS = {
    'Revenue_Loan_Proceeds',
}

FIXED_OUTFLOW_CATS = {
    'Expense_Liability_Repayment',   # mortgage / loan principal + interest combined
    'Expense_Interest',
    'Expense_Utilities_Phone',
    'Expense_Internet',
    'Expense_Insurance',
}
VARIABLE_OUTFLOW_CATS = {
    'Expense_Food_Groceries',
    'Expense_Utilities',
    'Expense_Transport_Fuel',
    'Expense_Transport_Public',
    'Expense_Transport_Parking',
    'Expense_Transport_Rental',
    'Expense_Maintenance',
}
DISCRETIONARY_OUTFLOW_CATS = {
    'Expense_Food_Dining',
    'Expense_Food_Coffee',
    'Expense_Discretionary_Shopping',
    'Expense_Fees_Services',
    'Expense_Other',
}
TAX_CATS = {
    'Expense_Tax_Payroll',
    'Expense_Tax_Income',
    'Expense_Tax_Property',
}
EXCLUDED_CATS = {'Transfer_Internal'}  # net-zero within ledger; excluded from P&L

# Corporate concepts that are parsing anomalies in a personal ledger.
CORPORATE_ANOMALY_CATS = {
    'COGS', 'Inventory', 'Revenue_Product',
    'Expense_COGS', 'Expense_Depreciation_Asset',
}

ALL_KNOWN_CATS = (
    INFLOW_CATS | FINANCING_INFLOW_CATS | FIXED_OUTFLOW_CATS |
    VARIABLE_OUTFLOW_CATS | DISCRETIONARY_OUTFLOW_CATS | TAX_CATS | EXCLUDED_CATS |
    {'Revenue_Interest_Income', 'Revenue_Loan_Proceeds'}
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _cat_sum(df, cats):
    """Sum the amount column for rows whose category is in `cats`."""
    return float(df.loc[df['category'].isin(cats), 'amount'].sum())


def _load_condo():
    if CONDO_FILE.exists():
        with open(CONDO_FILE) as f:
            return yaml.safe_load(f) or {}
    return {}


def _parse_amount(val):
    """Strip $ and , from a YAML value and return a float."""
    return float(re.sub(r'[$,]', '', str(val)))


def _classify_balance_key(key):
    """Map a balance.yaml key to 'liquid', 'credit_card', or 'loan'."""
    k = key.lower()
    if any(t in k for t in ('chequing', 'checking', 'savings')):
        return 'liquid'
    if any(t in k for t in ('visa', 'mastercard', 'credit_card', 'amex', 'cc_')):
        return 'credit_card'
    if any(t in k for t in ('loan', 'loc', 'line_of_credit', 'heloc')):
        return 'loan'
    return None


def _load_balances():
    """
    Read balance.yaml and return aggregated balance and interest data.
    Returns None if the file is absent.

    Returned dict keys:
      liquid         — total chequing + savings
      credit_cards   — total CC balance owed
      loans          — total non-mortgage loan balance owed
      interest_items — list of {name, balance, rate, monthly_interest}
    Values in the YAML may include $ prefixes and , separators — these are stripped.
    """
    if not BALANCE_FILE.exists():
        return None
    with open(BALANCE_FILE) as f:
        raw = yaml.safe_load(f) or {}

    rates = {}
    if isinstance(raw.get('interest_rates'), dict):
        rates = {k: float(v) for k, v in raw['interest_rates'].items()}

    result = {'liquid': 0.0, 'credit_cards': 0.0, 'loans': 0.0, 'interest_items': []}
    for key, val in raw.items():
        if key in ('as_of', 'interest_rates'):
            continue
        bucket = _classify_balance_key(key)
        if bucket is None:
            continue
        balance = _parse_amount(val)
        if bucket == 'liquid':
            result['liquid'] += balance
        elif bucket == 'credit_card':
            result['credit_cards'] += balance
            rate = rates.get(key)
            if rate:
                result['interest_items'].append({
                    'name': key, 'balance': balance, 'rate': rate,
                    'monthly_interest': round(balance * rate / 12, 2),
                })
        elif bucket == 'loan':
            result['loans'] += balance
            rate = rates.get(key)
            if rate:
                result['interest_items'].append({
                    'name': key, 'balance': balance, 'rate': rate,
                    'monthly_interest': round(balance * rate / 12, 2),
                })
    return result


def _empty_result(message):
    zero_bs = {k: 0.0 for k in [
        'total_liquid_assets', 'total_investment_assets', 'total_use_assets',
        'total_short_term_liabilities', 'total_long_term_liabilities', 'calculated_net_worth',
    ]}
    zero_cf = {k: 0.0 for k in [
        'total_gross_inflows', 'total_fixed_outflows', 'total_variable_outflows',
        'total_discretionary_outflows', 'total_tax_outflows', 'net_cash_flow_surplus',
    ]}
    return {
        'pipeline_execution': 'FAILED',
        'data_integrity_metrics': {
            'unmapped_accounts_detected': 0,
            'net_worth_reconciled':       False,
            'savings_rate_percentage':    0.0,
        },
        'statements': {'balance_sheet': zero_bs, 'cash_flow': zero_cf},
        'refinement_logs': [{'severity': 'ERROR', 'account_or_tx_id': 'PIPELINE',
                              'message': message}],
    }


# ── Core computations ─────────────────────────────────────────────────────────

def build_balance_sheet(df_all, condo, as_of, balances=None):
    """
    Derives a point-in-time balance sheet.

    When `balances` (from balance.yaml) is provided, liquid assets, credit-card
    liabilities, and loan liabilities are taken directly from those real account
    balances.  The mortgage and condo value still come from condo_value.yaml.

    Without `balances`, all figures are computed from the transaction ledger
    assuming a $0 opening balance — useful for the YTD-beginning snapshot.
    """
    if balances is not None:
        total_liquid   = round(balances['liquid'], 2)
        st_liabilities = round(balances['credit_cards'], 2)
        extra_loans    = round(balances['loans'], 2)
    else:
        snap = df_all[df_all['date'] <= as_of]
        if 'account_type' in snap.columns:
            liquid = float(snap[snap['account_type'] == 'chequing_savings']['amount'].sum())
            cc_net = float(snap[snap['account_type'] == 'credit_card']['amount'].sum())
        else:
            liquid = float(snap['amount'].sum())
            cc_net = 0.0
        total_liquid   = round(max(0.0, liquid), 2)
        st_liabilities = round(max(0.0, -cc_net), 2)
        extra_loans    = 0.0

    total_investment = 0.0
    total_use_assets = round(float(condo.get('market_value', 0.0)), 2)
    lt_liabilities   = round(
        float(condo.get('mortgage_balance', 0.0)) + extra_loans, 2
    )

    net_worth = round(
        total_liquid + total_investment + total_use_assets
        - st_liabilities - lt_liabilities,
        2,
    )
    return {
        'total_liquid_assets':          total_liquid,
        'total_investment_assets':      total_investment,
        'total_use_assets':             total_use_assets,
        'total_short_term_liabilities': st_liabilities,
        'total_long_term_liabilities':  lt_liabilities,
        'calculated_net_worth':         net_worth,
    }


def build_cash_flow(df_ytd):
    """
    Builds the cash flow statement for the supplied YTD DataFrame.
    Outflows are stored as negative amounts in the ledger; abs() is applied
    so all fields in the output schema carry positive magnitudes.

    Financing inflows (loan proceeds) are reported separately and excluded
    from gross_inflows so the savings rate reflects earned income only.
    """
    total_inflows       = round(_cat_sum(df_ytd, INFLOW_CATS), 2)
    total_financing_in  = round(_cat_sum(df_ytd, FINANCING_INFLOW_CATS), 2)
    total_fixed         = round(abs(_cat_sum(df_ytd, FIXED_OUTFLOW_CATS)), 2)
    total_variable      = round(abs(_cat_sum(df_ytd, VARIABLE_OUTFLOW_CATS)), 2)
    total_discretionary = round(abs(_cat_sum(df_ytd, DISCRETIONARY_OUTFLOW_CATS)), 2)
    total_tax           = round(abs(_cat_sum(df_ytd, TAX_CATS)), 2)
    net_surplus         = round(
        total_inflows - total_fixed - total_variable - total_discretionary - total_tax,
        2,
    )
    return {
        'total_gross_inflows':          total_inflows,
        'total_financing_inflows':      total_financing_in,
        'total_fixed_outflows':         total_fixed,
        'total_variable_outflows':      total_variable,
        'total_discretionary_outflows': total_discretionary,
        'total_tax_outflows':           total_tax,
        'net_cash_flow_surplus':        net_surplus,
    }


def check_unmapped(df_ytd, logs):
    """
    Strict category typecasting (spec §3.1): every category present in the
    YTD data must map to a taxonomy leaf-node.  Corporate concepts are ERROR;
    unrecognised personal categories are WARNING.
    """
    present   = set(df_ytd['category'].unique())
    anomalies = present & CORPORATE_ANOMALY_CATS
    unknown   = present - ALL_KNOWN_CATS - CORPORATE_ANOMALY_CATS
    count = 0

    for cat in sorted(anomalies):
        n = int((df_ytd['category'] == cat).sum())
        logs.append({
            'severity': 'ERROR',
            'account_or_tx_id': cat,
            'message': (
                f"Corporate/non-personal category '{cat}' found in {n} transaction(s). "
                "Parsing anomaly — review source data for misrouted corporate account feeds."
            ),
        })
        count += 1

    for cat in sorted(unknown):
        n = int((df_ytd['category'] == cat).sum())
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': cat,
            'message': (
                f"Category '{cat}' ({n} transaction(s)) does not map to any personal "
                "finance taxonomy leaf-node.  Manual classification required."
            ),
        })
        count += 1

    return count


def check_net_worth_consistency(beg_nw, end_nw, net_cash_flow, logs):
    """
    Net worth consistency check (spec §3.3):
      Net_Worth_Ending = Net_Worth_Beginning + Net_Cash_Flow + Asset_Appreciation

    Asset appreciation (condo price movements) is not captured in the
    transaction ledger, so any delta beyond NET_WORTH_TOLERANCE is flagged
    as an unexplained discrepancy rather than a hard failure.
    """
    nw_delta    = round(end_nw - beg_nw, 2)
    unexplained = round(nw_delta - net_cash_flow, 2)
    reconciled  = abs(unexplained) <= NET_WORTH_TOLERANCE

    if not reconciled:
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': 'NET_WORTH_RECONCILIATION',
            'message': (
                f"Net worth delta (${nw_delta:,.2f}) differs from net cash flow "
                f"(${net_cash_flow:,.2f}) by ${unexplained:,.2f} "
                f"(tolerance: ${NET_WORTH_TOLERANCE:,.2f}). "
                "Possible causes: untracked asset appreciation/depreciation, "
                "incomplete account coverage (one side of a transfer absent "
                "from ledger), or unrecorded account opening balances."
            ),
        })
    return reconciled


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    logs = []

    # Guard: ledger must exist
    if not LEDGER_FILE.exists():
        result = _empty_result(
            f'Ledger not found at {LEDGER_FILE}. Run scripts/ingest.py first.'
        )
        OUTPUT_FILE.write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        return result

    # ── Load & sanitise ───────────────────────────────────────────────────
    df = pd.read_parquet(LEDGER_FILE)
    df['date']   = pd.to_datetime(df['date'])
    if df['date'].dt.tz is not None:
        df['date'] = df['date'].dt.tz_convert(None)
    df['amount'] = pd.to_numeric(df['amount'], errors='coerce')
    df = df.dropna(subset=['date', 'amount'])

    if df.empty:
        result = _empty_result('Ledger is empty after cleaning.')
        OUTPUT_FILE.write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        return result

    # ── Categorise ────────────────────────────────────────────────────────
    if 'category' not in df.columns:
        df['category'] = df.apply(categorize_transaction, axis=1)

    # ── Define period window (Year-to-Date) ───────────────────────────────
    period_end = df['date'].max()
    ytd_start  = pd.Timestamp(year=period_end.year, month=1, day=1)
    df_ytd     = df[df['date'] >= ytd_start]

    if df_ytd.empty:
        result = _empty_result(
            f'No transactions found in the YTD window '
            f'({ytd_start.date()} – {period_end.date()}).'
        )
        OUTPUT_FILE.write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        return result

    # ── §3.1 — Strict category typecasting ───────────────────────────────
    unmapped_count = check_unmapped(df_ytd, logs)

    # ── Structural data coverage warnings ────────────────────────────────
    if not df_ytd['category'].isin(TAX_CATS).any():
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': 'TAX_OUTFLOWS',
            'message': (
                'No tax outflow transactions (payroll, income, property) detected in '
                f'the YTD window ({ytd_start.date()} – {period_end.date()}). '
                'Savings rate and net cash flow will be overstated if taxes are '
                'deducted at source and not reflected in the ledger.'
            ),
        })

    has_account_type = 'account_type' in df.columns
    if not has_account_type or not df['account_type'].isin({'brokerage', 'retirement'}).any():
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': 'INVESTMENT_ASSETS',
            'message': (
                'No brokerage or retirement account transactions found. '
                'total_investment_assets is reported as $0.00. '
                'Import investment account CSV feeds to complete the balance sheet.'
            ),
        })

    # ── Supplementary asset/liability data ───────────────────────────────
    condo    = _load_condo()
    balances = _load_balances()
    if balances is None:
        logs.append({
            'severity': 'INFO',
            'account_or_tx_id': 'BALANCE_FILE',
            'message': (
                f'balance.yaml not found at {BALANCE_FILE}. '
                'Liquid assets and liabilities are approximated from the transaction '
                'ledger assuming a $0 opening balance. '
                'Create balance.yaml with current account balances for an accurate balance sheet.'
            ),
        })
    if not condo:
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': 'CONDO_VALUE_FILE',
            'message': (
                f'condo_value.yaml not found at {CONDO_FILE}. '
                'Real-estate use assets and mortgage liability reported as $0.00. '
                'Create condo_value.yaml with market_value and mortgage_balance keys.'
            ),
        })

    # ── Compute statements ────────────────────────────────────────────────
    ytd_cutoff   = ytd_start - pd.Timedelta(days=1)
    bs_beginning = build_balance_sheet(df, condo, ytd_cutoff)           # ledger-computed (for delta)
    bs_ending    = build_balance_sheet(df, condo, period_end, balances)  # real balances when available
    cf           = build_cash_flow(df_ytd)

    # ── §3.2 — Net cash flow routing check ───────────────────────────────
    # Surplus should increase liquid assets or decrease liabilities.
    # We verify by comparing the balance sheet delta to the cash flow statement.
    liquid_delta   = round(bs_ending['total_liquid_assets']
                           - bs_beginning['total_liquid_assets'], 2)
    st_liab_delta  = round(bs_ending['total_short_term_liabilities']
                           - bs_beginning['total_short_term_liabilities'], 2)
    net_bs_change  = round(liquid_delta - st_liab_delta, 2)
    routing_surplus = cf['net_cash_flow_surplus']

    if routing_surplus > 0 and liquid_delta < 0 and st_liab_delta >= 0:
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': 'CASH_FLOW_ROUTING',
            'message': (
                f'Positive net cash flow surplus (${routing_surplus:,.2f}) '
                f'but liquid assets decreased by ${abs(liquid_delta):,.2f} '
                'with no reduction in short-term liabilities. '
                'Verify that surplus funds are routed to savings or debt repayment.'
            ),
        })
    elif routing_surplus < 0 and liquid_delta >= 0 and st_liab_delta <= 0:
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': 'CASH_FLOW_ROUTING',
            'message': (
                f'Negative net cash flow (${routing_surplus:,.2f}) '
                'but neither a reduction in liquid assets nor an increase in '
                'short-term liabilities was detected. '
                'Check for off-ledger borrowing or untracked account draws.'
            ),
        })

    # ── §3.3 — Net worth consistency check ───────────────────────────────
    nw_ok = check_net_worth_consistency(
        bs_beginning['calculated_net_worth'],
        bs_ending['calculated_net_worth'],
        cf['net_cash_flow_surplus'],
        logs,
    )

    # ── Savings rate ──────────────────────────────────────────────────────
    gross_in     = cf['total_gross_inflows']
    savings_rate = round(cf['net_cash_flow_surplus'] / gross_in * 100, 2) \
                   if gross_in > 0 else 0.0

    if savings_rate < 0:
        logs.append({
            'severity': 'WARNING',
            'account_or_tx_id': 'SAVINGS_RATE',
            'message': (
                f'Negative savings rate ({savings_rate:.1f}%): '
                'total outflows exceed gross inflows for the YTD period.'
            ),
        })

    # ── Assemble result ───────────────────────────────────────────────────
    pipeline_status = 'FAILED' if any(e['severity'] == 'ERROR' for e in logs) else 'SUCCESS'

    # ── Interest burden summary ───────────────────────────────────────────
    interest_items = balances['interest_items'] if balances else []
    total_monthly_interest = round(sum(i['monthly_interest'] for i in interest_items), 2)

    result = {
        'pipeline_execution': pipeline_status,
        'data_integrity_metrics': {
            'unmapped_accounts_detected': unmapped_count,
            'net_worth_reconciled':       nw_ok,
            'savings_rate_percentage':    savings_rate,
        },
        'statements': {
            'balance_sheet': bs_ending,
            'cash_flow':     cf,
            'interest_burden': {
                'items':                  interest_items,
                'total_monthly_interest': total_monthly_interest,
                'total_annual_interest':  round(total_monthly_interest * 12, 2),
            },
        },
        'refinement_logs': logs,
    }

    OUTPUT_FILE.write_text(json.dumps(result, indent=2))
    print(f'Pipeline complete → {OUTPUT_FILE}')
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__':
    main()
