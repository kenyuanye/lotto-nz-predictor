from __future__ import annotations
import numpy as np

def recency_weights(df, half_life_draws: int, N: int = 40) -> np.ndarray:
    import numpy as np
    lam = np.log(2) / max(1, half_life_draws)
    ages = np.arange(len(df)-1, -1, -1)
    row_w = np.exp(-lam * ages)
    counts = np.ones(N, dtype=float)
    main_cols = ['1','2','3','4','5','6']
    for i, (_, row) in enumerate(df[main_cols].iterrows()):
        for val in row.dropna().astype(int).tolist():
            counts[val-1] += row_w[i]
    return counts / counts.sum()

def recency_weights_pb(df, half_life_draws: int, N: int = 10) -> np.ndarray:
    lam = np.log(2) / max(1, half_life_draws)
    ages = np.arange(len(df)-1, -1, -1)
    row_w = np.exp(-lam * ages)
    counts = np.ones(N, dtype=float)
    col = 'Power Ball'
    for i, val in enumerate(df[col].fillna(0).astype(int).tolist()):
        if val > 0:
            counts[val-1] += row_w[i]
    return counts / counts.sum()
