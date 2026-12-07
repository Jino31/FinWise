"""FinWiseAgent: the intelligent agent that ties every module together.

Agent loop (Sense -> Think -> Act), repeated every time new data arrives:
  1. PERCEIVE  - ingest transactions, auto-categorise them (learns from feedback)
  2. DETECT    - find unusual spending / duplicates
  3. PREDICT   - project this month and forecast next month
  4. DECIDE    - choose budget adjustments that reach the savings goal
  5. ACT       - raise alerts, store advice in memory, answer the user
"""
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from .advisor import FLEXIBILITY, advise, default_budgets
from .anomaly import detect_anomalies
from .categorizer import CATEGORIES, Categorizer
from .ingest import clean_rows
from .forecaster import forecast_next_month, monthly_matrix, project_current_month

SYNONYMS = {
    "food": ["Groceries", "Dining"], "eating": ["Dining"], "restaurant": ["Dining"],
    "grocery": ["Groceries"], "groceries": ["Groceries"], "travel": ["Travel", "Transport"],
    "rent": ["Rent"], "shopping": ["Shopping"], "movies": ["Entertainment"],
    "subscription": ["Subscriptions"], "subscriptions": ["Subscriptions"],
    "medical": ["Health"], "health": ["Health"], "bills": ["Utilities"], "emi": ["EMI"],
}


def _fmt(x):
    return f"Rs {x:,.0f}"


class FinWiseAgent:
    def __init__(self, income=35000, savings_goal=8000, today="2026-12-02",
                 memory_path=None, budgets=None):
        self.income = float(income)
        self.savings_goal = float(savings_goal)
        self.today = pd.Timestamp(today)
        self.memory_path = Path(memory_path) if memory_path else None
        self.memory = self._load_memory()
        self._ensure_memory_keys()
        self.categorizer = Categorizer(self.memory.get("learned_categories"))
        self.budgets = budgets or default_budgets(self.income, self.savings_goal)
        self.transactions = pd.DataFrame(columns=["date", "description", "amount", "category", "confidence"])
        self.alerts = []
        self.source_key = "sample"  # which dataset the saved snapshot belongs to

    # ---------------- memory ----------------
    def _load_memory(self):
        if self.memory_path and self.memory_path.exists():
            try:
                return json.loads(self.memory_path.read_text())
            except json.JSONDecodeError:
                pass
        return {}

    def _ensure_memory_keys(self):
        for key, default in (("learned_categories", {}), ("advice_history", []),
                             ("activity_log", []), ("snapshot", None)):
            self.memory.setdefault(key, default)

    def log_event(self, kind, detail):
        """Append an entry to the persistent activity history."""
        self.memory["activity_log"].append(
            {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "type": kind, "detail": detail})
        self.memory["activity_log"] = self.memory["activity_log"][-300:]
        self._save_memory()

    def save_snapshot(self):
        """Persist the full transaction table so adds / edits / deletes survive a restart."""
        self.memory["snapshot"] = {
            "source": self.source_key,
            "rows": self.transactions[["date", "description", "amount", "category"]].to_dict("records")}
        self._save_memory()

    def restore_saved(self):
        """Replace the loaded data with the user's saved table (if it belongs to this source)."""
        snap = self.memory.get("snapshot")
        if snap and snap.get("source") == self.source_key and snap.get("rows"):
            self.transactions = self.transactions.iloc[0:0]
            self.perceive(pd.DataFrame(snap["rows"]))
            return len(snap["rows"])
        return 0

    def _save_memory(self):
        self.memory["learned_categories"] = self.categorizer.learned
        if self.memory_path:
            self.memory_path.write_text(json.dumps(self.memory, indent=2))

    # ---------------- 1. perceive ----------------
    def perceive(self, df):
        """Ingest raw transactions (date, description, amount[, category]) and categorise them."""
        cols = ["date", "description", "amount"] + (["category"] if "category" in df.columns else [])
        new = df[cols].copy()
        new["amount"] = pd.to_numeric(new["amount"], errors="coerce")
        new = new.dropna(subset=["amount"])
        new = new[new["amount"] > 0]
        preds = new["description"].apply(self.categorizer.predict)
        cats, confs = [p[0] for p in preds], [p[1] for p in preds]
        if "category" in new.columns:  # user-supplied labels win
            given = new["category"].where(new["category"].isin(CATEGORIES))
            cats = [g if pd.notna(g) else c for g, c in zip(given, cats)]
            confs = [0.99 if pd.notna(g) else cf for g, cf in zip(given, confs)]
        new["category"], new["confidence"] = cats, confs
        new["date"] = pd.to_datetime(new["date"]).dt.strftime("%Y-%m-%d")
        new = new[["date", "description", "amount", "category", "confidence"]]
        self.transactions = pd.concat([self.transactions, new], ignore_index=True)
        self.transactions = self.transactions.sort_values("date", kind="stable").reset_index(drop=True)
        return len(new)

    @staticmethod
    def _key(df):
        return set(zip(df["date"], df["description"].str.lower().str.strip(), df["amount"].astype(float).round(2)))

    def add_expenses(self, df, skip_duplicates=True, source="spreadsheet"):
        """Validate and add many expenses (spreadsheet entry or CSV import).

        Returns a dict: added, skipped_duplicates, errors, alerts, new_rows.
        """
        clean, errors = clean_rows(df, self.today, CATEGORIES)
        skipped = 0
        if skip_duplicates and not clean.empty and not self.transactions.empty:
            existing = self._key(self.transactions)
            dup = [k in existing for k in self._key_list(clean)]
            skipped = int(sum(dup))
            clean = clean[[not d for d in dup]]
        result = {"added": 0, "skipped_duplicates": skipped, "errors": errors, "alerts": [],
                  "new_rows": pd.DataFrame()}
        if clean.empty:
            return result
        self.perceive(clean)
        new_keys = set(self._key_list(clean))
        an = self.anomalies()
        for _, r in an.iterrows():
            if (r["date"], r["description"].lower().strip(), round(float(r["amount"]), 2)) in new_keys:
                result["alerts"].append(f"{r['description']} (Rs {r['amount']:,.0f}): {r['reason']}")
        rows = self.transactions[[k in new_keys for k in self._key_list(self.transactions)]]
        result.update(added=len(clean), new_rows=rows)
        if len(clean) == 1:
            r = rows.iloc[-1]
            detail = f"Added Rs {r['amount']:,.0f} '{r['description']}' -> {r['category']}"
            detail += f" | ALERT: {result['alerts'][0]}" if result["alerts"] else ""
        else:
            detail = (f"{source}: added {len(clean)} expenses (Rs {clean['amount'].sum():,.0f})"
                      f", {skipped} duplicates skipped, {len(result['alerts'])} flagged unusual")
        self.log_event("expense" if len(clean) == 1 else "import", detail)
        self.save_snapshot()
        return result

    @staticmethod
    def _key_list(df):
        return list(zip(df["date"], df["description"].str.lower().str.strip(), df["amount"].astype(float).round(2)))

    def add_expense(self, description, amount, date=None):
        """Add a single expense. Returns (category, alert or None)."""
        date = date or self.today.strftime("%Y-%m-%d")
        res = self.add_expenses(pd.DataFrame([{"date": date, "description": description, "amount": amount}]),
                                skip_duplicates=False, source="chat")
        if not res["added"]:
            raise ValueError("; ".join(res["errors"]) or "Nothing was added")
        reason = res["alerts"][0].split(": ", 1)[-1] if res["alerts"] else None
        return res["new_rows"].iloc[-1]["category"], reason

    def replace_transactions(self, edited):
        """Apply edits made in the spreadsheet editor: changed, added and deleted rows.

        Changing a row's category teaches the agent (it will use that label next time).
        """
        old = self.transactions
        clean, errors = clean_rows(edited, self.today, CATEGORIES)
        if errors:  # never save a half-valid table: report problems and change nothing
            return {"applied": False, "edited": 0, "added": 0, "deleted": 0, "learned": 0, "errors": errors}
        rows, edits, learned = [], 0, 0
        for idx, r in clean.iterrows():
            cat, conf = r.get("category"), 0.99
            if idx in old.index:
                prev = old.loc[idx]
                if pd.notna(cat) and cat != prev["category"]:
                    self.categorizer.learn(r["description"], cat)
                    learned += 1
                elif r["description"] != prev["description"]:
                    cat, conf = self.categorizer.predict(r["description"])
                else:
                    cat, conf = prev["category"], prev["confidence"]
                if (r["date"], r["description"], float(r["amount"]), cat) != \
                        (prev["date"], prev["description"], float(prev["amount"]), prev["category"]):
                    edits += 1
            elif pd.isna(cat):
                cat, conf = self.categorizer.predict(r["description"])
            rows.append({"date": r["date"], "description": r["description"], "amount": float(r["amount"]),
                         "category": cat, "confidence": conf})
        added = len([i for i in clean.index if i not in old.index])
        deleted = len(old) - (len(clean) - added)
        new_df = pd.DataFrame(rows, columns=["date", "description", "amount", "category", "confidence"])
        self.transactions = new_df.sort_values("date", kind="stable").reset_index(drop=True)
        summary = {"applied": True, "edited": edits, "added": added, "deleted": max(deleted, 0), "learned": learned, "errors": errors}
        if edits or added or deleted:
            self.log_event("edit", f"Table edited: {edits} changed, {added} added, {max(deleted, 0)} deleted"
                           + (f", {learned} category corrections learned" if learned else ""))
            self.save_snapshot()
        return summary

    def correct_category(self, description, category):
        """User feedback: the agent learns and re-labels matching transactions."""
        if category not in CATEGORIES:
            raise ValueError(f"Unknown category: {category}")
        self.categorizer.learn(description, category)
        mask = self.transactions["description"].str.lower().str.strip() == description.lower().strip()
        self.transactions.loc[mask, "category"] = category
        self.transactions.loc[mask, "confidence"] = 0.99
        self.log_event("learning", f"'{description}' re-labelled as {category} ({int(mask.sum())} transactions)")
        self.save_snapshot()
        return int(mask.sum())

    # ---------------- 2-4. analyse ----------------
    def anomalies(self):
        return detect_anomalies(self.transactions)

    def clean_transactions(self):
        """Drop one-off anomalies / duplicates so they do not distort predictions."""
        an = self.anomalies()
        if an.empty:
            return self.transactions
        return self.transactions.drop(index=an["txn_id"].astype(int).unique())

    def projection(self):
        return project_current_month(self.clean_transactions(), self.today)

    def forecast(self):
        return forecast_next_month(self.clean_transactions(), self.today)

    def advice(self):
        proj, _, _ = self.projection()
        return advise(proj, self.income, self.savings_goal, self.budgets)

    def month_spending(self, month_offset=0):
        p = self.today.to_period("M") - (-month_offset)
        mat = monthly_matrix(self.transactions)
        if mat.empty or p not in mat.index:
            return pd.Series(dtype=float)
        return mat.loc[p][mat.loc[p] > 0].sort_values(ascending=False)

    # ---------------- 5. act ----------------
    def run_cycle(self):
        """Full agent cycle. Returns a report dict and stores advice in memory."""
        an = self.anomalies()
        proj, spent, proj_total = self.projection()
        nxt, nxt_total, band = self.forecast()
        adv = self.advice()
        self.alerts = []
        for _, r in an.head(5).iterrows():
            self.alerts.append(f"[{r['severity']}] {r['date']} {r['description']}: {r['reason']}")
        for cat, p in proj.items():
            b = self.budgets.get(cat)
            if b and p > b and cat in FLEXIBILITY:  # fixed bills are not "overspending"
                self.alerts.append(f"[Budget] {cat} projected {_fmt(p)} vs budget {_fmt(b)}")
        if adv["status"] != "On track":
            self.alerts.append(f"[Goal] {adv['status']}: projected gap of {_fmt(adv['gap'])} "
                               f"against your savings goal")
        entry = {"date": self.today.strftime("%Y-%m-%d"), "status": adv["status"],
                 "gap": round(adv["gap"]), "top_cut": adv["recommendations"][0]["category"]
                 if adv["recommendations"] else None}
        hist = self.memory["advice_history"]
        if not hist or hist[-1] != entry:  # avoid duplicate rows on every refresh
            hist.append(entry)
            self._save_memory()
        return {"anomalies": an, "projection": proj, "spent_so_far": spent,
                "projected_total": proj_total, "next_month": nxt,
                "next_month_total": nxt_total, "next_month_band": band, "advice": adv,
                "alerts": self.alerts}

    # ---------------- chat interface ----------------
    def _categories_in(self, q):
        found = [c for c in CATEGORIES if c.lower() in q]
        for word, cats in SYNONYMS.items():
            if re.search(rf"\b{word}\b", q):
                found += cats
        return list(dict.fromkeys(found))

    def ask(self, question):
        q = question.lower().strip()
        if not q.startswith("add"):  # expense additions are logged by add_expense
            self.log_event("chat", question.strip())

        m = re.match(r"add\s+(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)\s+(?:for\s+|on\s+)?(.+)", q)
        if m:
            amt, desc = float(m.group(1)), m.group(2).strip().title()
            try:
                cat, alert = self.add_expense(desc, amt)
            except ValueError as err:
                return f"I could not add that expense: {err}"
            msg = f"Added {_fmt(amt)} for '{desc}' under {cat}."
            return msg + (f" Warning: {alert}." if alert else "")

        if re.search(r"unusual|anomal|suspicious|strange|duplicate|fraud", q):
            an = self.anomalies()
            if an.empty:
                return "I found no unusual transactions."
            lines = [f"- {r['date']} {r['description']}: {r['reason']}" for _, r in an.head(6).iterrows()]
            return "Unusual transactions I found:\n" + "\n".join(lines)

        if re.search(r"next month|predict|forecast|expect", q):
            s, total, band = self.forecast()
            if s.empty:
                return "I need at least one full month of data to forecast."
            top = ", ".join(f"{c} {_fmt(v)}" for c, v in s.head(3).items())
            return (f"I expect about {_fmt(total)} next month (+/- {_fmt(band)}). "
                    f"Biggest categories: {top}.")

        if re.search(r"advice|suggest|save|saving|cut|reduce|budget|goal|afford", q):
            a = self.advice()
            head = (f"Status: {a['status']}. Projected spend {_fmt(a['projected_total'])} vs "
                    f"{_fmt(a['available'])} available after your {_fmt(self.savings_goal)} savings goal.")
            if not a["recommendations"]:
                return head + " No cuts needed."
            lines = [f"- Limit {r['category']} to {_fmt(r['suggested_limit'])} "
                     f"(save {_fmt(r['saving'])}): {r['reason']}" for r in a["recommendations"][:4]]
            return head + "\n" + "\n".join(lines)

        if re.search(r"biggest|largest|top|most", q):
            s = self.month_spending(-1 if "last month" in q else 0)
            if s.empty:
                return "No spending recorded for that month yet."
            return f"Your biggest category is {s.index[0]} at {_fmt(s.iloc[0])}."

        cats = self._categories_in(q)
        if cats or re.search(r"how much|spend|spent", q):
            offset = -1 if "last month" in q else 0
            s = self.month_spending(offset)
            label = "last month" if offset else "this month"
            if cats:
                total = float(s.reindex(cats).fillna(0).sum())
                return f"You spent {_fmt(total)} on {', '.join(cats)} {label}."
            return f"Total spending {label}: {_fmt(float(s.sum()))}."

        return ("I can help with: spending by category ('how much on food this month?'), "
                "unusual transactions, next-month forecast, budget advice, or adding an "
                "expense ('add 250 swiggy dinner').")
