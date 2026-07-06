#!/usr/bin/env python3
"""
Hourly trading cycle - generates performance report and logs system status.
Runs hourly via cron (0 * * * *).
"""
import os
import sys
import json
import subprocess
from datetime import datetime

OS_ROOT = os.environ.get("OS_ROOT", "/opt/data/agentic-os-root")
TRADING_ROOT = f"{OS_ROOT}/workspace/trading"
DATA_ROOT = f"{OS_ROOT}/data/trading"

def log(msg):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S %Z')
    print(f"{timestamp} [run_hourly] {msg}")

def main():
    log("starting hourly cycle")
    
    # Load environment
    env_file = os.path.join(TRADING_ROOT, ".env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, val = line.split('=', 1)
                    os.environ[key] = val
    
    # Generate performance report
    try:
        log("generating performance report")
        result = subprocess.run(
            [sys.executable, os.path.join(TRADING_ROOT, "risk", "performance.py")],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            log("performance report generated successfully")
            for line in result.stdout.strip().split('\n'):
                log(f"  {line}")
        else:
            log(f"performance report failed: {result.stderr}")
    except Exception as e:
        log(f"performance report error: {e}")
    
    # Log current positions from portfolio state
    portfolio_state = os.path.join(DATA_ROOT, "portfolio_state.json")
    if os.path.exists(portfolio_state):
        try:
            with open(portfolio_state) as f:
                positions = json.load(f)
            if positions:
                log(f"current positions: {json.dumps(positions)}")
            else:
                log("no active positions")
        except Exception as e:
            log(f"could not read portfolio state: {e}")
    
    # Log pairs state summary
    pairs_state = os.path.join(DATA_ROOT, "pairs_state.json")
    if os.path.exists(pairs_state):
        try:
            with open(pairs_state) as f:
                pairs = json.load(f)
            log(f"tracking {len(pairs)} pairs")
        except Exception as e:
            log(f"could not read pairs state: {e}")
    
    log("hourly cycle finished")

if __name__ == "__main__":
    main()
