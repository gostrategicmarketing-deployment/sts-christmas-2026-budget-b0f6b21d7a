#!/bin/zsh
# Double-click to open the Christmas 2026 Budget Rebalance Tracker with a Refresh button.
# If it is already running, this just opens the page.
cd "$(dirname "$0")"
if curl -s -o /dev/null http://localhost:8780/; then
  open http://localhost:8780/
  exit 0
fi
exec python3 serve.py
