#!/usr/bin/env bash
set -euo pipefail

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

# Also ensure an empty purchases file exists for this date
DATE_ISO="$("$VENV_PY" - <<PY
import pandas as pd
print(pd.to_datetime("$DRAW_DATE", format="%m/%d/%y").strftime("%Y-%m-%d"))
PY
)"
PURCHASES_DIR="data/purchases"
PURCHASES_FILE="$PURCHASES_DIR/buydraw_${DATE_ISO}.csv"
mkdir -p "$PURCHASES_DIR"
if [ ! -f "$PURCHASES_FILE" ]; then
  echo "ticket_id,n1,n2,n3,n4,n5,n6,powerball" > "$PURCHASES_FILE"
  echo "🛠️  Created empty purchases file: $PURCHASES_FILE"
fi

# Launch Streamlit with the same interpreter/environment
exec "$VENV_PY" -m streamlit run app.py -- --date "$DRAW_DATE"
