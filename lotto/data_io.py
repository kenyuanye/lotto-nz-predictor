from __future__ import annotations

from datetime import datetime
from typing import List, Dict, Any

import numpy as np
import pandas as pd

# --------------------------------------------------------------------
# Behavior toggles
# --------------------------------------------------------------------
AUTO_SORT_ON_LOAD = True          # If a row's 1..6 aren't ascending, sort them in-place instead of raising
DUPLICATE_ROW_POLICY = "warn"     # "error" -> raise if duplicates within 1..6; "warn" -> print a warning

# Canonical column names we target after normalization
VALID_COLS = ["Draw Number", "Draw Date", "1", "2", "3", "4", "5", "6", "Power Ball"]
OPTIONAL_COLS = ["Jackpot Dropped"]
MAIN_COLS: List[str] = ["1", "2", "3", "4", "5", "6"]


# ---------- Header normalization ----------

def _canon(col: object) -> str:
    """
    Normalize a header value to one of our canonical names if possible.
    Handles:
      - numeric headers 1..6 (Excel often makes them ints)
      - case/spacing variants (e.g., 'powerball', 'Draw #', 'Draw No')
      - minor typos with separators like '_' or '-'
    """
    # Numeric columns 1..6 -> "1".."6"
    if isinstance(col, (int, float)) and not pd.isna(col):
        iv = int(col)
        if 1 <= iv <= 6:
            return str(iv)

    s = str(col).strip()
    s_comp = s.replace("_", " ").replace("-", " ").strip()
    s_low = s_comp.lower()

    # Draw Number variants
    if s_low in {"draw number", "draw no", "draw #", "draw num", "draw"}:
        return "Draw Number"

    # Draw Date variants
    if s_low in {"draw date", "date", "drawdate"}:
        return "Draw Date"

    # Powerball variants
    if s_low in {"power ball", "powerball", "power ball#", "powerball#", "pb"}:
        return "Power Ball"

    # Jackpot Dropped variants (optional)
    if s_low in {"jackpot dropped", "jackpot", "dropped", "claimed", "pb dropped", "pb claimed"}:
        return "Jackpot Dropped"

    # Numeric strings "1".."6"
    if s_low in {"1", "2", "3", "4", "5", "6"}:
        return s_low  # will match "1".."6"

    # Fallback: keep original text
    return s


def _normalize_headers(df: pd.DataFrame) -> pd.DataFrame:
    new_cols = [_canon(c) for c in df.columns]
    out = df.copy()
    out.columns = new_cols
    return out


# ---------- Date helpers ----------

def _parse_date_any(x: Any) -> pd.Timestamp | pd.NaT:
    """
    Robust parser for historical 'Draw Date' values:

    Accepts:
      - pandas/py datetime objects
      - ISO strings like '2002-11-02' or '2002-11-02 00:00:00'
      - US formats like 'MM/DD/YY' or 'MM/DD/YYYY'
      - Excel serials (numeric days since 1899-12-30)

    Returns pandas Timestamp (naive) or NaT.
    """
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return pd.NaT

    # Already a datetime/timestamp
    if isinstance(x, (datetime, pd.Timestamp)):
        return pd.Timestamp(x)

    # Numeric Excel serial (allow ints/floats that look like dates)
    if isinstance(x, (int, float)) and not pd.isna(x):
        try:
            return pd.to_datetime("1899-12-30") + pd.to_timedelta(float(x), unit="D")
        except Exception:
            pass  # fall through to string parsing

    # Strings: try pandas flexible parser
    s = str(x).strip()
    if not s:
        return pd.NaT
    ts = pd.to_datetime(s, errors="coerce", dayfirst=False)
    return ts


def _format_date_mmddyy(ts: pd.Timestamp) -> str:
    return ts.strftime("%m/%d/%y")


# ---------- Public API ----------

def load_history(path: str) -> pd.DataFrame:
    """
    Load the authoritative draw history Excel file.

    - Normalizes headers (numeric 1..6 → "1".."6"; common variants accepted).
    - Validates required headers exist after normalization.
    - Parses 'Draw Date' into 'Draw Date Parsed' using robust parser (accept ISO, US, Excel serial).
    - Coerces numeric columns to pandas Int64 (nullable integer).
    - Ensures 1..6 are ascending (auto-sorts if AUTO_SORT_ON_LOAD=True); optionally checks duplicates.
    - Checks ranges: main numbers in 1..40, Power Ball in 1..10.
    - Sorts by date.
    """
    # Read as generic objects; content cells will be parsed later
    df = pd.read_excel(path, dtype=object)
    df = _normalize_headers(df)

    # Validate required headers
    missing = [c for c in VALID_COLS if c not in df.columns]
    if missing:
        present = list(df.columns)
        raise ValueError(
            "Missing required columns in history file after header normalization: "
            f"{missing}\nPresent columns: {present}\n"
            "Fix the header row or update the normalizer in lotto/data_io.py:_canon()."
        )

    # Keep only known columns (plus optional)
    keep = [c for c in VALID_COLS + OPTIONAL_COLS if c in df.columns]
    df = df[keep].copy()

    # Parse date (robust)
    df["Draw Date Parsed"] = df["Draw Date"].apply(_parse_date_any)

    # Coerce numerics (nullable ints)
    for col in ["Draw Number", *MAIN_COLS, "Power Ball"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    # Ascending & duplicate checks for rows with full main set present
    mask_full = df[MAIN_COLS].notna().all(axis=1)
    if mask_full.any():
        vals = df.loc[mask_full, MAIN_COLS].astype(int).to_numpy()
        sorted_vals = np.sort(vals, axis=1)
        asc_mask = (vals == sorted_vals).all(axis=1)

        if not asc_mask.all():
            # Rows that need sorting
            need_sort_idx = df.loc[mask_full].index[~asc_mask]
            if AUTO_SORT_ON_LOAD:
                # Apply sort only to those rows
                df.loc[need_sort_idx, MAIN_COLS] = pd.DataFrame(
                    sorted_vals[~asc_mask, :],
                    index=need_sort_idx,
                    columns=MAIN_COLS,
                )
                print(
                    f"[data_io] Auto-sorted {len(need_sort_idx)} non-ascending row(s) "
                    f"(indices: {list(need_sort_idx[:10])}{'...' if len(need_sort_idx)>10 else ''})."
                )
            else:
                raise ValueError(
                    "Columns 1..6 must be ascending (smallest→largest). "
                    f"Examples of offending 0-based row indices: {list(need_sort_idx[:5])}"
                )

        # Duplicate check within a row: Lotto draws must have 6 distinct numbers
        # Compute on the (now possibly sorted) matrix:
        new_vals = df.loc[mask_full, MAIN_COLS].astype(int).to_numpy()
        uniq_counts = np.apply_along_axis(lambda r: len(np.unique(r)), 1, new_vals)
        dup_mask = uniq_counts < 6
        if dup_mask.any():
            dup_idx = df.loc[mask_full].index[dup_mask]
            msg = (
                "[data_io] Detected duplicate numbers within a draw in rows "
                f"(0-based indices): {list(dup_idx[:10])}{'...' if len(dup_idx)>10 else ''}."
            )
            if DUPLICATE_ROW_POLICY.lower() == "error":
                raise ValueError(msg)
            else:
                print(msg)

    # Range checks
    for col in MAIN_COLS:
        if df[col].notna().any():
            bad = df[col].dropna().astype(int)
            if ((bad < 1) | (bad > 40)).any():
                raise ValueError(f"Column {col} out of range 1..40")
    if df["Power Ball"].notna().any():
        bad_pb = df["Power Ball"].dropna().astype(int)
        if ((bad_pb < 1) | (bad_pb > 10)).any():
            raise ValueError("Power Ball out of range 1..10")

    # Sort by parsed date
    df = df.sort_values("Draw Date Parsed").reset_index(drop=True)
    return df


def ensure_draw_row(df: pd.DataFrame, date_mmddyy: str) -> pd.DataFrame:
    """
    Ensure there is a row for the given MM/DD/YY date.
    If missing, insert a new row with blank results (treated as upcoming draw).
    """
    # this path is user input -> enforce MM/DD/YY here
    try:
        target = datetime.strptime(date_mmddyy, "%m/%d/%y")
    except ValueError as e:
        raise ValueError("Invalid date format. Use MM/DD/YY.") from e

    target_ts = pd.Timestamp(target)
    if not (df["Draw Date Parsed"] == target_ts).any():
        new_row = {
            "Draw Number": pd.NA,
            "Draw Date": date_mmddyy,   # keep your canonical string format
            "1": pd.NA,
            "2": pd.NA,
            "3": pd.NA,
            "4": pd.NA,
            "5": pd.NA,
            "6": pd.NA,
            "Power Ball": pd.NA,
            "Draw Date Parsed": target_ts,
        }
        if "Jackpot Dropped" in df.columns:
            new_row["Jackpot Dropped"] = "N"
        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
        df = df.sort_values("Draw Date Parsed").reset_index(drop=True)
    return df


def save_history(df: pd.DataFrame, path: str) -> None:
    """Write back to Excel, dropping the parsed date helper column."""
    out = df.drop(columns=["Draw Date Parsed"])
    out.to_excel(path, index=False)


def upcoming_draw_dates(df: pd.DataFrame) -> list[str]:
    """
    Return list of Draw Date strings that represent upcoming draws.

    Definition: upcoming draw = date present AND **all** result fields empty
    (i.e., all of '1..6' and 'Power Ball' are NaN).
    """
    mask_upcoming = df[MAIN_COLS + ["Power Ball"]].isna().all(axis=1) & df["Draw Date"].notna()
    return list(df.loc[mask_upcoming, "Draw Date"].astype(str).unique())
