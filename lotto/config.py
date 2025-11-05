from __future__ import annotations
import yaml
from dataclasses import dataclass
from typing import List, Dict

DEFAULT_APP_YAML = 'config/app.yaml'
DEFAULT_RULESETS_YAML = 'config/rulesets.yaml'

@dataclass
class AppConfig:
    history: str
    purchases_dir: str
    predictions_dir: str
    reports_dir: str
    recent_mode: str
    recent_n: int
    thresholds: Dict[str, List[int]]
    recency_half_life_draws: int
    hot_pair_window_draws: int
    top_k_pairs: int
    tickets_per_predictor: int
    random_seed: int
    ml_enabled: bool
    ml_model: str
    date_format_ui: str = "MM/DD/YY"

    @staticmethod
    def load(path: str = DEFAULT_APP_YAML) -> 'AppConfig':
        with open(path, 'r') as f:
            raw = yaml.safe_load(f)

        return AppConfig(
            history = raw['paths']['history'],
            purchases_dir = raw['paths']['purchases_dir'],
            predictions_dir = raw['paths']['predictions_dir'],
            reports_dir = raw['paths']['reports_dir'],
            recent_mode = raw['recent']['mode'],
            recent_n = int(raw['recent']['n_draws']),
            thresholds = raw['thresholds'],
            recency_half_life_draws = int(raw['weights']['recency_half_life_draws']),
            hot_pair_window_draws = int(raw['pairs']['hot_pair_window_draws']),
            top_k_pairs = int(raw['pairs']['top_k_display']),
            tickets_per_predictor = int(raw['predictions']['tickets_per_predictor']),
            random_seed = int(raw['predictions']['random_seed']),
            ml_enabled = bool(raw['ml']['enabled']),
            ml_model = str(raw['ml']['model']),
            date_format_ui = raw.get('date_format_ui', 'MM/DD/YY'),
        )

def load_rulesets(path: str = DEFAULT_RULESETS_YAML) -> dict:
    with open(path, 'r') as f:
        return yaml.safe_load(f)
