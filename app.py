import os, sys, argparse, glob
import streamlit as st
import pandas as pd
from lotto.config import AppConfig, load_rulesets
from lotto.data_io import load_history, upcoming_draw_dates
from lotto.analysis import per_number_freq, powerball_freq, hot_pairs, repeats_from_previous, threshold_stats, pb_equals_pos1_or_pos2, pb_drop_trend, gap_distributions, longest_missing_numbers, exact_duplicates
from lotto.prediction import generate_all_predictions
from lotto.backtest import rolling_backtest

def get_args():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--date', type=str, default=None)
    args, _ = parser.parse_known_args()
    return args

def main():
    st.set_page_config(page_title="Lotto NZ Predictor", layout="wide")
    args = get_args()
    cfg = AppConfig.load()
    rulesets = load_rulesets()

    st.sidebar.title("Settings")
    selected_date = st.sidebar.text_input("Selected draw date (MM/DD/YY)", value=args.date or "")
    recent_n = st.sidebar.number_input("Recent window: last N draws", min_value=1, max_value=500, value=cfg.recent_n, step=1)

    df = load_history(cfg.history)
    st.sidebar.markdown(f"**History rows:** {len(df)}")

    tabs = st.tabs(["Dashboard", "Analysis — Full", "Analysis — Recent", "Predictions", "Backtest & Accuracy", "Settings"])

    with tabs[0]:
        st.header("Dashboard")
        st.write("Upcoming draws found:", upcoming_draw_dates(df))
        st.write("Selected date:", selected_date or "(none)")

    with tabs[1]:
        st.header("Analysis — Full")
        render_analysis(df, cfg)

    with tabs[2]:
        st.header(f"Analysis — Recent (last {recent_n} draws)")
        dfr = df.tail(int(recent_n))
        render_analysis(dfr, cfg)

    # Predictions
    with tabs[3]:
        st.header("Predictions")

        st.write("Rulesets:", list(rulesets.get('rulesets', {}).keys()) + (["ML"] if cfg.ml_enabled else []))
        tickets = st.number_input("Tickets per predictor", min_value=1, max_value=100, value=cfg.tickets_per_predictor, step=1)

        colA, colB = st.columns([1, 1])
        with colA:
            if st.button("Generate predictions for selected date"):
                if not selected_date:
                    st.error("Enter a draw date (MM/DD/YY) in the sidebar first.")
                else:
                    date_iso = _date_to_iso(selected_date)
                    if not date_iso:
                        st.error("Invalid date format. Use MM/DD/YY.")
                    else:
                        generate_all_predictions(cfg, date_iso, rulesets)
                        st.success(f"Wrote prediction files to {cfg.predictions_dir} for {selected_date} ({date_iso}).")

        with colB:
            if st.button("Refresh predictions view"):
                pass  # Streamlit reruns; the viewer below will pick up files

    # Viewer with explanations
        render_predictions_for_date(cfg, selected_date, rulesets)


    with tabs[4]:
        st.header("Backtest & Accuracy")
        start_idx = st.number_input("Backtest start index", min_value=5, max_value=max(5, len(df)-1), value=min(50, max(5, len(df)-1)), step=1)
        if st.button("Run rolling backtest"):
            bt = rolling_backtest(cfg.history, start_idx=int(start_idx), tickets=int(cfg.tickets_per_predictor), seed=int(cfg.random_seed))
            st.dataframe(bt)
            out = os.path.join(cfg.reports_dir, "backtest.csv")
            bt.to_csv(out, index=False)
            st.success(f"Saved {out}")

    with tabs[5]:
        st.header("Settings")
        st.json({
            "paths": {"history": cfg.history, "purchases_dir": cfg.purchases_dir, "predictions_dir": cfg.predictions_dir, "reports_dir": cfg.reports_dir},
            "recent": {"mode": cfg.recent_mode, "n_draws": cfg.recent_n},
            "thresholds": cfg.thresholds,
            "weights": {"recency_half_life_draws": cfg.recency_half_life_draws},
            "pairs": {"hot_pair_window_draws": cfg.hot_pair_window_draws, "top_k_display": cfg.top_k_pairs},
            "predictions": {"tickets_per_predictor": cfg.tickets_per_predictor, "random_seed": cfg.random_seed},
            "ml": {"enabled": cfg.ml_enabled, "model": cfg.ml_model},
            "date_format_ui": cfg.date_format_ui
        })
        
# --- Helpers for predictions UI -------------------------------------------------

MAIN_OUT_COLS = [f"n{i}" for i in range(1, 7)]

def _date_to_iso(date_str: str) -> str | None:
    try:
        return pd.to_datetime(date_str, format="%m/%d/%y").strftime("%Y-%m-%d")
    except Exception:
        return None

def _list_prediction_files(pred_dir: str, date_iso: str) -> list[str]:
    pattern = os.path.join(pred_dir, f"predictdraw_*_{date_iso}.csv")
    return sorted(glob.glob(pattern))

def _predtype_from_filename(path: str, date_iso: str) -> str:
    base = os.path.basename(path)
    prefix = "predictdraw_"
    suffix = f"_{date_iso}.csv"
    if base.startswith(prefix) and base.endswith(suffix):
        return base[len(prefix): -len(suffix)]
    return base

def _load_prediction_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    # Normalize dtypes for Streamlit/Arrow
    if "ticket_id" in df.columns:
        df["ticket_id"] = pd.to_numeric(df["ticket_id"], errors="coerce").astype("Int64")
    for c in MAIN_OUT_COLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").astype("Int64")
    if "powerball" in df.columns:
        df["powerball"] = pd.to_numeric(df["powerball"], errors="coerce").astype("Int64")
    return df

def _top_numbers(df: pd.DataFrame, top_k: int = 5) -> pd.DataFrame:
    counts = {}
    for c in MAIN_OUT_COLS:
        if c in df.columns:
            vc = df[c].dropna().astype(int).value_counts()
            for n, cnt in vc.items():
                counts[n] = counts.get(n, 0) + int(cnt)
    s = pd.Series(counts).sort_values(ascending=False)
    if s.empty:
        return pd.DataFrame(columns=["number", "count"])
    out = s.head(top_k).rename_axis("number").reset_index(name="count")
    out["number"] = out["number"].astype("Int64")
    out["count"] = out["count"].astype("Int64")
    return out

def _pb_distribution(df: pd.DataFrame) -> pd.DataFrame:
    if "powerball" not in df.columns:
        return pd.DataFrame(columns=["pb", "count"])
    s = df["powerball"].dropna().astype(int).value_counts().sort_index()
    out = s.rename_axis("pb").reset_index(name="count")
    out["pb"] = out["pb"].astype("Int64")
    out["count"] = out["count"].astype("Int64")
    return out

def _ruleset_summary_md(predtype: str, rulesets_conf: dict, cfg) -> str:
    """
    Build a short markdown description of which rules are active for a given predictor.
    Notes:
      - In v1, implemented effects are: recency weighting, avoid_last_draw, avoid_recent_draws, PB predicted separately.
      - Thresholds/hot-pairs are shown in analysis; threshold effects are mild/illustrative (not hard filters).
    """
    if predtype == "ML":
        return (
            "**Predictor:** ML baseline\n\n"
            "- **Model:** Logistic regression baseline on per-number features (age since seen, rolling frequency).\n"
            "- **Main numbers (1–40):** sampled without replacement from model probabilities.\n"
            "- **Powerball (1–10):** predicted **separately** with recency weighting.\n"
            "- **Exclusions applied:** no historical exact duplicates; no clash with your purchased lines for the date.\n"
            "- **How to read tables:**\n"
            "  - *Tickets* = predicted lines (n1..n6 ascending) + powerball.\n"
            "  - *Top 5 numbers* = most frequently suggested main numbers across these tickets (not probabilities).\n"
            "  - *Powerball distribution* = counts of PB suggestions across tickets.\n"
        )

    spec = (rulesets_conf or {}).get("rulesets", {}).get(predtype, {})
    if not spec:
        return (
            f"**Predictor:** `{predtype}` (ruleset not found in config)\n\n"
            "- Uses default recency weighting; PB predicted separately.\n"
            "- Exclusions: no historical exact duplicates; no clash with purchased lines for the date.\n"
        )

    bullets = []
    bullets.append(f"**Predictor:** `{predtype}`")

    # Recency weighting
    if bool(spec.get("recency_weighting", False)):
        bullets.append(f"- **Recency weighting (main):** half-life ≈ {cfg.recency_half_life_draws} draws.")
    else:
        bullets.append("- **Recency weighting (main):** off (uniform).")

    # Avoid rules
    if bool(spec.get("avoid_last_draw", False)):
        bullets.append("- **Avoid numbers from the immediate last draw:** yes.")
    R = int(spec.get("avoid_recent_draws", 0))
    bullets.append(f"- **Avoid numbers from last R draws:** {R}.")

    # Position thresholds (informational in v1; gentle biases only)
    if spec.get("position_thresholds_only") or spec.get("position_thresholds"):
        thr_lines = []
        for i in range(1, 7):
            t1, t2 = cfg.thresholds.get(f"pos{i}", [None, None])
            if t1 is not None and t2 is not None:
                thr_lines.append(f"pos{i}: <{t1}, <{t2}")
        if thr_lines:
            bullets.append("- **Position thresholds (informational):** " + "; ".join(thr_lines) + ".")

    # Hot pairs (planned)
    if "encourage_hot_pairs_top" in spec:
        k = spec.get("encourage_hot_pairs_top")
        bullets.append(f"- **Hot pairs (planned):** prefer top {k} pairs within ~{cfg.hot_pair_window_draws} recent draws (v1 UI; limited effect in predictor).")

    bullets.append("- **Powerball:** predicted **separately** from main numbers (independent 1–10).")
    bullets.append("- **Exclusions applied:** no historical exact duplicates; no clash with your purchased lines for the date.")

    bullets.append("\n**How to read tables:**")
    bullets.append("- *Tickets* = predicted lines (n1..n6 ascending) + powerball.")
    bullets.append("- *Top 5 numbers* = most frequent main numbers across these tickets (counts within this predictor; not probabilities).")
    bullets.append("- *Powerball distribution* = how often each PB value appears across tickets.")

    return "\n".join(bullets) + "\n"

def render_predictions_for_date(cfg: AppConfig, selected_date: str, rulesets_conf: dict):
    """Show all prediction files for selected_date and quick summaries + rule explanations."""
    if not selected_date:
        st.info("Enter a draw date (MM/DD/YY) in the sidebar to view predictions.")
        return

    date_iso = _date_to_iso(selected_date)
    if not date_iso:
        st.error("Invalid date format. Use MM/DD/YY.")
        return

    files = _list_prediction_files(cfg.predictions_dir, date_iso)
    if not files:
        st.info(f"No predictions found in {cfg.predictions_dir} for {selected_date} ({date_iso}).")
        st.caption("Tip: Click **Generate predictions** or **Refresh predictions view** after generating externally.")
        return

    st.subheader(f"Predictions for {selected_date}  \n`{date_iso}`")
    st.caption(
        "All predictors enforce two exclusions: (1) never output a line that ever appeared in history, "
        "(2) never duplicate any purchased line for this date."
    )

    combined_main = []
    combined_pb = []

    for path in files:
        predtype = _predtype_from_filename(path, date_iso)
        dfp = _load_prediction_csv(path)

        with st.expander(f"📄 {predtype} — {os.path.basename(path)}", expanded=True):
            # Explain this predictor: what it is & what rules it uses
            st.markdown(_ruleset_summary_md(predtype, rulesets_conf, cfg))

            # Tickets table
            st.markdown("**Tickets**")
            st.dataframe(dfp)

            # Summaries for this predictor
            top5 = _top_numbers(dfp, top_k=5)
            pb_dist = _pb_distribution(dfp)

            col1, col2 = st.columns([1, 1])
            with col1:
                st.markdown("**Top 5 numbers (by frequency across these tickets)**")
                st.dataframe(top5)
            with col2:
                st.markdown("**Powerball distribution (across these tickets)**")
                st.dataframe(pb_dist)

        # Accumulate for combined summary
        if not dfp.empty:
            combined_main.append(dfp[[c for c in MAIN_OUT_COLS if c in dfp.columns]].copy())
            if "powerball" in dfp.columns:
                combined_pb.append(dfp[["powerball"]].copy())

    # Combined summary across all predictors for the date
    st.subheader("Combined summary (all predictors)")
    if combined_main:
        all_main = pd.concat(combined_main, ignore_index=True)
        st.markdown("**Top 5 numbers across all predictors**")
        st.dataframe(_top_numbers(all_main, top_k=5))
    if combined_pb:
        all_pb = pd.concat(combined_pb, ignore_index=True)
        st.markdown("**Powerball distribution across all predictors**")
        # `all_pb` has column `powerball`; reuse helper by renaming
        st.dataframe(_pb_distribution(all_pb.rename(columns={"powerball": "powerball"})))

def render_analysis(df: pd.DataFrame, cfg: AppConfig):
    import plotly.express as px
    pn = per_number_freq(df)
    st.subheader("Per-number frequency (1–40)")
    st.plotly_chart(px.bar(pn, x="number", y="count"))
    st.dataframe(pn)

    pb = powerball_freq(df)
    st.subheader("Powerball frequency (1–10)")
    st.plotly_chart(px.bar(pb, x="pb", y="count"))
    st.dataframe(pb)

    st.subheader("Hot pairs (co-occurrence)")
    pairs = hot_pairs(df, top_k=cfg.top_k_pairs)
    st.dataframe(pairs)

    st.subheader("Repeats from previous (position-wise + PB)")
    rep = repeats_from_previous(df)
    st.dataframe(rep)

    st.subheader("Threshold stats (per position)")
    thr = threshold_stats(df, cfg.thresholds)
    st.dataframe(thr)

    st.subheader("PB equals pos1 or pos2")
    st.write(pb_equals_pos1_or_pos2(df))

    st.subheader("Jackpot drop (claimed) trend")
    st.write(pb_drop_trend(df))

    st.subheader("Gap distributions")
    gaps = gap_distributions(df)
    st.dataframe(gaps.describe())

    st.subheader("Longest-missing stats")
    st.write(longest_missing_numbers(df))

    st.subheader("Exact duplicate 6-sets")
    st.write(exact_duplicates(df))

if __name__ == "__main__":
    main()
