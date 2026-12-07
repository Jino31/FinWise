"""Detection module: finds unusual spending using robust statistics."""
import numpy as np
import pandas as pd


def detect_anomalies(df, z_thresh=3.5, min_samples=6):
    """Flag transactions that are unusually large for their category.

    Method: robust z-score  z = (x - median) / (1.4826 * MAD).
    Median/MAD are used instead of mean/std so that the outliers themselves
    do not distort the baseline. A minimum scale of 10% of the median avoids
    false alarms in near-constant categories such as Rent.
    Also flags duplicate charges (same date, description and amount).
    """
    cols = list(df.columns) + ["txn_id", "z_score", "reason", "severity"]
    if df.empty:
        return pd.DataFrame(columns=cols)

    flagged = []
    for cat, g in df.groupby("category"):
        if len(g) < min_samples:
            continue
        amt = g["amount"]
        med = amt.median()
        mad = (amt - med).abs().median()
        scale = max(1.4826 * mad, 0.10 * med, 1.0)
        z = (amt - med) / scale
        for idx in g.index[z > z_thresh]:
            row = df.loc[idx].copy()
            row["txn_id"] = idx
            row["z_score"] = round(float(z[idx]), 2)
            row["reason"] = (f"Rs {row['amount']:,.0f} is {row['amount'] / med:.1f}x the usual "
                             f"{cat} transaction (typical Rs {med:,.0f})")
            row["severity"] = "High" if z[idx] > 2 * z_thresh else "Medium"
            flagged.append(row)

    dup_mask = df.duplicated(["date", "description", "amount"], keep="first")
    for idx in df.index[dup_mask]:
        row = df.loc[idx].copy()
        row["txn_id"] = idx
        row["z_score"] = np.nan
        row["reason"] = "Possible duplicate charge (same date, merchant and amount)"
        row["severity"] = "Medium"
        flagged.append(row)

    if not flagged:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(flagged).sort_values("date", ascending=False).reset_index(drop=True)
