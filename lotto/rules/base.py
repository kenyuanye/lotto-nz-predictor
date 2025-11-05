from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Tuple, List, Set

@dataclass
class RuleConfig:
    thresholds: dict
    avoid_last_draw: bool = False
    avoid_recent_draws: int = 0

@dataclass
class Context:
    last_draw: Optional[Tuple[int,...]]
    recent_numbers: Set[int]

def passes_position_thresholds(ticket: Tuple[int,...], thresholds: dict) -> bool:
    # Placeholder: thresholds currently used as weights (not hard constraints)
    return True

def violates_avoidance(ticket: Tuple[int,...], ctx: Context, strict_last: bool, avoid_recent_draws: int) -> bool:
    if strict_last and ctx.last_draw:
        if set(ticket) & set(ctx.last_draw):
            return True
    if avoid_recent_draws > 0 and ctx.recent_numbers:
        if set(ticket) & set(ctx.recent_numbers):
            return True
    return False
