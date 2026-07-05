#!/usr/bin/env python3
"""
Debt payoff and net worth trajectory forecaster.

Simulates three strategies over a 60-month horizon:
  minimum   — pay minimums on all debts, no extra
  avalanche — all surplus toward highest-rate debt first (lowest total interest)
  snowball  — all surplus toward smallest-balance debt first (fastest early wins)

Inputs:  balance.yaml, condo_value.yaml, ledger.parquet
Outputs: forecast_output.json, output/forecast_YYYYMMDD.md
"""
import re
import sys
import json
import yaml
import pandas as pd
from copy import deepcopy
from pathlib import Path
from datetime import datetime, date

sys.path.insert(0, str(Path(__file__).parent))
from categorize import categorize_transaction

BASE_DIR      = Path(__file__).resolve().parent.parent
BALANCE_FILE  = BASE_DIR / "balance.yaml"
CONDO_FILE    = BASE_DIR / "condo_value.yaml"
LEDGER_FILE   = BASE_DIR / "processed" / "ledger.parquet"
OUTPUT_DIR    = BASE_DIR / "output"
FORECAST_JSON = BASE_DIR / "forecast_output.json"

FORECAST_MONTHS = 60

# Income categories (operating — excludes loan proceeds)
INFLOW_CATS = {
    'Revenue_Salary', 'Revenue_Other_Income', 'Revenue_Refunds',
    'Revenue_Education_Funding', 'Revenue_Interest_Income', 'Revenue_Other',
}
# Living expense categories (excludes interest, liability repayment)
LIVING_EXPENSE_CATS = {
    'Expense_Food_Groceries', 'Expense_Food_Dining', 'Expense_Food_Coffee',
    'Expense_Discretionary_Shopping', 'Expense_Fees_Services',
    'Expense_Utilities', 'Expense_Utilities_Phone', 'Expense_Internet',
    'Expense_Insurance', 'Expense_Maintenance',
    'Expense_Transport_Fuel', 'Expense_Transport_Public',
    'Expense_Transport_Parking', 'Expense_Transport_Rental',
    'Expense_Tax_Property', 'Expense_Tax_Income', 'Expense_Other',
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_amount(val):
    return float(re.sub(r'[$,]', '', str(val)))


def _classify_key(key):
    k = key.lower()
    if any(t in k for t in ('chequing', 'checking', 'savings')):
        return 'liquid'
    if any(t in k for t in ('visa', 'mastercard', 'credit_card', 'amex', 'cc_')):
        return 'credit_card'
    if any(t in k for t in ('loan', 'loc', 'line_of_credit', 'heloc')):
        return 'loan'
    return None


def _min_payment_cc(balance, monthly_rate):
    """CC minimum: 1% of balance + this month's interest, or $10."""
    if balance <= 0:
        return 0.0
    interest = balance * monthly_rate
    return max(10.0, balance * 0.01 + interest)


def _canadian_monthly_rate(annual_rate):
    """
    Convert Canadian nominal annual rate (semi-annual compounding) to
    effective monthly rate for mortgage calculations.
    """
    semi_annual = annual_rate / 2
    return (1 + semi_annual) ** (1 / 6) - 1


# ── Data loading ──────────────────────────────────────────────────────────────

def load_monthly_cashflow():
    """
    Compute average monthly income and living expenses from the YTD ledger.

    Income uses full YTD average (captures seasonal patterns, government credits).
    Living expenses use a 90-day trailing window — more representative of current
    spending and naturally excludes one-time back-payments or non-recurring lump sums.

    Returns (monthly_income, monthly_living, months_count, income_breakdown)
    """
    df = pd.read_parquet(LEDGER_FILE)
    df['date'] = pd.to_datetime(df['date'])
    if df['date'].dt.tz is not None:
        df['date'] = df['date'].dt.tz_convert(None)
    df['amount']   = pd.to_numeric(df['amount'], errors='coerce')
    df['category'] = df.apply(categorize_transaction, axis=1)

    max_date  = df['date'].max()
    ytd_start = pd.Timestamp(max_date.year, 1, 1)
    ytd       = df[df['date'] >= ytd_start]
    ytd_months = (max_date - ytd_start).days / 30.44

    # Income: full YTD average
    income = ytd[ytd['category'].isin(INFLOW_CATS)]['amount'].sum() / ytd_months

    # Living expenses: 90-day trailing window (excludes one-time back-payments)
    living_start  = max_date - pd.Timedelta(days=90)
    living_window = df[df['date'] >= living_start]
    living_months = 90 / 30.44
    living = abs(living_window[living_window['category'].isin(LIVING_EXPENSE_CATS)]['amount'].sum()) / living_months

    breakdown = {}
    for cat in sorted(INFLOW_CATS):
        amt = ytd[ytd['category'] == cat]['amount'].sum() / ytd_months
        if amt > 0:
            breakdown[cat] = round(amt, 2)

    return round(income, 2), round(living, 2), round(ytd_months, 1), breakdown


def load_debts():
    """
    Build the debt list from balance.yaml and condo_value.yaml.
    Returns list of debt dicts and the starting liquid balance.
    """
    raw_bal = {}
    if BALANCE_FILE.exists():
        with open(BALANCE_FILE) as f:
            raw_bal = yaml.safe_load(f) or {}

    rates = {}
    if isinstance(raw_bal.get('interest_rates'), dict):
        rates = {k: float(v) for k, v in raw_bal['interest_rates'].items()}

    condo = {}
    if CONDO_FILE.exists():
        with open(CONDO_FILE) as f:
            condo = yaml.safe_load(f) or {}

    liquid = 0.0
    debts  = []

    for key, val in raw_bal.items():
        if key in ('as_of', 'interest_rates'):
            continue
        bucket = _classify_key(key)
        if bucket == 'liquid':
            liquid += _parse_amount(val)
        elif bucket == 'credit_card':
            balance = _parse_amount(val)
            rate    = rates.get(key, 0.2199)
            debts.append({
                'name':       key,
                'label':      key.replace('_', ' ').title(),
                'type':       'credit_card',
                'balance':    balance,
                'annual_rate': rate,
                'monthly_rate': rate / 12,
                'fixed_payment': None,  # minimum computed dynamically
            })
        elif bucket == 'loan':
            balance = _parse_amount(val)
            rate    = rates.get(key, 0.1099)
            debts.append({
                'name':       key,
                'label':      key.replace('_', ' ').title(),
                'type':       'loan',
                'balance':    balance,
                'annual_rate': rate,
                'monthly_rate': rate / 12,
                'fixed_payment': None,  # will derive from YTD data
            })

    # Mortgage
    if condo.get('mortgage_balance', 0) > 0:
        annual_rate    = float(condo.get('mortgage_rate', 0.05))
        monthly_rate   = _canadian_monthly_rate(annual_rate)
        monthly_payment = float(condo.get('payment_amount', 308.09)) * 26 / 12
        debts.append({
            'name':          'mortgage',
            'label':         'Mortgage',
            'type':          'mortgage',
            'balance':       float(condo['mortgage_balance']),
            'annual_rate':   annual_rate,
            'monthly_rate':  monthly_rate,
            'fixed_payment': round(monthly_payment, 2),
        })

    return debts, round(liquid, 2), round(float(condo.get('market_value', 0)), 2)


# ── Simulation ────────────────────────────────────────────────────────────────

def _compute_min_payment(debt):
    if debt['type'] == 'credit_card':
        return _min_payment_cc(debt['balance'], debt['monthly_rate'])
    if debt['type'] == 'loan':
        return debt.get('fixed_payment') or max(350.0, debt['balance'] * 0.02)
    if debt['type'] == 'mortgage':
        return debt['fixed_payment']
    return 0.0


def simulate(monthly_income, monthly_living, debts_initial, liquid_initial,
             condo_value, strategy='avalanche', extra_monthly=0.0):
    """
    Run a month-by-month simulation.

    strategy: 'minimum' | 'avalanche' | 'snowball'
    extra_monthly: additional fixed monthly payment beyond minimums

    Returns list of monthly snapshots.
    """
    debts  = deepcopy(debts_initial)
    liquid = liquid_initial
    snapshots = []
    total_interest = 0.0

    for month in range(1, FORECAST_MONTHS + 1):
        month_interest = 0.0
        month_principal = 0.0

        # ── Accrue interest on all debts ──────────────────────────────────
        for d in debts:
            if d['balance'] <= 0:
                continue
            interest = d['balance'] * d['monthly_rate']
            d['balance'] += interest
            month_interest += interest

        # ── Compute minimum payments ──────────────────────────────────────
        payments = {}
        for d in debts:
            if d['balance'] <= 0:
                payments[d['name']] = 0.0
                continue
            payments[d['name']] = min(_compute_min_payment(d), d['balance'])

        total_min = sum(payments.values())

        # ── Free cash available for extra paydown ─────────────────────────
        available = monthly_income - monthly_living - total_min + extra_monthly
        surplus   = max(0.0, available)

        # ── Apply extra surplus by strategy ───────────────────────────────
        if strategy != 'minimum' and surplus > 0:
            # Consumer debts only (not mortgage — mortgage has fixed terms)
            consumer = [d for d in debts if d['type'] != 'mortgage' and d['balance'] > 0]
            if consumer:
                if strategy == 'avalanche':
                    target = max(consumer, key=lambda d: d['annual_rate'])
                else:  # snowball
                    target = min(consumer, key=lambda d: d['balance'])
                extra = min(surplus, target['balance'] - payments[target['name']])
                payments[target['name']] += extra

        # ── Apply payments to balances ────────────────────────────────────
        for d in debts:
            pmt = payments.get(d['name'], 0.0)
            if pmt > 0 and d['balance'] > 0:
                principal = min(pmt, d['balance'])
                d['balance'] = max(0.0, d['balance'] - principal)
                month_principal += principal

        # ── Update liquid assets ──────────────────────────────────────────
        cash_out = monthly_living + sum(payments.values())
        liquid   = liquid + monthly_income - cash_out

        total_interest += month_interest

        # ── Snapshot ──────────────────────────────────────────────────────
        balances_snap = {d['name']: round(d['balance'], 2) for d in debts}
        consumer_debt = sum(
            d['balance'] for d in debts if d['type'] != 'mortgage'
        )
        total_liabilities = sum(d['balance'] for d in debts)
        net_worth = round(liquid + condo_value - total_liabilities, 2)

        snapshots.append({
            'month':            month,
            'balances':         balances_snap,
            'liquid':           round(liquid, 2),
            'consumer_debt':    round(consumer_debt, 2),
            'total_liabilities':round(total_liabilities, 2),
            'net_worth':        net_worth,
            'month_interest':   round(month_interest, 2),
            'cumulative_interest': round(total_interest, 2),
        })

    return snapshots


# ── Report generation ─────────────────────────────────────────────────────────

def _payoff_month(snapshots, debt_name):
    for s in snapshots:
        if s['balances'].get(debt_name, 1.0) <= 0.01:
            return s['month']
    return None


def _nw_zero_month(snapshots):
    for s in snapshots:
        if s['net_worth'] >= 0:
            return s['month']
    return None


def _month_label(offset_months):
    d = date.today()
    m = d.month + offset_months
    y = d.year + (m - 1) // 12
    m = ((m - 1) % 12) + 1
    return date(y, m, 1).strftime('%b %Y')


def build_report(monthly_income, monthly_living, months_count, income_breakdown,
                 debts, liquid, condo_value, results, loan_payment_monthly):

    # Pre-compute key insight numbers
    total_liabilities_now = sum(d['balance'] for d in debts)
    starting_nw = round(liquid + condo_value - total_liabilities_now, 2)

    mortgage_d      = next((d for d in debts if d['type'] == 'mortgage'), None)
    mortgage_mo     = mortgage_d['fixed_payment'] if mortgage_d else 0.0

    cc_total_min_start = sum(
        _min_payment_cc(d['balance'], d['monthly_rate'])
        for d in debts if d['type'] == 'credit_card'
    )
    loan_d  = next((d for d in debts if d['type'] == 'loan'), None)
    loan_mo = loan_d['fixed_payment'] if loan_d else 0.0

    total_debt_service = mortgage_mo + loan_mo + cc_total_min_start
    monthly_surplus    = monthly_income - monthly_living - total_debt_service
    strategies_converge = monthly_surplus <= 0

    temp_income = sum(
        v for k, v in income_breakdown.items()
        if k in ('Revenue_Education_Funding', 'Revenue_Other_Income')
    )
    steady_income   = monthly_income - temp_income
    steady_surplus  = steady_income - monthly_living - total_debt_service

    loan_payoff_month = next(
        (s['month'] for s in results['minimum']
         if loan_d and s['balances'].get(loan_d['name'], 1.0) <= 0.01),
        None,
    )
    post_loan_surplus = monthly_income - monthly_living - mortgage_mo - cc_total_min_start

    lines = []
    lines.append("# Financial Forecast")
    lines.append(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} · "
                 f"Horizon: {FORECAST_MONTHS} months*")
    lines.append("")

    # ── Key Insights ─────────────────────────────────────────────────────
    lines.append("## Key Insights")
    lines.append("")
    if monthly_surplus < 0:
        lines.append(
            f"⚠️ **Monthly cash-flow deficit: ${abs(monthly_surplus):,.0f}/mo** — "
            f"income covers living expenses but debt service exceeds free cash. "
            f"All three payoff strategies are identical (no surplus to allocate)."
        )
    else:
        lines.append(
            f"✅ **Monthly surplus: ${monthly_surplus:,.0f}/mo** available for extra paydown."
        )

    lines.append("")
    if loan_payoff_month:
        lines.append(
            f"📅 **Consolidation loan pays off {_month_label(loan_payoff_month)}** "
            f"(month {loan_payoff_month}) — freeing ${loan_mo:,.0f}/mo."
        )
        after = post_loan_surplus
        sign  = f"+${after:,.0f}" if after >= 0 else f"-${abs(after):,.0f}"
        lines.append(
            f"  After payoff, monthly surplus becomes **{sign}/mo** "
            f"(income ${monthly_income:,.0f} − living ${monthly_living:,.0f} "
            f"− mortgage ${mortgage_mo:,.0f} − CC mins ~${cc_total_min_start:,.0f})."
        )

    lines.append("")
    if temp_income > 0:
        if steady_surplus < 0:
            lines.append(
                f"⚠️ **Temporary income risk:** ${temp_income:,.0f}/mo from education "
                f"funding and other income sources may not recur. Without these, "
                f"steady income is ${steady_income:,.2f}/mo — a structural shortfall "
                f"of **${abs(steady_surplus):,.0f}/mo** vs. current expenses."
            )
        else:
            lines.append(
                f"ℹ️ Steady-state income (excl. temporary sources): ${steady_income:,.2f}/mo "
                f"(surplus ${steady_surplus:,.0f}/mo after all debt service)."
            )

    nw_zero_m = _nw_zero_month(results['minimum'])
    if nw_zero_m:
        lines.append("")
        lines.append(
            f"📈 **Net worth crosses zero {_month_label(nw_zero_m)}** "
            f"(month {nw_zero_m}) — driven by consolidation loan principal reduction."
        )

    lines.append("")

    # ── Assumptions ───────────────────────────────────────────────────────
    lines.append("## Assumptions")
    lines.append("")
    months_label = months_count if isinstance(months_count, str) else f"YTD averages ({months_count:.1f} months of data)"
    lines.append(f"Based on {months_label}:\n")
    lines.append(f"| | Monthly |")
    lines.append(f"|---|---|")
    lines.append(f"| Total income | ${monthly_income:,.2f} |")
    for cat, amt in income_breakdown.items():
        label = cat.replace('Revenue_', '').replace('_', ' ').title()
        note = ' *(may be temporary)*' if cat in ('Revenue_Education_Funding', 'Revenue_Other_Income') else ''
        lines.append(f"| &nbsp;&nbsp;{label} | ${amt:,.2f}{note} |")
    lines.append(f"| Living expenses | ${monthly_living:,.2f} |")
    lines.append(f"| Free cash (income − living) | **${monthly_income - monthly_living:,.2f}** |")
    lines.append("")
    lines.append("**Starting balances:**\n")
    lines.append("| Debt | Balance | Rate | Type |")
    lines.append("|---|---|---|---|")
    for d in debts:
        lines.append(
            f"| {d['label']} | ${d['balance']:,.2f} | {d['annual_rate']*100:.2f}% | {d['type']} |"
        )
    lines.append(f"| Liquid assets | ${liquid:,.2f} | — | asset |")
    lines.append(f"| Condo (assessed) | ${condo_value:,.2f} | — | asset |")
    lines.append("")
    lines.append("> **Note:** Income includes EI and education funding which may be "
                 "temporary. Mortgage rate estimated at 5.00% — update `condo_value.yaml` "
                 "with your actual rate for precision.")
    lines.append("")

    # ── Strategy comparison ───────────────────────────────────────────────
    lines.append("---")
    lines.append("")
    lines.append("## Strategy Comparison")
    lines.append("")
    if strategies_converge:
        lines.append(
            f"> ℹ️ Monthly debt-service minimum (${total_debt_service:,.0f}) exceeds "
            f"free cash (${monthly_income - monthly_living:,.0f}). "
            f"All strategies pay the same amounts — avalanche/snowball optimisation "
            f"activates only when there is a positive surplus to direct."
        )
        lines.append("")
    lines.append("| | Minimum Payments | Avalanche | Snowball |")
    lines.append("|---|---|---|---|")

    consumer_debt_names = [d['name'] for d in debts if d['type'] != 'mortgage']

    for dname in consumer_debt_names:
        label = next(d['label'] for d in debts if d['name'] == dname)
        row = [f"**{label} payoff**"]
        for strategy in ('minimum', 'avalanche', 'snowball'):
            m = _payoff_month(results[strategy], dname)
            row.append(_month_label(m) if m else "Not within 5 yrs")
        lines.append("| " + " | ".join(row) + " |")

    row = ["**Net worth → $0**"]
    for strategy in ('minimum', 'avalanche', 'snowball'):
        m = _nw_zero_month(results[strategy])
        row.append(_month_label(m) if m else "Not within 5 yrs")
    lines.append("| " + " | ".join(row) + " |")

    row = ["**Total interest paid**"]
    for strategy in ('minimum', 'avalanche', 'snowball'):
        total = results[strategy][-1]['cumulative_interest']
        row.append(f"${total:,.0f}")
    lines.append("| " + " | ".join(row) + " |")

    row = ["**Net worth at 5 yrs**"]
    for strategy in ('minimum', 'avalanche', 'snowball'):
        nw = results[strategy][-1]['net_worth']
        row.append(f"${nw:,.0f}")
    lines.append("| " + " | ".join(row) + " |")

    lines.append("")

    # ── Net worth trajectory ──────────────────────────────────────────────
    lines.append("---")
    lines.append("")
    lines.append("## Net Worth Trajectory")
    lines.append("")
    lines.append("| Date | Minimum | Avalanche | Snowball |")
    lines.append("|---|---|---|---|")

    checkpoints = [0, 3, 6, 9, 12, 18, 24, 36, 48, 60]
    for cp in checkpoints:
        label = "Today" if cp == 0 else _month_label(cp)
        if cp == 0:
            nw_vals = [f"**${starting_nw:,.0f}**"] * 3
        else:
            idx = cp - 1
            nw_vals = []
            for strategy in ('minimum', 'avalanche', 'snowball'):
                if idx < len(results[strategy]):
                    nw = results[strategy][idx]['net_worth']
                    nw_vals.append(f"${nw:,.0f}")
                else:
                    nw_vals.append("—")
        lines.append(f"| {label} | {nw_vals[0]} | {nw_vals[1]} | {nw_vals[2]} |")

    lines.append("")

    # ── CC payoff detail (avalanche, most actionable) ─────────────────────
    lines.append("---")
    lines.append("")
    lines.append("## Avalanche Detail — First 24 Months")
    lines.append("")
    lines.append("| Date | " +
                 " | ".join(d['label'] for d in debts) +
                 " | Liquid | Net Worth |")
    lines.append("|---|" + "|".join(["---"] * (len(debts) + 2)) + "|")

    av = results['avalanche']
    for i, s in enumerate(av[:24]):
        month_label = _month_label(i + 1)
        bal_cells = []
        for d in debts:
            b = s['balances'].get(d['name'], 0)
            bal_cells.append(f"${b:,.0f}")
        lines.append(
            f"| {month_label} | " +
            " | ".join(bal_cells) +
            f" | ${s['liquid']:,.0f} | ${s['net_worth']:,.0f} |"
        )

    lines.append("")
    if strategies_converge:
        lines.append(
            "> The table above reflects minimum payments only — there is no surplus to "
            "direct toward any particular debt. To unlock the avalanche/snowball "
            "optimisation, either increase monthly income or reduce living expenses "
            f"to generate at least ${total_debt_service - (monthly_income - monthly_living):,.0f}/mo "
            "of additional free cash beyond current debt minimums."
        )
    else:
        lines.append(
            "> **Avalanche** pays the highest-rate debt first (CCs at 21.99% before the "
            "loan at 10.99%), minimising total interest paid. **Snowball** pays the "
            "smallest balance first for faster early wins. Since both CCs share the same "
            "rate (21.99%), the only difference between avalanche and snowball is which "
            "CC is targeted first."
        )
    lines.append("")

    return "\n".join(lines)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--income', type=float, default=None,
                        help='Override monthly net income (e.g. 4182 for $32/hr × 40hrs net)')
    parser.add_argument('--living', type=float, default=None,
                        help='Override monthly living expenses with a budget target')
    args = parser.parse_args()

    # Load inputs
    monthly_income, monthly_living, months_count, income_breakdown = load_monthly_cashflow()
    debts, liquid, condo_value = load_debts()

    label_parts = []

    if args.income is not None:
        print(f"Income override: ${args.income:,.2f}/mo (replacing YTD avg ${monthly_income:,.2f}/mo)")
        income_breakdown = {'Revenue_Salary': args.income}
        monthly_income = args.income
        label_parts.append(f"income overridden to ${args.income:,.2f}/mo")
    if args.living is not None:
        print(f"Living override: ${args.living:,.2f}/mo (replacing trailing avg ${monthly_living:,.2f}/mo)")
        monthly_living = args.living
        label_parts.append(f"living budget ${args.living:,.2f}/mo")

    if label_parts:
        months_count_label = "Budget scenario — " + "; ".join(label_parts)
    else:
        months_count_label = str(months_count)

    # Derive consolidation loan fixed payment from what's actually been paid YTD
    # (Expense_Liability_Repayment minus mortgage payment, from ledger)
    df = pd.read_parquet(LEDGER_FILE)
    df['date']     = pd.to_datetime(df['date'])
    if df['date'].dt.tz is not None:
        df['date'] = df['date'].dt.tz_convert(None)
    df['amount']   = pd.to_numeric(df['amount'], errors='coerce')
    df['category'] = df.apply(categorize_transaction, axis=1)
    ytd_start = pd.Timestamp(df['date'].max().year, 1, 1)
    ytd = df[df['date'] >= ytd_start]
    ytd_months = (df['date'].max() - ytd_start).days / 30.44

    mortgage_d = next((d for d in debts if d['type'] == 'mortgage'), None)
    mortgage_monthly = mortgage_d['fixed_payment'] if mortgage_d else 0.0
    # Per-payment amount used to identify individual mortgage transactions
    mortgage_per_pmt = round(mortgage_d['fixed_payment'] * 12 / 26, 2) if mortgage_d else 308.09

    # Derive consolidation loan payment from recent REGULAR payments only.
    # YTD averaging is unreliable: one-time payoffs (e.g. $8,872 old-loan payoff
    # in March 2026) inflate the average far above the actual recurring payment.
    # Strategy: exclude mortgage-sized payments and any single payment >= 20% of
    # the current loan balance (a payoff), then take the median of the last 3.
    # Floor of $2,000 prevents the threshold from dropping below a regular payment
    # amount when the loan balance is nearly paid off.
    loan_d_tmp = next((d for d in debts if d['type'] == 'loan'), None)
    payoff_threshold = max((loan_d_tmp['balance'] * 0.20) if loan_d_tmp else 5000.0, 2000.0)

    repay_rows = ytd[ytd['category'] == 'Expense_Liability_Repayment'].copy()
    repay_rows = repay_rows.sort_values('date')
    is_not_mortgage = ~repay_rows['amount'].abs().between(
        mortgage_per_pmt * 0.85, mortgage_per_pmt * 1.15
    )
    is_not_payoff = repay_rows['amount'].abs().lt(payoff_threshold)
    regular_loan_pmts = repay_rows[is_not_mortgage & is_not_payoff]

    if len(regular_loan_pmts) >= 1:
        loan_payment_monthly = round(regular_loan_pmts.tail(3)['amount'].abs().median(), 2)
    elif loan_d_tmp:
        loan_payment_monthly = round(loan_d_tmp['monthly_rate'] * loan_d_tmp['balance'] + 50, 2)
    else:
        loan_payment_monthly = 0.0

    for d in debts:
        if d['type'] == 'loan':
            d['fixed_payment'] = max(loan_payment_monthly, d['monthly_rate'] * d['balance'] + 1)

    # Run simulations
    results = {}
    for strategy in ('minimum', 'avalanche', 'snowball'):
        results[strategy] = simulate(
            monthly_income, monthly_living, debts, liquid,
            condo_value, strategy=strategy,
        )

    # Build report
    report = build_report(
        monthly_income, monthly_living,
        months_count_label if args.income is not None else months_count,
        income_breakdown,
        debts, liquid, condo_value, results, loan_payment_monthly,
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    dated = OUTPUT_DIR / f"forecast_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    dated.write_text(report)
    print(f"Forecast written to {dated}")

    # Save JSON
    FORECAST_JSON.write_text(json.dumps({
        'generated': datetime.now().isoformat(),
        'assumptions': {
            'monthly_income':  monthly_income,
            'monthly_living':  monthly_living,
            'months_of_data':  months_count,
        },
        'strategies': {
            s: {
                'payoff_months':    {
                    d['name']: _payoff_month(results[s], d['name'])
                    for d in debts if d['type'] != 'mortgage'
                },
                'nw_zero_month':    _nw_zero_month(results[s]),
                'total_interest':   results[s][-1]['cumulative_interest'],
                'final_net_worth':  results[s][-1]['net_worth'],
            }
            for s in ('minimum', 'avalanche', 'snowball')
        },
    }, indent=2))

    print(json.dumps({s: {
        'total_interest': round(results[s][-1]['cumulative_interest']),
        'nw_zero': _month_label(_nw_zero_month(results[s])) if _nw_zero_month(results[s]) else 'N/A',
        'final_nw': round(results[s][-1]['net_worth']),
    } for s in ('minimum','avalanche','snowball')}, indent=2))


if __name__ == '__main__':
    main()
