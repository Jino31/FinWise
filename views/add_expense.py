import pandas as pd
import streamlit as st
from finwise.categorizer import CATEGORIES
from finwise.ingest import clean_rows
from finwise.scanner import OCRUnavailable, scan_images
from finwise.theme import callout, page_header
from finwise.ui import get_agent

agent = get_agent()
S = st.session_state
AUTO = "Auto-detect"
for key in ("v_entry", "v_csv", "v_edit", "v_scan", "scan_id"):
    S.setdefault(key, 0)  # bumping a counter resets the matching widget

COLUMNS = {
    "date": st.column_config.DateColumn("Date", format="DD MMM YYYY", help="Leave empty to use today's date"),
    "description": st.column_config.TextColumn("Description", help="e.g. Swiggy dinner", width="large"),
    "amount": st.column_config.NumberColumn("Amount (Rs)", min_value=0.0, step=1.0, format="₹%.2f"),
}


def category_col(with_auto):
    options = ([AUTO] if with_auto else []) + CATEGORIES
    return st.column_config.SelectboxColumn("Category", options=options, default=AUTO if with_auto else None,
                                            help="Auto-detect lets the agent choose")


def prepare(df):
    """Sheet -> clean_rows input: ISO date strings (blank stays blank)."""
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return out


def show_errors(errors):
    for e in errors[:6]:
        callout(e, "red")
    if len(errors) > 6:
        callout(f"...and {len(errors) - 6} more problems", "red")


def flash_result(res, noun="expense(s)"):
    msgs = [("green", f"✅ Added {res['added']} {noun}")]
    if res["skipped_duplicates"]:
        msgs.append(("amber", f"{res['skipped_duplicates']} duplicate row(s) skipped (already in your records)"))
    msgs += [("red", f"🚨 Unusual: {a}") for a in res["alerts"][:5]]
    S["flash"] = msgs


@st.dialog("📷 Scan expense screenshots", width="large")
def scan_dialog():
    st.caption("Upload screenshots of a UPI, bank or shopping-app transaction list. FinWise reads them with offline "
               "OCR and builds an editable table. Check the amounts, then download a CSV or add them to your expenses.")
    files = st.file_uploader("Screenshots (PNG / JPG)", type=["png", "jpg", "jpeg", "webp"],
                             accept_multiple_files=True, key=f"scan_up_{S.v_scan}")
    if files:
        for col, f in zip(st.columns(min(len(files), 4)), files):
            col.image(f, width=130)
        if st.button("🔍 Scan screenshot(s)", type="primary", key="run_scan"):
            try:
                with st.spinner("Reading screenshots... (the first scan loads the OCR model, give it a few seconds)"):
                    df, lines, notes = scan_images([f.getvalue() for f in files], agent.today)
                df["category"] = [agent.categorizer.predict(d)[0] for d in df["description"]]
                S["scan"] = {"df": df, "lines": lines, "notes": notes}
                S.scan_id += 1
            except OCRUnavailable as exc:
                S.pop("scan", None)
                callout(str(exc), "red")
            except Exception as exc:  # corrupt image, etc.
                S.pop("scan", None)
                callout(f"Could not read these images: {exc}", "red")
    res = S.get("scan")
    if not res:
        return
    df = res["df"]
    for note in res["notes"]:
        callout(note, "amber")
    if df.empty:
        callout("No expenses were recognised. Try a clearer, full-width screenshot of the transaction list.", "red")
    else:
        callout(f"Found {len(df)} expense(s) totalling Rs {df['amount'].sum():,.2f}. Edit anything that looks wrong.", "green")
        grid_in = df.assign(date=pd.to_datetime(df["date"]))
        grid = st.data_editor(grid_in, key=f"scan_grid_{S.scan_id}", num_rows="dynamic", hide_index=True,
                              width="stretch", column_config={**COLUMNS, "category": category_col(False)})
        csv = prepare(grid).to_csv(index=False)
        c1, c2 = st.columns(2)
        c1.download_button("⬇️ Download as CSV", csv, "scanned_expenses.csv", "text/csv", on_click="ignore",
                           width="stretch")
        if c2.button("📥 Add to my expenses", type="primary", width="stretch", key="add_scan"):
            data = prepare(grid)
            _, errs = clean_rows(data, agent.today, CATEGORIES)
            if errs:
                show_errors(errs)
            else:
                out = agent.add_expenses(data, skip_duplicates=True, source="screenshot scan")
                flash_result(out, "expense(s) from screenshot")
                S.pop("scan", None)
                S.v_scan += 1
                st.rerun()
    with st.expander("What the scanner read (raw text)"):
        st.code("\n".join(res["lines"]) or "(nothing)")


left, right = st.columns([5, 1])
with left:
    page_header("➕", "Add & Manage Expenses", "Type into the sheet, import a CSV, scan a screenshot or edit your records")
if right.button("📷 Scan", type="primary", key="open_scan", width="stretch",
                help="Convert expense screenshots into a table / CSV"):
    scan_dialog()

# messages that must survive the rerun after a save
for tone, text in S.pop("flash", []):
    callout(text, tone)

t_enter, t_csv, t_edit, t_teach = st.tabs(["✍️ Spreadsheet entry", "📁 Import CSV", "✏️ Edit records", "🧠 Teach the agent"])

# ------------------------------------------------------------------ 1. type into a sheet
with t_enter:
    st.caption("Fill in rows like a spreadsheet. Use the **+** at the bottom for more rows. "
               "Leave **Date** empty for today and **Category** on Auto-detect to let the agent decide.")
    blank = pd.DataFrame({"date": pd.to_datetime(pd.Series([None] * 6)),
                          "description": pd.Series([""] * 6, dtype="object"),
                          "amount": pd.Series([None] * 6, dtype="float64"),
                          "category": [AUTO] * 6})
    sheet = st.data_editor(blank, key=f"entry_{S.v_entry}", num_rows="dynamic", hide_index=True, width="stretch",
                           column_config={**COLUMNS, "category": category_col(True)})
    c1, c2, _ = st.columns([1.4, 1, 4])
    if c1.button("💾 Add to my expenses", type="primary", key="save_entry"):
        data = prepare(sheet)
        clean, errors = clean_rows(data, agent.today, CATEGORIES)
        if errors:
            show_errors(errors)
        elif clean.empty:
            callout("The sheet is empty. Type at least one description and amount.", "amber")
        else:
            res = agent.add_expenses(data, skip_duplicates=False, source="spreadsheet entry")
            flash_result(res)
            S.v_entry += 1
            st.rerun()
    if c2.button("Clear sheet", key="clear_entry"):
        S.v_entry += 1
        st.rerun()

# ------------------------------------------------------------------ 2. CSV import
with t_csv:
    st.caption("Upload a CSV with the columns **date, description, amount** (category optional). "
               "Common names such as *Narration*, *Debit* or *Merchant* are recognised. "
               "You can edit the preview before importing.")
    template = pd.DataFrame({"date": ["2026-12-01"], "description": ["Swiggy dinner"], "amount": [350], "category": [""]})
    st.download_button("⬇️ Download CSV template", template.to_csv(index=False), "expense_template.csv", "text/csv")
    up = st.file_uploader("Choose a CSV file", type="csv", key=f"csv_{S.v_csv}")
    if up is not None:
        try:
            raw = pd.read_csv(up)
        except Exception as exc:  # unreadable / empty file
            raw = None
            callout(f"Could not read this file: {exc}", "red")
        if raw is not None:
            clean, errors = clean_rows(raw, agent.today, CATEGORIES)
            if errors:
                show_errors(errors)
            if clean.empty:
                callout("No valid rows found in this file.", "red")
            else:
                callout(f"Found {len(clean)} valid row(s)" + (f" and {len(errors)} problem row(s) that will be skipped"
                                                             if errors else "") + ". Edit below if needed.", "blue")
                prev = clean.copy()
                prev["date"] = pd.to_datetime(prev["date"])
                prev["category"] = prev["category"].fillna(AUTO) if "category" in prev else AUTO
                prev = prev[["date", "description", "amount", "category"]].reset_index(drop=True)
                grid = st.data_editor(prev, key=f"csvprev_{S.v_csv}_{up.name}_{up.size}", num_rows="dynamic",
                                      hide_index=True, width="stretch",
                                      column_config={**COLUMNS, "category": category_col(True)})
                skip = st.checkbox("Skip rows that are already in my records", value=True)
                if st.button("📥 Import into FinWise", type="primary", key="import_csv"):
                    data = prepare(grid)
                    _, errs = clean_rows(data, agent.today, CATEGORIES)
                    if errs:
                        show_errors(errs)
                    else:
                        res = agent.add_expenses(data, skip_duplicates=skip, source=f"CSV {up.name}")
                        flash_result(res, "expense(s) from CSV")
                        S.v_csv += 1
                        st.rerun()

# ------------------------------------------------------------------ 3. edit existing records
with t_edit:
    st.caption("Change any cell, add rows at the bottom, or select rows and press **Delete**. "
               "Changing a category teaches the agent. Nothing is saved until you press **Save changes**.")
    tx = agent.transactions[["date", "description", "amount", "category"]].copy()
    tx["date"] = pd.to_datetime(tx["date"])
    view = tx.sort_values("date", ascending=False)
    order = list(view.index)               # position in the grid -> real record id
    view = view.reset_index(drop=True)     # plain 0..n-1 index so users never see or type ids
    edited = st.data_editor(view, key=f"edit_{S.v_edit}", num_rows="dynamic", hide_index=True, width="stretch",
                            height=420, column_config={**COLUMNS, "category": category_col(False)})
    b1, b2, b3, _ = st.columns([1.3, 1, 1.4, 3])
    if b1.button("💾 Save changes", type="primary", key="save_edit"):
        base = max(order, default=-1) + 1  # rows added in the grid get brand-new ids
        edited.index = [order[i] if i < len(order) else base + i - len(order) for i in edited.index]
        res = agent.replace_transactions(prepare(edited))
        if not res["applied"]:
            show_errors(res["errors"])
        else:
            parts = [f"{res['edited']} edited", f"{res['added']} added", f"{res['deleted']} deleted"]
            note = ", ".join(parts) + (f"; learned {res['learned']} new category rule(s)" if res["learned"] else "")
            S["flash"] = [("green", "✅ Saved: " + note) if (res["edited"] or res["added"] or res["deleted"])
                          else ("blue", "No changes to save.")]
            S.v_edit += 1
            st.rerun()
    if b2.button("Discard", key="discard_edit"):
        S.v_edit += 1
        st.rerun()
    b3.download_button("⬇️ Export records", tx.assign(date=tx["date"].dt.strftime("%Y-%m-%d")).to_csv(index=False),
                       "finwise_records.csv", "text/csv")

# ------------------------------------------------------------------ 4. teach
with t_teach:
    st.caption("Wrong category? Correct it once and the agent remembers it for good.")
    c1, c2 = st.columns(2)
    description = c1.selectbox("Transaction description", sorted(agent.transactions["description"].unique()))
    category = c2.selectbox("Correct category", CATEGORIES)
    if st.button("🧠 Teach", key="teach"):
        n = agent.correct_category(description, category)
        st.success(f"Updated {n} transactions and saved to memory.")
