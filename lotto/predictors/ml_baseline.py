from __future__ import annotations
import pandas as pd, numpy as np
from typing import List
from sklearn.linear_model import LogisticRegression

MAIN = ['1','2','3','4','5','6']

def _feature_frame(df: pd.DataFrame, window:int=20) -> pd.DataFrame:
    rows = []
    seen_last = {n: None for n in range(1,41)}
    from collections import deque
    dq = deque(maxlen=window)

    for idx, row in df.iterrows():
        present = set(int(x) for x in row[MAIN].dropna().tolist())
        dq.append(present)
        counts_window = {n: sum(1 for s in dq if n in s) for n in range(1,41)}
        for n in range(1,41):
            age = (idx - seen_last[n]) if seen_last[n] is not None else 9999
            freq_w = counts_window.get(n, 0)
            y = 1 if n in present else 0
            rows.append({'draw_idx': idx, 'number': n, 'age': age, 'freq_w': freq_w, 'y': y})
        for n in present:
            seen_last[n] = idx
    return pd.DataFrame(rows)

def fit_predict_next(df: pd.DataFrame, k:int=6, window:int=20, seed:int=1234) -> List[int]:
    if len(df) < 5:
        import random
        rng = random.Random(seed)
        return sorted(rng.sample(range(1,41), k))
    Xy = _feature_frame(df, window=window)
    X = Xy[['age','freq_w']].values
    y = Xy['y'].values
    clf = LogisticRegression(max_iter=1000)
    try:
        clf.fit(X, y)
        last_idx = int(Xy['draw_idx'].max())
        next_features = Xy[Xy['draw_idx'] == last_idx][['number','age','freq_w']].copy()
        next_features['age'] = next_features['age'] + 1
        probs = clf.predict_proba(next_features[['age','freq_w']].values)[:,1]
        next_features['p'] = probs
        items = next_features.sort_values('p', ascending=False).head(30)
        pw = items['p'].values
        nums = items['number'].values
        g = -np.log(-np.log(np.clip(np.random.random(len(pw)),1e-12,1-1e-12)))
        scores = np.log(pw + 1e-9) + g
        sel = nums[np.argsort(scores)[-k:]].tolist()
        return sorted(sel)
    except Exception:
        import random
        rng = random.Random(seed)
        return sorted(rng.sample(range(1,41), k))
