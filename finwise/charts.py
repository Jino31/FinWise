"""Altair charts that share the FinWise colour palette."""
import altair as alt
import pandas as pd
import streamlit as st

from .theme import PALETTE


def _cat_scale(categories):
    cats = sorted(categories)
    return alt.Scale(domain=cats, range=[PALETTE[i % len(PALETTE)] for i in range(len(cats))])


def monthly_stacked(matrix):
    if matrix.empty:
        st.info("No data to chart yet.")
        return
    long = matrix.copy()
    long.index = long.index.astype(str)
    long = long.reset_index(names="month").melt("month", var_name="category", value_name="amount")
    chart = (alt.Chart(long).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
             .encode(x=alt.X("month:N", title=None), y=alt.Y("sum(amount):Q", title="Rs"),
                     color=alt.Color("category:N", scale=_cat_scale(long["category"].unique()), legend=alt.Legend(orient="bottom", title=None)),
                     tooltip=["month", "category", alt.Tooltip("amount:Q", format=",.0f")])
             .properties(height=320))
    st.altair_chart(chart, width="stretch")


def donut(series):
    s = series[series > 0]
    if s.empty:
        st.info("No spending recorded yet for this period.")
        return
    df = s.rename_axis("category").reset_index(name="amount")
    chart = (alt.Chart(df).mark_arc(innerRadius=70, outerRadius=130, cornerRadius=4)
             .encode(theta="amount:Q",
                     color=alt.Color("category:N", scale=_cat_scale(df["category"]), legend=alt.Legend(orient="bottom", title=None)),
                     tooltip=["category", alt.Tooltip("amount:Q", format=",.0f")])
             .properties(height=320))
    st.altair_chart(chart, width="stretch")


def hbar(series, color="#10B981", height=320):
    s = series[series > 0]
    if s.empty:
        st.info("Nothing to show yet.")
        return
    df = s.rename_axis("category").reset_index(name="amount")
    chart = (alt.Chart(df).mark_bar(cornerRadiusEnd=6, color=color)
             .encode(x=alt.X("amount:Q", title="Rs"), y=alt.Y("category:N", sort="-x", title=None),
                     tooltip=["category", alt.Tooltip("amount:Q", format=",.0f")])
             .properties(height=height))
    st.altair_chart(chart, width="stretch")
