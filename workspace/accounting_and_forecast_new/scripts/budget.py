#!/usr/bin/env python3
"""
Budget analysis — current vs targets.

Reads:  processed/ledger.parquet  (90-day trailing window for actuals)
        budget.yaml               (targets, upcoming adjustments, income)

Output: concise terminal report showing actuals → adjusted → target and
        the resulting monthly deficit/surplus at the configured income.

Usage:
    python scripts/budget.py
    python scripts/budget.py --window 60    # use 60-day window instead of 90
"""
import sys
import yaml
import argparse
import pandas as pd
from datetime import date
from pathlib import Path

BASE_DIR    = Path(__file__).resolve().parent.parent
LEDGER_FILE = BASE_DIR / "processed" / "ledger.parquet"
BUDGET_FILE = BASE_DIR / "budget.yaml"

sys.path.insert(0, str(Path(__file__).parent))
from categorize import categorize_transaction
from forecast import LIVING_EXPENSE_CATS

CATEGORY_LABELS = {
    'Expense_Discretionary_Shopping': 'Shopping',
    'Expense_Food_Dining':            'Dining',
    'Expense_Food_Groceries':         'Groceries',
    'Expense_Food_Coffee':            'Coffee',
    'Expense_Fees_Services':          'Fees / Subscriptions',
    'Expense_Insurance':              'Insurance',
    'Expense_Maintenance':            'Maintenance / Condo',
    'Expense_Utilities_Phone':        'Phone + Internet',
    'Expense_Utilities':              'Utilities',
    'Expense_Transport_Fuel':         'Fuel',
    'Expense_Transport_Parking':      'Parking',
    'Expense_Transport_Public':       'Transit',
    'Expense_Transport_Rental':       'Car Rental',
    'Expense_Internet':               'Internet',
    'Expense_Tax_Property':           'Property Tax',
    'Expense_Tax_Income':             'Income Tax',
    'Expense_Other':                  'Other',
}


def load_actuals(window_days: int) -> dict[str, float]:
    df = pd.read_parquet(LEDGER_FILE)
    df['date'] = pd.to_datetime(df['date'])
    if df['date'].dt.tz is not None:
        df['date'] = df['date'].dt.tz_convert(None)
    df['amount']   = pd.to_numeric(df['amount'], errors='coerce')
    df['category'] = df.apply(categorize_transaction, axis=1)

    cutoff = df['date'].max() - pd.Timedelta(days=window_days)
    window = df[df['date'] >= cutoff]
    months = window_days / 30.44

    actuals = {}
    for cat in LIVING_EXPENSE_CATS:
        total = window[window['category'] == cat]['amount'].abs().sum()
        actuals[cat] = round(total / months, 2)
    return actuals


def dining_outings(window_days: int) -> tuple[float, float]:
    """Return (avg_per_outing, outings_per_month) from the trailing window."""
    df = pd.read_parquet(LEDGER_FILE)
    df['date'] = pd.to_datetime(df['date'])
    if df['date'].dt.tz is not None:
        df['date'] = df['date'].dt.tz_convert(None)
    df['amount']   = pd.to_numeric(df['amount'], errors='coerce')
    df['category'] = df.apply(categorize_transaction, axis=1)

    cutoff  = df['date'].max() - pd.Timedelta(days=window_days)
    dining  = df[(df['date'] >= cutoff) & (df['category'] == 'Expense_Food_Dining')]
    months  = window_days / 30.44
    avg     = dining['amount'].abs().mean() if len(dining) else 0.0
    per_mo  = len(dining) / months
    return round(avg, 2), round(per_mo, 1)


def main():
    parser = argparse.ArgumentParser(description="Budget vs actuals report")
    parser.add_argument('--window', type=int, default=90,
                        help='Trailing window in days for actuals (default: 90)')
    args = parser.parse_args()

    cfg = yaml.safe_load(BUDGET_FILE.read_text()) or {}
    targets     = cfg.get('targets', {})
    adjustments = cfg.get('adjustments', [])
    income      = float(cfg.get('income_monthly', 0))
    debt_svc    = float(cfg.get('debt_service_monthly', 0))

    actuals = load_actuals(args.window)

    # Warn about expired adjustments (past their 90-day window date)
    today = date.today()
    expired = [a for a in adjustments if a.get('expires') and date.fromisoformat(a['expires']) < today]
    if expired:
        print(f"\n  ⚠  STALE ADJUSTMENTS — remove from budget.yaml (already in trailing window):")
        for a in expired:
            print(f"      {a['description']}  (expired {a['expires']})")
        print()

    # Apply upcoming adjustments to get the "adjusted" baseline
    adjusted = dict(actuals)
    for adj in adjustments:
        cat = adj['category']
        if cat in adjusted:
            adjusted[cat] = max(0.0, round(adjusted[cat] + adj['delta'], 2))

    # Compute per-category rows
    rows = []
    for cat in sorted(LIVING_EXPENSE_CATS):
        actual   = actuals.get(cat, 0.0)
        adj_val  = adjusted.get(cat, 0.0)
        target   = targets.get(cat)
        if target is not None:
            target = float(target)

        # Only show categories with non-zero actual or a set target
        if actual == 0 and adj_val == 0 and target is None:
            continue

        effective = target if target is not None else adj_val
        savings   = adj_val - effective  # positive = saving money

        rows.append({
            'cat':      cat,
            'label':    CATEGORY_LABELS.get(cat, cat),
            'actual':   actual,
            'adjusted': adj_val,
            'target':   target,
            'effective':effective,
            'savings':  savings,
        })

    total_actual    = sum(r['actual']    for r in rows)
    total_adjusted  = sum(r['adjusted']  for r in rows)
    total_effective = sum(r['effective'] for r in rows)

    # ── Print report ──────────────────────────────────────────────────────────
    W = args.window
    print(f"\n{'─'*72}")
    print(f"  BUDGET REPORT  ({W}-day trailing actuals → adjusted → target)")
    print(f"{'─'*72}")
    print(f"  {'Category':<24} {'Actual':>8} {'Adjusted':>10} {'Target':>8} {'Δ':>8}")
    print(f"  {'─'*24} {'─'*8} {'─'*10} {'─'*8} {'─'*8}")

    for r in sorted(rows, key=lambda x: -x['actual']):
        t_str   = f"${r['target']:,.0f}"  if r['target'] is not None else "—"
        sav_str = f"-${r['savings']:,.0f}" if r['savings'] > 0.5 else ""
        adj_str = f"${r['adjusted']:,.0f}"
        # Flag adjusted categories that differ from actual
        adj_flag = " *" if abs(r['adjusted'] - r['actual']) > 0.5 else ""
        print(f"  {r['label']:<24} ${r['actual']:>7,.0f} {adj_str+adj_flag:>10} {t_str:>8} {sav_str:>8}")

    print(f"  {'─'*24} {'─'*8} {'─'*10} {'─'*8} {'─'*8}")
    print(f"  {'TOTAL LIVING':<24} ${total_actual:>7,.0f} ${total_adjusted:>9,.0f} ${total_effective:>7,.0f}")

    if adjustments:
        print(f"\n  * Upcoming adjustments applied:")
        for adj in adjustments:
            sign = "+" if adj['delta'] > 0 else ""
            print(f"      {sign}${adj['delta']:,.0f}/mo  {adj['description']}")

    # ── Cash flow summary ─────────────────────────────────────────────────────
    free_cash = income - total_effective
    net       = free_cash - debt_svc
    sign      = "SURPLUS" if net >= 0 else "DEFICIT"

    print(f"\n{'─'*72}")
    print(f"  CASH FLOW at ${income:,.0f}/mo income")
    print(f"{'─'*72}")
    print(f"  Income                     ${income:>10,.2f}")
    print(f"  Living expenses (budget)   ${total_effective:>10,.2f}")
    print(f"  Free cash                  ${free_cash:>10,.2f}")
    print(f"  Debt service               ${debt_svc:>10,.2f}")
    print(f"  {'─'*34}")
    print(f"  Monthly {sign:<10}         ${abs(net):>10,.2f}")

    # ── Dining outing count ───────────────────────────────────────────────────
    dining_target = targets.get('Expense_Food_Dining')
    if dining_target is not None:
        avg_outing, outings_actual = dining_outings(W)
        outings_target = dining_target / avg_outing if avg_outing > 0 else 0
        dining_adj = adjusted.get('Expense_Food_Dining', actuals.get('Expense_Food_Dining', 0))
        outings_adjusted = dining_adj / avg_outing if avg_outing > 0 else 0
        print(f"\n{'─'*72}")
        print(f"  DINING  (avg ${avg_outing:.2f}/outing)")
        print(f"{'─'*72}")
        print(f"  Current pace    {outings_actual:>5.1f} outings/mo  (${actuals.get('Expense_Food_Dining',0):,.0f}/mo)")
        print(f"  After school    {outings_adjusted:>5.1f} outings/mo  (${dining_adj:,.0f}/mo)")
        print(f"  Budget target   {outings_target:>5.1f} outings/mo  (${dining_target:,.0f}/mo)")

    print(f"{'─'*72}\n")


if __name__ == '__main__':
    main()
