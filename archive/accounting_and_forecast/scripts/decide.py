#!/usr/bin/env python3
import sys
import pandas as pd
import json
import yaml
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).parent))
from categorize import categorize_transaction  # noqa: E402

BASE_DIR      = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "processed"
LEDGER_FILE   = PROCESSED_DIR / "ledger.parquet"
TODO_FILE     = BASE_DIR / "action_todos.json"
CONFIG_FILE   = BASE_DIR / "config.yaml"

def load_config():
    # Default config
    default = {
        "debt_min_payment": 0,  # placeholder, could be read from loan details
        "extra_debt_threshold": 200,  # if surplus > this, allocate extra to debt
        "debt_allocation_ratio": 0.6,  # of surplus above threshold
        "invest_allocation_ratio": 0.2,
        "next_condo_allocation_ratio": 0.2,
        "nice_things_allowance_ratio": 0.05,  # of net income
        "equity_growth_warn": 0.02,  # 2% per year
        "savings_rate_warn": 0.15,  # 15% of net income
    }
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            user_conf = yaml.safe_load(f)
            default.update(user_conf)
    return default

def load_ledger():
    if LEDGER_FILE.exists():
        return pd.read_parquet(LEDGER_FILE)
    else:
        return pd.DataFrame(columns=['date','description','amount','category'])

def main():
    config = load_config()
    df = load_ledger()
    if df.empty:
        print("No data for decisions.")
        return
    df['date'] = pd.to_datetime(df['date'])
    if df['date'].dt.tz is not None:
        df['date'] = df['date'].dt.tz_convert(None)
    if 'category' not in df.columns:
        df['category'] = df.apply(categorize_transaction, axis=1)
    # Compute monthly net cash flow (last 30 days) — operating categories only
    thirty_days_ago = datetime.now() - timedelta(days=30)
    recent = df[df['date'] >= thirty_days_ago]

    OPERATING_INFLOW_CATS = {
        'Revenue_Salary', 'Revenue_Other_Income', 'Revenue_Refunds',
        'Revenue_Education_Funding', 'Revenue_Interest_Income', 'Revenue_Other',
    }
    OPERATING_EXPENSE_CATS = {
        'Expense_Food_Groceries', 'Expense_Food_Dining', 'Expense_Food_Coffee',
        'Expense_Discretionary_Shopping', 'Expense_Fees_Services',
        'Expense_Utilities', 'Expense_Utilities_Phone', 'Expense_Internet',
        'Expense_Insurance', 'Expense_Maintenance', 'Expense_Interest',
        'Expense_Transport_Fuel', 'Expense_Transport_Public',
        'Expense_Transport_Parking', 'Expense_Transport_Rental',
        'Expense_Tax_Property', 'Expense_Tax_Income', 'Expense_Other',
    }

    income  = recent[recent['category'].isin(OPERATING_INFLOW_CATS)]['amount'].sum()
    expense = abs(recent[recent['category'].isin(OPERATING_EXPENSE_CATS)]['amount'].sum())
    net = income - expense
    # Debt paid this month (principal + interest on loans/mortgage)
    debt_paid = abs(recent[recent['category'] == 'Expense_Liability_Repayment']['amount'].sum())
    # Optional: compute equity growth from condo_value.yaml (we already have in report, but we can recompute)
    condo_equity = 0.0
    condo_eq_path = BASE_DIR / "condo_value.yaml"
    if condo_eq_path.exists():
        with open(condo_eq_path) as f:
            data = yaml.safe_load(f)
            market_val = data.get('market_value', 0)
            mortgage_bal = data.get('mortgage_balance', 0)
            condo_equity = market_val - mortgage_bal
    # For equity growth we need previous month's equity; we could store history, but skip for now.
    # Savings rate
    savings_rate = net / income if income > 0 else 0
    # Build todo items
    todos = []
    # Debt extra payment suggestion
    surplus_after_min = net - config['debt_min_payment']  # assuming debt_min_payment is monthly minimum
    if surplus_after_min > config['extra_debt_threshold']:
        extra_debt = surplus_after_min * config['debt_allocation_ratio']
        invest = surplus_after_min * config['invest_allocation_ratio']
        next_condo = surplus_after_min * config['next_condo_allocation_ratio']
        todos.append({
            "id": "debt_extra",
            "content": f"Consider extra debt payment of ${extra_debt:,.2f} this month (surplus after minimums: ${surplus_after_min:,.2f}).",
            "status": "pending"
        })
        todos.append({
            "id": "invest_surplus",
            "content": f"Consider investing ${invest:,.2f} this month (e.g., Wealthsimple or condo equity).",
            "status": "pending"
        })
        todos.append({
            "id": "next_condo_saving",
            "content": f"Allocate ${next_condo:,.2f} toward next condo fund.",
            "status": "pending"
        })
    else:
        todos.append({
            "id": "debt_min_only",
            "content": f"No surplus for extra debt payment this month. Net cash flow: ${net:,.2f}.",
            "status": "pending"
        })
    # Savings rate warning
    if savings_rate < config['savings_rate_warn'] and income > 0:
        todos.append({
            "id": "savings_rate_low",
            "content": f"Your savings rate is {savings_rate:.1%}, below target of {config['savings_rate_warn']:.0%}. Review discretionary spending.",
            "status": "pending"
        })
    # Nice things allowance
    nice_allowance = income * config['nice_things_allowance_ratio']
    nice_spent = abs(recent[recent['category'].isin({
        'Expense_Discretionary_Shopping', 'Expense_Food_Dining', 'Expense_Food_Coffee',
    })]['amount'].sum())
    if nice_spent > nice_allowance:
        todos.append({
            "id": "nice_things_over",
            "content": f"Nice things spending (${nice_spent:,.2f}) exceeds allowance (${nice_allowance:,.2f}) by ${nice_spent - nice_allowance:,.2f}. Consider pulling back.",
            "status": "pending"
        })
    else:
        todos.append({
            "id": "nice_things_ok",
            "content": f"Nice things spending (${nice_spent:,.2f}) within allowance (${nice_allowance:,.2f}).",
            "status": "pending"
        })
    # Write todo file
    TODO_FILE.write_text(json.dumps(todos, indent=2))
    print(f"Generated {len(todos)} todo items at {TODO_FILE}")

if __name__ == "__main__":
    main()