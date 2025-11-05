from __future__ import annotations
import argparse
from lotto.config import AppConfig
from lotto.data_io import load_history, ensure_draw_row, save_history
from datetime import datetime

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--date', required=True, help='Draw date in MM/DD/YY')
    p.add_argument('--config', default='config/app.yaml')
    args = p.parse_args()

    cfg = AppConfig.load(args.config)
    df = load_history(cfg.history)

    try:
        datetime.strptime(args.date, "%m/%d/%y")
    except ValueError:
        raise SystemExit("Invalid date. Use MM/DD/YY.")

    df2 = ensure_draw_row(df, args.date)
    if len(df2) != len(df):
        save_history(df2, cfg.history)
        print(f"Inserted new upcoming draw row for {args.date}.")
    else:
        print(f"Draw date {args.date} already present.")
    print("OK")

if __name__ == '__main__':
    main()
