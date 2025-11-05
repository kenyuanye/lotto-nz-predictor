from __future__ import annotations
import pandas as pd, numpy as np
from typing import Dict, Tuple, List
from collections import Counter
from itertools import combinations

MAIN_COLS = ['1','2','3','4','5','6']

def per_number_freq(df: pd.DataFrame) -> pd.DataFrame:
    counts = Counter()
    for c in MAIN_COLS:
        vc = df[c].dropna().astype(int).value_counts()
        counts.update(vc.to_dict())
    idx = range(1, 41)
    cnt = pd.Series({i: counts.get(i, 0) for i in idx}, name='count')
    total_slots = df[MAIN_COLS].notna().sum().sum()
    rate = cnt / total_slots if total_slots else cnt*0
    out = pd.DataFrame({'number': idx, 'count': cnt.values, 'rate': rate.values})
    return out

def powerball_freq(df: pd.DataFrame) -> pd.DataFrame:
    vc = df['Power Ball'].dropna().astype(int).value_counts().sort_index()
    idx = range(1, 11)
    cnt = pd.Series({i: int(vc.get(i, 0)) for i in idx})
    total = int(df['Power Ball'].notna().sum())
    rate = cnt / total if total else cnt*0
    return pd.DataFrame({'pb': idx, 'count': cnt.values, 'rate': rate.values})

def hot_pairs(df: pd.DataFrame, top_k: int = 50) -> pd.DataFrame:
    from collections import Counter
    from itertools import combinations
    co = Counter()
    valid = df[MAIN_COLS].dropna()
    for _, row in valid.iterrows():
        vals = row.astype(int).values.tolist()
        for a,b in combinations(vals,2):
            a,b = sorted((a,b))
            co[(a,b)] += 1
    items = sorted(co.items(), key=lambda kv: (-kv[1], kv[0]))
    top = items[:top_k]
    return pd.DataFrame([(a,b,c) for (a,b),c in top], columns=['a','b','count'])

def repeats_from_previous(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    # main positions 1..6
    for pos, c in enumerate(MAIN_COLS, start=1):
        cur = df[c].astype('Int64')
        prev = df[c].shift(1).astype('Int64')
        match = (cur == prev) & cur.notna() & prev.notna()
        rows.append({
            'position': str(pos),                     # <-- always string
            'repeats': int(match.sum()),
            'rate': float(match.mean()) if match.notna().any() else 0.0
        })

    # powerball
    cur_pb = df['Power Ball'].astype('Int64')
    prev_pb = df['Power Ball'].shift(1).astype('Int64')
    pb_match = (cur_pb == prev_pb) & cur_pb.notna() & prev_pb.notna()
    rows.append({
        'position': 'PB',                            # <-- string
        'repeats': int(pb_match.sum()),
        'rate': float(pb_match.mean()) if pb_match.notna().any() else 0.0
    })

    out = pd.DataFrame(rows)
    # Set stable dtypes to keep Streamlit/Arrow happy
    out['position'] = out['position'].astype('string')
    out['repeats']  = out['repeats'].astype('Int64')
    out['rate']     = out['rate'].astype('float64')
    return out

def threshold_stats(df: pd.DataFrame, thresholds: Dict[str, List[int]]) -> pd.DataFrame:
    rows = []
    for i, c in enumerate(MAIN_COLS, start=1):
        t1, t2 = thresholds[f'pos{i}']
        s = df[c].dropna().astype(int)
        rows.append({'position': i,
            f'<{t1}': float((s < t1).mean()) if len(s) else 0.0,
            f'>={t1}': float((s >= t1).mean()) if len(s) else 0.0,
            f'<{t2}': float((s < t2).mean()) if len(s) else 0.0,
            f'>={t2}': float((s >= t2).mean()) if len(s) else 0.0})
    return pd.DataFrame(rows)

def pb_equals_pos1_or_pos2(df: pd.DataFrame) -> Dict[str, float]:
    mask = df[['1','2','Power Ball']].notna().all(axis=1)
    tmp = df.loc[mask, ['1','2','Power Ball']].astype(int)
    count = int(((tmp['Power Ball'] == tmp['1']) | (tmp['Power Ball'] == tmp['2'])).sum())
    total = int(mask.sum())
    return {'count': count, 'rate': (count/total if total else 0.0), 'total': total}

def pb_drop_trend(df: pd.DataFrame) -> Dict[str, float]:
    if 'Jackpot Dropped' not in df.columns:
        return {'has_column': False}
    s = df['Jackpot Dropped'].fillna('N').astype(str).str.upper().str.strip()
    drop_rate = float((s == 'Y').mean()) if len(s) else 0.0
    return {'has_column': True, 'drop_rate': drop_rate, 'count_Y': int((s=='Y').sum()), 'total': int(len(s))}

def gap_distributions(df: pd.DataFrame) -> pd.DataFrame:
    gaps = []
    m = df[MAIN_COLS].dropna()
    for _, row in m.iterrows():
        vals = row.astype(int).values.tolist()
        gaps.append([vals[i]-vals[i-1] for i in range(1, len(vals))])
    if not gaps:
        cols = ['g12','g23','g34','g45','g56']
        return pd.DataFrame(columns=cols)
    arr = np.array(gaps)
    return pd.DataFrame(arr, columns=['g12','g23','g34','g45','g56'])

def longest_missing_numbers(df: pd.DataFrame):
    ages_pb = {}; ages_main = {}
    for v in range(1, 11):
        idx = df.index[df['Power Ball'] == v].tolist()
        ages_pb[v] = (len(df) - 1 - idx[-1]) if idx else np.inf
    for v in range(1, 41):
        idx = []
        for c in MAIN_COLS:
            idx += df.index[df[c] == v].tolist()
        idx.sort()
        ages_main[v] = (len(df) - 1 - idx[-1]) if idx else np.inf
    pos_longest = {}
    for i, c in enumerate(MAIN_COLS, start=1):
        ages = {}
        for v in range(1, 41):
            idx = df.index[df[c] == v].tolist()
            ages[v] = (len(df) - 1 - idx[-1]) if idx else np.inf
        finite = {k:v for k,v in ages.items() if v != np.inf}
        pos_longest[i] = max(finite.items(), key=lambda kv: kv[1]) if finite else (None, None)
    sorted_pb = sorted([(k,v) for k,v in ages_pb.items() if v!=np.inf], key=lambda kv: -kv[1])[:3]
    return {'pb_top3_longest_missing': sorted_pb,
            'overall_longest_missing_number': max([(k,v) for k,v in ages_main.items() if v!=np.inf], key=lambda kv: kv[1]) if any(v!=np.inf for v in ages_main.values()) else (None, None),
            'position_longest_missing': pos_longest}

def exact_duplicates(df: pd.DataFrame):
    key = df[MAIN_COLS].astype('Int64').astype(str).agg('-'.join, axis=1)
    vc = key.value_counts()
    dup_draws = int((vc > 1).sum())
    total_dup_instances = int((vc[vc>1]).sum())
    return {'duplicate_sets': dup_draws, 'duplicate_instances': total_dup_instances}
