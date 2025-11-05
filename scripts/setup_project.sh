#!/usr/bin/env bash
set -euo pipefail

# ------------------------------------------------------------
# Lotto NZ Predictor – project setup & sanity checker
# ------------------------------------------------------------
# Usage:
#   bash scripts/setup_project.sh [--install-deps]
#
# What it does:
#   - Ensures directories exist
#   - Writes missing configs with defaults
#   - Ensures a history file exists (XLSX preferred, CSV fallback)
#   - If purchases dir has no files, creates a ready-to-fill template
#   - Optionally creates .venv and installs dependencies
# ------------------------------------------------------------

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Basic styles
CHECK="✅"
MAKE="🛠️ "
WARN="⚠️ "
CROSS="❌"

info()  { echo "  $MAKE $*"; }
ok()    { echo "  $CHECK $*"; }
warn()  { echo "  $WARN $*"; }
err()   { echo "  $CROSS $*" >&2; }

INSTALL_DEPS=0
if [[ "${1:-}" == "--install-deps" ]]; then
  INSTALL_DEPS=1
fi

cd "$ROOT_DIR"

# ------------------------------------------------------------
# 1) Ensure directories
# ------------------------------------------------------------
DIRS=(config data data/purchases data/predictions reports lotto lotto/rules lotto/predictors scripts .cache tests)
for d in "${DIRS[@]}"; do
  if [[ -d "$d" ]]; then
    ok "Directory exists: $d"
  else
    info "Creating directory: $d"
    mkdir -p "$d"
  fi
done

# ------------------------------------------------------------
# 2) Ensure requirements.txt
# ------------------------------------------------------------
if [[ -f requirements.txt ]]; then
  ok "requirements.txt present"
else
  info "Writing requirements.txt"
  cat > requirements.txt <<'EOF'
streamlit>=1.33
pandas>=2.1
numpy>=1.26
scikit-learn>=1.4
PyYAML>=6.0
plotly>=5.22
openpyxl>=3.1
EOF
fi

# ------------------------------------------------------------
# 3) Ensure configs
# ------------------------------------------------------------
if [[ -f config/app.yaml ]]; then
  ok "config/app.yaml present"
else
  info "Writing config/app.yaml"
  cat > config/app.yaml <<'EOF'
paths:
  history: data/draw_history.xlsx
  purchases_dir: data/purchases
  predictions_dir: data/predictions
  reports_dir: reports

recent:
  mode: last_n_draws
  n_draws: 20

thresholds:
  pos1: [10, 15]
  pos2: [10, 15]
  pos3: [20, 25]
  pos4: [20, 25]
  pos5: [30, 35]
  pos6: [30, 35]

weights:
  recency_half_life_draws: 52

pairs:
  hot_pair_window_draws: 20
  top_k_display: 50

predictions:
  tickets_per_predictor: 10
  random_seed: 1234

ml:
  enabled: true
  model: "logreg"   # or "gbrt"

date_format_ui: "MM/DD/YY"
EOF
fi

if [[ -f config/rulesets.yaml ]]; then
  ok "config/rulesets.yaml present"
else
  info "Writing config/rulesets.yaml"
  cat > config/rulesets.yaml <<'EOF'
rulesets:
  all:
    position_thresholds: true
    avoid_last_draw: true
    avoid_recent_draws: 3
    recency_weighting: true
    encourage_hot_pairs_top: 50

  conservative:
    avoid_recent_draws: 5
    recency_weighting: true

  single_pos1_lt10:
    position_thresholds_only: [pos1_lt_10]
EOF
fi

# ------------------------------------------------------------
# 4) Ensure history file exists (prefer XLSX; CSV fallback)
# ------------------------------------------------------------
HIST_XLSX="data/draw_history.xlsx"
HIST_CSV="data/draw_history.csv"

create_history_python() {
  # Writes a small XLSX history compatible with our loader.
  python3 - <<'PY'
import pandas as pd
rows = [
    (1, "09/20/25", 1, 7, 12, 18, 25, 33, 6, "N"),
    (2, "09/27/25", 2, 9, 13, 21, 26, 38, 4, "N"),
    (3, "10/04/25", 5, 10, 14, 19, 27, 35, 1, "Y"),
    (4, "10/25/25", None, None, None, None, None, None, None, "N"),
]
df = pd.DataFrame(rows, columns=["Draw Number","Draw Date","1","2","3","4","5","6","Power Ball","Jackpot Dropped"])
df.to_excel("data/draw_history.xlsx", index=False)
print("Wrote data/draw_history.xlsx")
PY
}

create_history_csv() {
  info "Falling back to CSV history (no pandas/openpyxl available)"
  cat > "$HIST_CSV" <<'EOF'
Draw Number,Draw Date,1,2,3,4,5,6,Power Ball,Jackpot Dropped
1,09/20/25,1,7,12,18,25,33,6,N
2,09/27/25,2,9,13,21,26,38,4,N
3,10/04/25,5,10,14,19,27,35,1,Y
4,10/25/25,,,,,,,,
EOF
  warn "Created data/draw_history.csv. Convert to XLSX (same headers) for full app compatibility."
}

if [[ -f "$HIST_XLSX" ]]; then
  ok "$HIST_XLSX present"
else
  info "Creating $HIST_XLSX sample (requires Python + pandas + openpyxl)"
  if command -v python3 >/dev/null 2>&1; then
    if python3 -c "import pandas, openpyxl" >/dev/null 2>&1; then
      create_history_python || { err "Failed to write $HIST_XLSX"; exit 1; }
      ok "Wrote $HIST_XLSX"
    else
      create_history_csv
    fi
  else
    create_history_csv
  fi
fi

# ------------------------------------------------------------
# 5) Ensure purchases: if none, create a ready-to-fill template
# ------------------------------------------------------------
PURCHASES_DIR="data/purchases"
TEMPLATE_DATE="$(date +"%Y-%m-%d")"
PURCHASES_COUNT=$(ls -1 "$PURCHASES_DIR"/buydraw_*.csv 2>/dev/null | wc -l | tr -d '[:space:]')

if [[ "$PURCHASES_COUNT" == "0" ]]; then
  info "No purchase files found in $PURCHASES_DIR — creating a template"
  TEMPLATE_FILE="$PURCHASES_DIR/buydraw_TEMPLATE_${TEMPLATE_DATE}.csv"
  cat > "$TEMPLATE_FILE" <<'EOF'
ticket_id,n1,n2,n3,n4,n5,n6,powerball
# Fill your tickets as rows below (remove this comment line if you prefer):
# 1,3,9,14,22,27,35,4
# 2,1,12,18,24,33,40,6
EOF
  # NOTE: our loader ignores purchases comments only if removed; keep header, then real rows.
  warn "A commented example is included — remove comment lines ('# ...') before the app reads it."
  cat > "$PURCHASES_DIR/README_purchases.md" <<'EOF'
# Purchases file format

File name pattern:
  buydraw_YYYY-MM-DD.csv

Columns:
  ticket_id,n1,n2,n3,n4,n5,n6,powerball

Notes:
- n1..n6 must be ascending (smallest→largest).
- powerball is 1..10.
- Do not include comment lines in the final CSV (remove any lines that start with '#').
- Save one file per draw date.
EOF
  ok "Created $TEMPLATE_FILE and README_purchases.md"
else
  ok "Found $PURCHASES_COUNT purchases file(s) in $PURCHASES_DIR"
fi

# ------------------------------------------------------------
# 6) Optional: create .venv and install deps
# ------------------------------------------------------------
if [[ "$INSTALL_DEPS" -eq 1 ]]; then
  if [[ ! -d .venv ]]; then
    info "Creating Python virtual environment (.venv)"
    python3 -m venv .venv
  fi
  info "Installing dependencies into .venv"
  source .venv/bin/activate
  pip install --upgrade pip
  pip install -r requirements.txt
  ok "Dependencies installed in .venv"
else
  warn "Skipping dependency install. Run with: bash scripts/setup_project.sh --install-deps"
fi

# ------------------------------------------------------------
# Summary
# ------------------------------------------------------------
echo
ok "Setup complete."
echo "  Project root: $ROOT_DIR"
echo "  History file: $( [[ -f $HIST_XLSX ]] && echo $HIST_XLSX || echo $HIST_CSV )"
echo "  Purchases dir: $PURCHASES_DIR"
echo "  Predictions dir: data/predictions"
echo "  Reports dir: reports"
