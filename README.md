# Lotto NZ Predictor (Streamlit)

A local Streamlit app for NZ Lotto (6/40) + Powerball (1–10). It computes analysis over full vs recent history, 
produces rule-based and ML baseline predictions, tracks accuracy, and logs backtests.

## Quick start
```bash
# 1) Create the project structure (current dir) and copy sample files
bash scripts/setup_project.sh

# 2) Activate venv and install deps
source .venv/bin/activate
pip install -r requirements.txt

# 3) Launch (prompts for draw date in MM/DD/YY)
bash scripts/run_app.sh
```
