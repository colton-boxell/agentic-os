#!/bin/bash
# Wrapper to run social media queue runner in the virtual environment
set -e
cd /opt/data/projects/social
source /opt/data/projects/accounting_and_forecast/venv/bin/activate
python scripts/queue_runner.py