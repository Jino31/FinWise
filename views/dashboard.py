import streamlit as st
from finwise.charts import donut, monthly_stacked
from finwise.forecaster import monthly_matrix
from finwise.theme import alert_card, kpi_cards, page_header, status_tone
from finwise.ui import get_agent, get_report

agent, report = get_agent(), get_report()
adv = report["advice"]
page_header("📊", "Dashboard", "Your money at a glance, refreshed by the agent on every change")

on_goal = adv["projected_savings"] >= agent.savings_goal
kpi_cards([
    ("Projected spend (this month)", f"Rs {report['projected_total']:,.0f}",
     f"Rs {float(report['spent_so_far'].sum()):,.0f} spent so far", "blue"),
    ("Forecast next month", f"Rs {report['next_month_total']:,.0f}", f"± Rs {report['next_month_band']:,.0f}", "purple"),
    ("Projected savings", f"Rs {adv['projected_savings']:,.0f}", f"goal Rs {agent.savings_goal:,.0f}",
     "green" if on_goal else "red"),
    ("Agent status", adv["status"], f"gap Rs {max(adv['gap'], 0):,.0f}", status_tone(adv["status"])),
])
st.write("")

if report["alerts"]:
    with st.expander(f"🔔 Agent alerts ({len(report['alerts'])})", expanded=True):
        for a in report["alerts"]:
            alert_card(a)

left, right = st.columns([3, 2])
with left:
    st.markdown("##### Monthly spending by category")
    monthly_stacked(monthly_matrix(agent.transactions))
with right:
    st.markdown("##### This month so far")
    donut(report["spent_so_far"])

st.markdown("##### Recent transactions")
st.dataframe(agent.transactions.sort_values("date", ascending=False).head(12)
             [["date", "description", "amount", "category"]], width="stretch", hide_index=True)
