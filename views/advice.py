import streamlit as st
from finwise.charts import hbar
from finwise.theme import callout, kpi_cards, page_header, status_tone
from finwise.ui import get_agent, get_report

agent, adv = get_agent(), get_report()["advice"]
page_header("🎯", "Budget Advice", "Practical cuts the agent recommends to hit your savings goal")
kpi_cards([("Status", adv["status"], "", status_tone(adv["status"])),
           ("Gap vs savings goal", f"Rs {max(adv['gap'], 0):,.0f}", "projected shortfall", "amber"),
           ("Savings if advice followed", f"Rs {adv['projected_savings']:,.0f}", f"goal Rs {agent.savings_goal:,.0f}", "green")])
st.write("")

if adv["recommendations"]:
    left, right = st.columns([3, 2])
    with left:
        st.markdown("##### What to change")
        for r in adv["recommendations"]:
            callout(f"Limit {r['category']} to Rs {r['suggested_limit']:,.0f} (save Rs {r['saving']:,.0f}). {r['reason']}",
                    "amber", badge=r["category"])
    with right:
        st.markdown("##### Potential savings")
        import pandas as pd
        hbar(pd.Series({r["category"]: r["saving"] for r in adv["recommendations"]}), "#10B981", 260)
else:
    st.success("You are on track. No cuts needed.")

with st.expander("✏️ Edit category budgets"):
    cols = st.columns(3)
    for i, cat in enumerate(list(st.session_state["budgets"])):
        st.session_state["budgets"][cat] = cols[i % 3].number_input(
            cat, 0, 500000, int(st.session_state["budgets"][cat]), 100, key=f"b_{cat}")
