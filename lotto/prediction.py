from __future__ import annotations
import os, pandas as pd
from typing import List, Tuple, Set
from lotto.config import AppConfig, load_rulesets
from lotto.data_io import load_history
from lotto.predictors.ruleset_predictor import RuleConfig, generate_tickets, predict_powerball
from lotto.predictors.ml_baseline import fit_predict_next

def historical_ticket_set(df: pd.DataFrame) -> Set[Tuple[int,...]]:
    mask = df[['1','2','3','4','5','6']].notna().all(axis=1)
    tups = [tuple(int(x) for x in row) for row in df.loc[mask, ['1','2','3','4','5','6']].values]
    return set(tups)

def purchased_ticket_set(purchases_path: str) -> Set[Tuple[int,...]]:
    if not os.path.exists(purchases_path):
        return set()
    dfp = pd.read_csv(purchases_path)
    main_cols = [c for c in dfp.columns if c.startswith('n')]
    tups = [tuple(int(x) for x in row) for row in dfp[main_cols].values]
    return set(tups)

def save_predictions(path: str, tickets: List[Tuple[int,...]], pbs: List[int] | None = None):
    import csv
    cols = ['ticket_id'] + [f'n{i}' for i in range(1,7)] + (['powerball'] if pbs else [])
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(cols)
        for i, t in enumerate(tickets, start=1):
            row = [i] + list(t) + ([pbs[i-1]] if pbs else [])
            w.writerow(row)

def generate_all_predictions(cfg: AppConfig, date_iso: str, rulesets_conf: dict):
    df = load_history(cfg.history)
    hist_set = historical_ticket_set(df)
    purchases_file = os.path.join(cfg.purchases_dir, f"buydraw_{date_iso}.csv")
    purchased_set = purchased_ticket_set(purchases_file)
    exclude = purchased_set

    for name, spec in rulesets_conf.get('rulesets', {}).items():
        rc = RuleConfig(
            thresholds={**cfg.thresholds, "_half_life_draws": cfg.recency_half_life_draws},
            avoid_last_draw=bool(spec.get('avoid_last_draw', False)),
            avoid_recent_draws=int(spec.get('avoid_recent_draws', 0)),
        )
        tickets = generate_tickets(df=df, config=rc, tickets=cfg.tickets_per_predictor, seed=cfg.random_seed,
                                   dedup_history=hist_set, exclude_set=exclude)
        pb_list = [predict_powerball(df, cfg.recency_half_life_draws, seed=cfg.random_seed+i) for i in range(len(tickets))]
        out_path = os.path.join(cfg.predictions_dir, f"predictdraw_{name}_{date_iso}.csv")
        save_predictions(out_path, tickets, pb_list)

    if cfg.ml_enabled:
        ml_tickets = [tuple(fit_predict_next(df, k=6, seed=cfg.random_seed+i)) for i in range(cfg.tickets_per_predictor)]
        from lotto.predictors.ruleset_predictor import predict_powerball as pb_pred
        ml_pbs = [pb_pred(df, cfg.recency_half_life_draws, seed=cfg.random_seed+i) for i in range(len(ml_tickets))]
        out_path = os.path.join(cfg.predictions_dir, f"predictdraw_ML_{date_iso}.csv")
        save_predictions(out_path, ml_tickets, ml_pbs)
