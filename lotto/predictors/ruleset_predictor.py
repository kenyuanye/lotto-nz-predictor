from __future__ import annotations
import numpy as np, random
from typing import List, Tuple, Set
from lotto.rules.base import RuleConfig, Context, passes_position_thresholds, violates_avoidance
from lotto.rules.recency import recency_weights, recency_weights_pb

def sample_without_replacement(weights: np.ndarray, k: int, rng: random.Random) -> List[int]:
    # Use weighted random choice repeatedly without replacement
    pool = list(range(1, len(weights)+1))
    w = weights.copy().astype(float)
    chosen = []
    for _ in range(k):
        probs = w / w.sum()
        x = rng.choices(pool, weights=probs, k=1)[0]
        idx = pool.index(x)
        chosen.append(x)
        pool.pop(idx)
        w = np.delete(w, idx)
    return sorted(chosen)

def build_context(df, avoid_recent_draws: int) -> Context:
    last_row = df[['1','2','3','4','5','6']].dropna().astype(int).tail(1)
    last_draw = tuple(last_row.values.flatten().tolist()) if not last_row.empty else None
    recent_numbers: Set[int] = set()
    if avoid_recent_draws > 0:
        recent = df[['1','2','3','4','5','6']].dropna().astype(int).tail(avoid_recent_draws)
        for _, row in recent.iterrows():
            recent_numbers |= set(row.values.tolist())
    return Context(last_draw=last_draw, recent_numbers=recent_numbers)

def generate_tickets(df, config: RuleConfig, tickets: int, seed: int,
                     dedup_history: Set[Tuple[int,...]] | None = None,
                     exclude_set: Set[Tuple[int,...]] | None = None) -> List[Tuple[int,...]]:
    rng = random.Random(seed)
    w = recency_weights(df, half_life_draws=config.thresholds.get("_half_life_draws", 52)) if config else (np.ones(40)/40.0)
    ctx = build_context(df, config.avoid_recent_draws if config else 0)
    out = []
    trials = 0
    while len(out) < tickets and trials < tickets * 200:
        picks = sample_without_replacement(w, 6, rng)
        t = tuple(picks)
        if config and violates_avoidance(t, ctx, config.avoid_last_draw, config.avoid_recent_draws):
            trials += 1; continue
        if config and not passes_position_thresholds(t, config.thresholds):
            trials += 1; continue
        if dedup_history and t in dedup_history:
            trials += 1; continue
        if exclude_set and t in exclude_set:
            trials += 1; continue
        out.append(t)
        trials += 1
    return out

def predict_powerball(df, half_life_draws: int, seed: int) -> int:
    w = recency_weights_pb(df, half_life_draws=half_life_draws, N=10)
    rng = random.Random(seed)
    choices = list(range(1, 11))
    return rng.choices(choices, weights=w.tolist(), k=1)[0]
