"""Input validation: cleans spreadsheet / CSV rows before the agent sees them."""
import re

import pandas as pd

ALIASES = {
    "date": ["date", "txn date", "transaction date", "posted date", "day"],
    "description": ["description", "desc", "merchant", "details", "narration", "particulars",
                    "item", "note", "remarks", "name"],
    "amount": ["amount", "amt", "debit", "value", "price", "cost", "expense", "spent"],
    "category": ["category", "type", "tag"],
}


def normalize_columns(df):
    """Rename common column names (e.g. 'Narration' -> 'description')."""
    lookup = {a: std for std, names in ALIASES.items() for a in names}
    renamed = {}
    for col in df.columns:
        std = lookup.get(str(col).strip().lower())
        if std and std not in renamed.values():
            renamed[col] = std
    return df.rename(columns=renamed)


def parse_dates(series):
    """ISO dates first, then day-first formats such as 25-11-2026."""
    out = pd.to_datetime(series, format="ISO8601", errors="coerce")
    retry = out.isna() & series.notna() & (series.astype(str).str.strip() != "")
    if retry.any():
        out.loc[retry] = pd.to_datetime(series[retry], dayfirst=True, errors="coerce", format="mixed")
    return out


def parse_amounts(series):
    text = series.astype(str).str.replace(r"(?i)rs\.?|inr|₹|,|\s", "", regex=True)
    return pd.to_numeric(text, errors="coerce")


def clean_rows(df, default_date, valid_categories=()):
    """Validate rows. Returns (clean_df, errors).

    Fully empty rows are skipped silently. Row index is preserved so the caller
    can tell which existing rows were edited, added or deleted.
    """
    df = normalize_columns(df.copy())
    missing = [c for c in ("description", "amount") if c not in df.columns]
    if missing:
        return pd.DataFrame(columns=["date", "description", "amount"]), \
            [f"Missing required column(s): {', '.join(missing)}. Expected: date, description, amount."]

    desc = df["description"].fillna("").astype(str).str.strip()
    amt = parse_amounts(df["amount"])
    if "date" in df.columns:
        raw_dates = df["date"]
        dates = parse_dates(raw_dates)
        has_date = raw_dates.notna() & (raw_dates.astype(str).str.strip() != "")
    else:
        dates = pd.Series(pd.NaT, index=df.index)
        has_date = pd.Series(False, index=df.index)

    errors, keep = [], []
    for pos, idx in enumerate(df.index, start=1):
        if desc[idx] == "" and pd.isna(amt[idx]) and not has_date[idx]:
            continue  # blank spreadsheet row
        if desc[idx] == "":
            errors.append(f"Row {pos}: description is empty")
        elif pd.isna(amt[idx]) or amt[idx] <= 0:
            errors.append(f"Row {pos} ({desc[idx]}): amount must be a number above 0")
        elif has_date[idx] and pd.isna(dates[idx]):
            errors.append(f"Row {pos} ({desc[idx]}): date '{df.loc[idx, 'date']}' not recognised")
        else:
            keep.append(idx)

    default = pd.Timestamp(default_date)
    final_dates = dates.where(has_date, default)
    clean = pd.DataFrame({
        "date": final_dates.loc[keep].dt.strftime("%Y-%m-%d"),
        "description": desc.loc[keep],
        "amount": amt.loc[keep].round(2),
    })
    if "category" in df.columns:
        cat = df.loc[keep, "category"]
        clean["category"] = cat.where(cat.isin(valid_categories))  # 'Auto'/blank -> NaN
    return clean, errors
