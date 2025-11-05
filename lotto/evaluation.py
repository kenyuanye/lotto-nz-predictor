from __future__ import annotations
from typing import Tuple, List, Dict

def ticket_matches(main_draw: Tuple[int,...], ticket: Tuple[int,...]) -> int:
    return len(set(main_draw) & set(ticket))

def powerball_hit(pb_draw: int, pb_ticket: int) -> bool:
    return pb_draw == pb_ticket

def evaluate_predictions_for_draw(main_draw: Tuple[int,...], pb_draw: int,
                                  tickets: List[Tuple[Tuple[int,...], int]]) -> Dict[str, any]:
    if main_draw is None or any(v is None for v in main_draw):
        return {'ok': False, 'reason': 'no_actual_draw_yet'}
    hits = [ticket_matches(main_draw, t) for t, _ in tickets]
    pb_hits = [powerball_hit(pb_draw, pb) for _, pb in tickets]
    import numpy as np
    return {'ok': True, 'best_hit': int(max(hits) if hits else 0),
            'avg_hit': float(np.mean(hits) if hits else 0.0),
            'pb_hit_rate': float(sum(pb_hits)/len(pb_hits)) if pb_hits else 0.0}
