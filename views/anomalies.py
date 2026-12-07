import streamlit as st
from finwise.theme import is_dark, kpi_cards, page_header
from finwise.ui import get_report

page_header("🚨", "Unusual Spending", "Outliers and duplicate charges found by the agent")
an = get_report()["anomalies"]
if an.empty:
    st.success("No unusual transactions found. Nice and steady!")
else:
    high = int((an["severity"] == "High").sum())
    kpi_cards([("Flagged transactions", len(an), "needs a look", "amber"),
               ("High severity", high, "very far from normal", "red"),
               ("Medium severity", len(an) - high, "worth checking", "amber"),
               ("Money involved", f"Rs {an['amount'].sum():,.0f}", "across flagged items", "purple")])
    st.write("")
    dark = is_dark()
    tone = {"High": "background-color: rgba(239,68,68,.25); color:" + ("#FCA5A5" if dark else "#991B1B"),
            "Medium": "background-color: rgba(245,158,11,.22); color:" + ("#FCD34D" if dark else "#92400E")}
    show = an[["date", "description", "amount", "category", "severity", "reason"]]
    st.dataframe(show.style.map(lambda v: tone.get(v, ""), subset=["severity"]).format({"amount": "{:,.0f}"}),
                 width="stretch", hide_index=True)
st.caption("Method: robust z-score (median / MAD) per category, plus duplicate-charge detection.")
