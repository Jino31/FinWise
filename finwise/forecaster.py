"""Prediction module: projects the current month and forecasts the next month."""
import calendar
import numpy as np
import pandas as pd

# Categories paid once or in lumps: projecting by daily run-rate would be wrong.
LUMPY = {"Rent", "Utilities", "EMI", "Subscriptions", "Education"}


def monthly_matrix(df):
    """Rows = month, columns = category, values = total spent."""
    if df.empty:
        return pd.DataFrame()
    d = df.copy()
    d["month"] = pd.to_datetime(d["date"]).dt.to_period("M")
    return d.pivot_table(index="month", columns="category", values="amount",
                         aggfunc="sum", fill_value=0.0).sort_index()


def _complete_months(mat, today):
    if mat.empty:
        return mat
    return mat[mat.index < pd.Period(today, "M")]


def forecast_next_month(df, today):
    """Trend + recent-average blend per category (linear regression via numpy).

    Returns (per_category Series, total, +/- band of one standard deviation).
    """
    mat = _complete_months(monthly_matrix(df), today)
    if mat.empty:
        return pd.Series(dtype=float), 0.0, 0.0
    est, var = {}, 0.0
    for cat in mat.columns:
        y = mat[cat].to_numpy(dtype=float)
        recent = y[-3:].mean()
        if len(y) >= 3:
            x = np.arange(len(y))
            slope, intercept = np.polyfit(x, y, 1)
            trend = intercept + slope * len(y)
            pred = 0.5 * trend + 0.5 * recent
            resid = y - (intercept + slope * x)
            var += float(resid.var())
        else:
            pred = recent
            var += float(y.var())
        est[cat] = max(float(pred), 0.0)
    s = pd.Series(est).sort_values(ascending=False)
    return s, float(s.sum()), float(np.sqrt(var))


def project_current_month(df, today):
    """Projected month-end spend per category using spend-so-far + expected remainder."""
    today = pd.Timestamp(today)
    dim = calendar.monthrange(today.year, today.month)[1]
    elapsed, remaining = today.day, dim - today.day
    d = df.copy()
    d["date"] = pd.to_datetime(d["date"])
    this = d[(d["date"].dt.year == today.year) & (d["date"].dt.month == today.month)]
    spent = this.groupby("category")["amount"].sum()

    hist_mat = _complete_months(monthly_matrix(df), today)
    hist_avg = hist_mat.median() if not hist_mat.empty else pd.Series(dtype=float)

    w = elapsed / dim  # trust the current month more as it progresses
    out = {}
    for cat in sorted(set(spent.index) | set(hist_avg.index)):
        s, h = float(spent.get(cat, 0.0)), float(hist_avg.get(cat, 0.0))
        if cat in LUMPY:
            out[cat] = max(s, h)
        else:
            cur_rate = s / elapsed
            rate = w * cur_rate + (1 - w) * (h / dim)
            out[cat] = s + rate * remaining
    proj = pd.Series(out, dtype=float).sort_values(ascending=False)
    return proj, spent, float(proj.sum())
