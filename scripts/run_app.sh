#!/usr/bin/env bash
set -euo pipefail

# Use the project's venv Python to avoid pipx/global env conflicts
VENV_PY="./.venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
  echo "❌ .venv not found or Python missing at .venv/bin/python"
  echo "Create and install deps first:"
  echo "  python3 -m venv .venv"
  echo "  source .venv/bin/activate"
  echo "  pip install -r requirements.txt"
  exit 1
fi

read -p "Enter draw date (MM/DD/YY): " DRAW_DATE

# Ensure the row exists (and is correctly formatted)
"$VENV_PY" -m lotto.cli --date "$DRAW_DATE"

# Launch Streamlit with the same interpreter/environment
exec "$VENV_PY" -m streamlit run app.py -- --date "$DRAW_DATE"
