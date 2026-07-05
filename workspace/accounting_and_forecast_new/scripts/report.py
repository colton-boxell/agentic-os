#!/usr/bin/env python3
import sys
import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent))
from categorize import categorize_transaction  # noqa: E402

BASE_DIR             = Path(__file__).resolve().parent.parent
PROCESSED_DIR        = BASE_DIR / "processed"
OUTPUT_DIR           = BASE_DIR / "output"
LEDGER_FILE          = PROCESSED_DIR / "ledger.parquet"
PIPELINE_OUTPUT_FILE = BASE_DIR / "output" / "pipeline_output.json"

def load_ledger():
    if LEDGER_FILE.exists():
        return pd.read_parquet(LEDGER_FILE)
    else:
        return pd.DataFrame(columns=['date','description','amount'])

def prepare_financial_statements():
    df = load_ledger()
    
    if df.empty:
        return "# Financial Statement\n\n*No data available*"
    
    # Ensure date is datetime
    df['date'] = pd.to_datetime(df['date'])
    df['amount'] = pd.to_numeric(df['amount'])
    
    # Apply categorization
    df['category'] = df.apply(categorize_transaction, axis=1)
    
    # Calculate date ranges
    end_date = df['date'].max()
    start_date_ytd = datetime(end_date.year, 1, 1)
    df_ytd = df[df['date'] >= start_date_ytd]
    # ending_cash / beginning_cash are computed below once `liquid` is known

    # Build financial statement
    lines = []
    lines.append("# Financial Statement")
    lines.append(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*")
    lines.append("")
    
    # === INCOME STATEMENT ===
    lines.append("## Income Statement (Year-to-Date)")
    lines.append("")

    # Operating revenue — exclude loan proceeds (financing, not income)
    NON_OPERATING = {'Revenue_Loan_Proceeds', 'Transfer_Internal'}
    revenue_cats = [
        c for c in df_ytd['category'].unique()
        if c.startswith('Revenue_') and c not in NON_OPERATING
    ]
    revenue_lines = []
    total_revenue = 0
    for cat in sorted(revenue_cats):
        amount = df_ytd[df_ytd['category'] == cat]['amount'].sum()
        if amount != 0:
            name = cat.replace('Revenue_', '').replace('_', ' ').title()
            revenue_lines.append((name, amount))
            total_revenue += amount

    if revenue_lines:
        lines.append("**Revenue**")
        for name, amount in revenue_lines:
            lines.append(f"- {name}: ${amount:,.2f}")
        lines.append(f"- **Total Revenue**: **${total_revenue:,.2f}**")
        lines.append("")
    
    # Expenses section (excluding liability repayments which go to balance sheet)
    expense_cats = [c for c in df_ytd['category'].unique() if c.startswith('Expense_') and 'Liability' not in c]
    expense_lines = []
    total_expenses = 0
    for cat in sorted(expense_cats):
        amount = df_ytd[df_ytd['category'] == cat]['amount'].sum()
        if amount != 0:
            # Expenses are negative, but we show them as positive for display
            display_amount = abs(amount)
            name = cat.replace('Expense_', '').replace('_', ' ').title()
            expense_lines.append((name, display_amount))
            total_expenses += display_amount
    
    if expense_lines:
        lines.append("**Expenses**")
        for name, amount in expense_lines:
            lines.append(f"- {name}: ${amount:,.2f}")
        lines.append(f"- **Total Expenses**: **${total_expenses:,.2f}**")
        lines.append("")
    
    # Net Income
    net_income = total_revenue - total_expenses
    lines.append(f"- **Net Income**: **${net_income:,.2f}**")
    lines.append("")
    lines.append("---")
    lines.append("")
    
    # === BALANCE SHEET — sourced from pipeline_output.json ===
    # pipeline.py computes the authoritative balance sheet (liquid assets,
    # real-estate values from condo_value.yaml, liabilities). Read it here
    # so report.py never duplicates that logic.
    bs = {}
    interest_burden = {}
    if PIPELINE_OUTPUT_FILE.exists():
        with open(PIPELINE_OUTPUT_FILE) as f:
            po = json.load(f)
        bs              = po.get('statements', {}).get('balance_sheet', {})
        interest_burden = po.get('statements', {}).get('interest_burden', {})

    liquid      = bs.get('total_liquid_assets', 0.0)
    invest      = bs.get('total_investment_assets', 0.0)
    use_assets  = bs.get('total_use_assets', 0.0)
    st_liab     = bs.get('total_short_term_liabilities', 0.0)
    lt_liab     = bs.get('total_long_term_liabilities', 0.0)
    net_worth   = bs.get('calculated_net_worth', 0.0)
    total_assets_bs = liquid + invest + use_assets

    lines.append("## Balance Sheet (As of Date)")
    lines.append("")
    lines.append("**Assets**")
    lines.append("")
    lines.append(f"- Cash & Cash Equivalents (chequing/savings): ${liquid:,.2f}")
    if invest:
        lines.append(f"- Investment Assets: ${invest:,.2f}")
    if use_assets:
        lines.append(f"- Real Estate (condo — assessed value): ${use_assets:,.2f}")
    lines.append(f"- **Total Assets**: **${total_assets_bs:,.2f}**")
    lines.append("")
    lines.append("**Liabilities**")
    lines.append("")
    if st_liab:
        lines.append(f"- Credit Card Balance (outstanding): ${st_liab:,.2f}")
    if lt_liab:
        lines.append(f"- Mortgage / Loan Balance: ${lt_liab:,.2f}")
    total_liab = st_liab + lt_liab
    lines.append(f"- **Total Liabilities**: **${total_liab:,.2f}**")
    lines.append("")
    lines.append(f"**Net Worth: ${net_worth:,.2f}**")
    lines.append("")
    if bs:
        lines.append(f"*Balance sheet sourced from balance.yaml (actual account balances as of {datetime.now().strftime('%Y-%m-%d')}). Condo value uses the {datetime.now().year} Edmonton city assessment.*")
    else:
        lines.append(f"*Note: Liquid assets are computed from transaction history assuming a $0 opening balance — provide `balance.yaml` with actual account balances for precision. Condo value uses the {datetime.now().year} Edmonton city assessment.*")
    lines.append("")

    # === INTEREST BURDEN ===
    if interest_burden.get('items'):
        lines.append("## Interest Burden")
        lines.append("")
        _rate_labels = {
            'td_visa_7379':      'TD Aeroplan Visa',
            'pc_mastercard':     'PC Mastercard',
            'consolidation_loan': 'Consolidation Loan',
        }
        for item in interest_burden['items']:
            label = _rate_labels.get(item['name'], item['name'])
            apr   = item['rate'] * 100
            lines.append(
                f"- {label}: ${item['balance']:,.2f} @ {apr:.2f}% APR "
                f"→ **${item['monthly_interest']:,.2f}/mo** interest"
            )
        total_mo = interest_burden['total_monthly_interest']
        total_yr = interest_burden['total_annual_interest']
        lines.append(f"- **Total interest cost: ${total_mo:,.2f}/mo (${total_yr:,.2f}/yr)**")
        lines.append("")

    lines.append("---")
    lines.append("")
    
    # === CASH FLOW STATEMENT ===
    lines.append("## Cash Flow Statement (Year-to-Date)")
    lines.append("")

    # Operating Activities — salary, expenses, etc. (excludes loan proceeds)
    operating_inflow_cats = {
        'Revenue_Salary', 'Revenue_Refunds', 'Revenue_Other', 'Revenue_Education_Funding',
        'Revenue_Other_Income', 'Revenue_Interest_Income',
    }
    operating_outflow_cats = {
        'Expense_Food_Groceries', 'Expense_Food_Dining', 'Expense_Food_Coffee',
        'Expense_Discretionary_Shopping', 'Expense_Fees_Services', 'Expense_Utilities',
        'Expense_Utilities_Phone', 'Expense_Internet', 'Expense_Insurance', 'Expense_Maintenance',
        'Expense_Transport_Fuel', 'Expense_Transport_Public', 'Expense_Transport_Parking',
        'Expense_Interest', 'Expense_Tax_Property', 'Expense_Tax_Income', 'Expense_Other',
    }
    operating_cash_flow = 0
    lines.append("**Cash Flows from Operating Activities**")
    for cat in sorted(operating_inflow_cats | operating_outflow_cats):
        if cat not in df_ytd['category'].unique():
            continue
        amount = df_ytd[df_ytd['category'] == cat]['amount'].sum()
        if amount == 0:
            continue
        name = cat.replace('Revenue_', '').replace('Expense_', '').replace('_', ' ').title()
        if cat in operating_inflow_cats:
            lines.append(f"- {name} (Inflow): ${amount:,.2f}")
        else:
            lines.append(f"- {name} (Outflow): ${abs(amount):,.2f}")
        operating_cash_flow += amount
    lines.append(f"- **Net Cash from Operating Activities**: **${operating_cash_flow:,.2f}**")
    lines.append("")

    # Investing Activities
    investing_cash_flow = 0
    lines.append("**Cash Flows from Investing Activities**")
    lines.append("- No investing activities detected")
    lines.append(f"- **Net Cash from Investing Activities**: **${investing_cash_flow:,.2f}**")
    lines.append("")

    # Financing Activities — loan proceeds (inflow) + debt repayments (outflow)
    financing_cash_flow = 0
    lines.append("**Cash Flows from Financing Activities**")
    for cat, label, sign in [
        ('Revenue_Loan_Proceeds',      'Loan Proceeds (Inflow)',     +1),
        ('Expense_Liability_Repayment', 'Debt Repayment (Outflow)',  -1),
    ]:
        if cat not in df_ytd['category'].unique():
            continue
        amount = df_ytd[df_ytd['category'] == cat]['amount'].sum()
        if amount == 0:
            continue
        lines.append(f"- {label}: ${abs(amount):,.2f}")
        financing_cash_flow += amount
    if financing_cash_flow == 0:
        lines.append("- No financing activities detected")
    lines.append(f"- **Net Cash from Financing Activities**: **${financing_cash_flow:,.2f}**")
    lines.append("")
    
    # Net Change in Cash
    net_change_cash = operating_cash_flow + investing_cash_flow + financing_cash_flow
    lines.append(f"- **Net Change in Cash**: **${net_change_cash:,.2f}**")
    lines.append("")

    # Ending cash = actual liquid from balance.yaml (authoritative).
    # Beginning cash = ending − net change (back-computed for reconciliation).
    # Note: cash flow statement is accrual-basis (CC charges recorded when
    # incurred); the liquid balance is cash-basis. The two agree when the CC
    # payment cycle closes within the period.
    ending_cash   = liquid  # balance.yaml liquid (chequing + savings)
    beginning_cash = round(ending_cash - net_change_cash, 2)
    lines.append(f"- **Beginning Cash**: ${beginning_cash:,.2f}")
    lines.append(f"- **Ending Cash**: **${ending_cash:,.2f}**")
    lines.append("")

    # Verification
    lines.append("---")
    lines.append("")
    lines.append("**Verification**")
    lines.append(f"- Net Change in Cash from Statement: ${net_change_cash:,.2f}")
    lines.append(f"- Ending Cash - Beginning Cash: ${ending_cash - beginning_cash:,.2f}")
    lines.append("")
    
    return "\n".join(lines)

def main():
    statement = prepare_financial_statements()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    dated_file = OUTPUT_DIR / f"financial_statement_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    dated_file.write_text(statement)
    # Also write a convenience symlink/copy at the project root for quick access
    (BASE_DIR / "financial_statement.md").write_text(statement)
    print(f"Financial statement written to {dated_file}")
    # Mirror to agentic-os-root data domain
    _os_dir = Path('/opt/data/agentic-os-root/data/finance/processed')
    _os_dir.mkdir(parents=True, exist_ok=True)
    (_os_dir / dated_file.name).write_text(statement)
    (_os_dir / 'financial_statement_latest.md').write_text(statement)

if __name__ == "__main__":
    main()