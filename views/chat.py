import streamlit as st
from finwise.theme import page_header
from finwise.ui import get_agent

agent = get_agent()
page_header("💬", "Ask FinWise", "Ask in plain English; the agent works the answer out from your live data")

QUICK = ["How much on food last month?", "Any unusual transactions?", "Predict next month",
         "Give me budget advice", "What is my biggest expense?"]
chosen = None
for col, q in zip(st.columns(len(QUICK)), QUICK):
    if col.button(q, key=f"quick_{q}", width="stretch"):
        chosen = q

for role, msg in st.session_state["chat"]:
    st.chat_message(role).write(msg)

typed = st.chat_input("Ask FinWise... e.g. add 250 swiggy dinner")
q = typed or chosen
if q:
    st.session_state["chat"].append(("user", q))
    st.session_state["chat"].append(("assistant", agent.ask(q)))
    st.rerun()
