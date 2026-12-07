"""Shared Streamlit helpers used by app.py and every page in views/."""
import pandas as pd
import streamlit as st

from .advisor import default_budgets
from .agent import FinWiseAgent
from .data_gen import generate_sample_data

MEMORY_PATH = "agent_memory.json"


def init_agent(income, goal, today, upload=None, reset=False):
    """Create the agent once per data source and keep it in session state."""
    key = upload.name if upload is not None else "sample"
    if reset or st.session_state.get("source_key") != key:
        agent = FinWiseAgent(income=income, savings_goal=goal, today=str(today),
                             memory_path=MEMORY_PATH)
        data = pd.read_csv(upload) if upload is not None else generate_sample_data(end_date=str(today))
        agent.source_key = key
        agent.perceive(data)
        if reset:  # "Reset agent" = back to the original data
            agent.memory["snapshot"] = None
            agent.log_event("reset", f"Agent reset to original data ({key})")
        agent.restore_saved()
        st.session_state.update(agent=agent, source_key=key, chat=[],
                                budgets=default_budgets(income, goal))
    agent = st.session_state["agent"]
    agent.income, agent.savings_goal = float(income), float(goal)
    agent.today = pd.Timestamp(today)
    agent.budgets = st.session_state["budgets"]
    return agent


def get_agent():
    return st.session_state["agent"]


def get_report():
    """Run one full agent cycle (detect, predict, decide, act) on current data."""
    return get_agent().run_cycle()
