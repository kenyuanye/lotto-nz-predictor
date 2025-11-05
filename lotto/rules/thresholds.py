from __future__ import annotations
from typing import Tuple, Dict

def threshold_weight(ticket: Tuple[int,...], thresholds: Dict[str, list]) -> float:
    w = 1.0
    for i, val in enumerate(ticket, start=1):
        t1, t2 = thresholds.get(f'pos{i}', [None, None])
        if t1 is not None and val < t1: w *= 1.05
        if t2 is not None and val < t2: w *= 1.02
    return w
