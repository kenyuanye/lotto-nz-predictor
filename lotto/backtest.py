from __future__ import annotations
import pandas as pd
from lotto.data_io import load_history
from lotto.prediction import historical_ticket_set
from lotto.predictors.ruleset_predictor import RuleConfig, generate_tickets, predict_powerball
from lotto.evaluation import evaluate_predictions_for_draw

def rolling_backtest(history_path: str, start_idx: int = 50, tickets: int = 10, seed: int = 1234) -> pd.DataFrame:
    df = load_history(history_path)
    rows = []
    for t in range(start_idx, len(df)):
        train = df.iloc[:t]
        test = df.iloc[t]
        rc = RuleConfig(thresholds={'pos1':[10,15],'pos2':[10,15],'pos3':[20,25],'pos4':[20,25],'pos5':[30,35],'pos6':[30,35], "_half_life_draws": 52},
                        avoid_last_draw=True, avoid_recent_draws=3)
        tickets_main = generate_tickets(train, rc, tickets=tickets, seed=seed+t, dedup_history=historical_ticket_set(train))
        pbs = [predict_powerball(train, 52, seed=seed+t+i) for i in range(len(tickets_main))]
        if pd.isna(test['1']) or pd.isna(test['Power Ball']):
            continue
        main_draw = tuple(int(test[c]) for c in ['1','2','3','4','5','6'])
        pb_draw = int(test['Power Ball'])
        results = evaluate_predictions_for_draw(main_draw, pb_draw, list(zip(tickets_main, pbs)))
        rows.append({'index': t, 'date': str(test['Draw Date']), **results})
    return pd.DataFrame(rows)
