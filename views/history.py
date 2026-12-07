import pandas as pd
import streamlit as st
from finwise.theme import page_header
from finwise.ui import get_agent

agent = get_agent()
page_header("🕘", "History", "Every transaction, agent action and piece of advice, in one place")
t1, t2, t3, t4 = st.tabs(["Transactions", "Agent activity", "Advice history", "Chat history"])

with t1:
    tx = agent.transactions.copy()
    tx["date"] = pd.to_datetime(tx["date"])
    c1, c2, c3 = st.columns(3)
    dr = c1.date_input("Date range", (tx["date"].min().date(), tx["date"].max().date()))
    cats = c2.multiselect("Category", sorted(tx["category"].unique()))
    text = c3.text_input("Search description")
    if isinstance(dr, tuple) and len(dr) == 2:
        tx = tx[(tx["date"].dt.date >= dr[0]) & (tx["date"].dt.date <= dr[1])]
    if cats:
        tx = tx[tx["category"].isin(cats)]
    if text:
        tx = tx[tx["description"].str.contains(text, case=False)]
    m1, m2, m3 = st.columns(3)
    m1.metric("Transactions", len(tx))
    m2.metric("Total spent", f"Rs {tx['amount'].sum():,.0f}")
    m3.metric("Average", f"Rs {tx['amount'].mean() if len(tx) else 0:,.0f}")
    tx = tx.sort_values("date", ascending=False)
    st.dataframe(tx.assign(date=tx["date"].dt.strftime("%Y-%m-%d")), width="stretch")
    st.download_button("⬇️ Download CSV", tx.to_csv(index=False), "finwise_history.csv", "text/csv")

with t2:
    log = pd.DataFrame(agent.memory["activity_log"])
    if log.empty:
        st.info("No activity yet. Add an expense, teach the agent or ask a question.")
    else:
        st.dataframe(log.iloc[::-1], width="stretch")

with t3:
    adv = pd.DataFrame(agent.memory["advice_history"])
    if adv.empty:
        st.info("No advice recorded yet.")
    else:
        st.dataframe(adv.iloc[::-1], width="stretch")

with t4:
    chat = st.session_state.get("chat", [])
    if not chat:
        st.info("No chat in this session yet. Open Ask FinWise.")
    for role, msg in chat:
        st.chat_message(role).write(msg)
