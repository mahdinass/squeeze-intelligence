#!/bin/sh
# Download whatever is new and rebuild both halves of the dashboard. Takes about 20 minutes on an
# empty machine. US stocks gain a week at a time, crypto a month at a time.
set -e
cd "$(dirname "$0")/.."
export PYTHONPATH=. PYTHONWARNINGS=ignore
python scripts/build_dataset.py > /dev/null
python scripts/paper_trade.py
python scripts/build_dashboard.py
python scripts/build_stocks.py --refresh
python scripts/build_stock_dashboard.py
