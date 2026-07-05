import os
import requests
import pandas as pd
from datetime import datetime

_HERE        = os.path.dirname(os.path.abspath(__file__))
TRADING_ROOT = os.path.dirname(_HERE)

API_KEY = os.environ.get('APCA_API_KEY_ID', '')
SECRET_KEY = os.environ.get('APCA_API_SECRET_KEY', '')
BASE_URL = 'https://paper-api.alpaca.markets'
HEADERS = {'APCA-API-KEY-ID': API_KEY, 'APCA-API-SECRET-KEY': SECRET_KEY}

PERFORMANCE_LOG = os.path.join(TRADING_ROOT, 'performance_log.csv')
LOG_FIELDS = ['timestamp', 'pair', 'direction', 'pnl', 'capital_after', 'reason']

def log_trade(pair: str, direction: str, pnl: float, capital_after: float, reason: str) -> None:
    """Append one trade outcome row to performance_log.csv."""
    write_header = not os.path.exists(PERFORMANCE_LOG)
    with open(PERFORMANCE_LOG, 'a', newline='') as f:
        import csv
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if write_header:
            w.writeheader()
        w.writerow({
            'timestamp':     datetime.utcnow().isoformat(),
            'pair':          pair,
            'direction':     direction,
            'pnl':           round(pnl, 4),
            'capital_after': round(capital_after, 2),
            'reason':        reason,
        })

def analyze_performance():
    print("🦉 Generating Performance Report...")
    
    # Get current account equity
    acct = requests.get(f"{BASE_URL}/v2/account", headers=HEADERS).json()
    equity = float(acct.get('equity', 0))
    
    # Get closed orders for trade count
    orders = requests.get(f"{BASE_URL}/v2/orders?status=closed&limit=500", headers=HEADERS).json()
    
    # Calculate PnL (Baseline $100,000 Paper Account)
    starting_equity = 100000.00
    total_pnl = equity - starting_equity
    pct_return = (total_pnl / starting_equity) * 100
    
    report = f"=== STATISTICAL ARBITRAGE PERFORMANCE ===\n"
    report += f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
    report += f"Total Equity: ${equity:,.2f}\n"
    report += f"Net PnL: ${total_pnl:,.2f} ({pct_return:.2f}%)\n"
    report += f"Total Trades Executed: {len(orders)}\n"
    report += f"=========================================\n"
    
    print(report)
    report_path = os.path.join(TRADING_ROOT, 'performance_report.txt')
    with open(report_path, "w") as f:
        f.write(report)

    print(f"[SUCCESS] Report saved to {report_path}")

if __name__ == "__main__":
    analyze_performance()