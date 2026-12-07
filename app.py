"""FinWise entry point and top navigation bar: streamlit run app.py"""
import pandas as pd
import streamlit as st

from finwise.theme import hero, inject_css
from finwise.ui import init_agent

st.set_page_config(page_title="FinWise - AI Personal Finance Agent", page_icon="💰", layout="wide")
inject_css()

# ---------- Sidebar: goals (shared by every page) ----------
with st.sidebar:
    st.markdown("### 🎯 Your goals")
    income = st.number_input("Monthly income (Rs)", 5000, 1000000, 35000, 1000)
    goal = st.number_input("Monthly savings goal (Rs)", 0, 500000, 8000, 500)
    today = st.date_input("Today", pd.Timestamp("2026-12-02"))
    st.divider()
    reset = st.button("↺ Reset agent", help="Discard your added/edited records and reload the original sample data")
    st.caption("Add your own data on the **Add Expense** page: type it in the sheet, import a CSV or scan a screenshot.")
    st.caption("🎨 Theme: open the **⋮** menu (top right) and pick Light, Dark or System under *Theme*.")

init_agent(income, goal, today, None, reset)

# ---------- Top navigation bar: one page per function ----------
pages = [
    st.Page("views/dashboard.py", title="Dashboard", icon="📊", default=True),
    st.Page("views/add_expense.py", title="Add Expense", icon="➕"),
    st.Page("views/anomalies.py", title="Unusual Spending", icon="🚨"),
    st.Page("views/forecast.py", title="Forecast", icon="🔮"),
    st.Page("views/advice.py", title="Budget Advice", icon="🎯"),
    st.Page("views/chat.py", title="Ask FinWise", icon="💬"),
    st.Page("views/history.py", title="History", icon="🕘"),
]
page = st.navigation(pages, position="top")

hero("💰 FinWise", "AI personal finance agent: tracks spending, spots unusual charges, forecasts next month and coaches your budget.")
page.run()
