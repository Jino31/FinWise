import pandas as pd
import streamlit as st
from finwise.charts import hbar
from finwise.theme import kpi_cards, page_header
from finwise.ui import get_report

r = get_report()
page_header("🔮", "Forecast", "Where this month will land and what to expect next month")
kpi_cards([("This month (projected)", f"Rs {r['projected_total']:,.0f}", "spent so far + expected rest", "blue"),
           ("Next month (forecast)", f"Rs {r['next_month_total']:,.0f}", f"± Rs {r['next_month_band']:,.0f}", "purple"),
           ("Change", f"Rs {r['next_month_total'] - r['projected_total']:+,.0f}", "next month vs this month",
            "amber")])
st.write("")
a, b = st.columns(2)
with a:
    st.markdown("##### This month, projected by category")
    hbar(r["projection"], "#3B82F6")
with b:
    st.markdown("##### Next month, forecast by category")
    hbar(r["next_month"], "#8B5CF6")

cmp = pd.DataFrame({"This month (projected)": r["projection"], "Next month (forecast)": r["next_month"]}).fillna(0)
cmp["Change"] = cmp["Next month (forecast)"] - cmp["This month (projected)"]
with st.expander("Category comparison table"):
    st.dataframe(cmp.round(0).sort_values("Next month (forecast)", ascending=False), width="stretch")
st.caption("One-off anomalies are excluded before forecasting so they do not distort the trend.")
