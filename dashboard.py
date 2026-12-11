import sqlite3
import pandas as pd
import streamlit as st
import plotly.express as px
from etl_pipeline import run_etl_pipeline, DB_NAME

st.set_page_config(page_title="Automated Revenue & Attribution Engine", layout="wide")

st.title("📊 Automated E-Commerce Revenue & Profit Attribution Engine")
st.caption("Live Python + SQL Pipeline Demo • Automated Deduplication, Fee Leakage Detection & True ROAS")

# Sidebar controls for live client demo
with st.sidebar:
    st.header("⚙️ Pipeline Controls")
    if st.button("🔄 Trigger Automated ETL Sync", use_container_width=True):
        stats = run_etl_pipeline()
        st.success(
            f"Synced {stats['clean_rows']} orders! Caught & removed {stats['duplicates_caught']} duplicate records."
        )
    st.markdown("---")
    st.markdown("**What this replaces:**\n- Manual Monday CSV exports\n- Broken VLOOKUP spreadsheets\n- Hidden refund & fee losses")

# Ensure DB exists on first launch
try:
    conn = sqlite3.connect(DB_NAME)
    channel_df = pd.read_sql("SELECT * FROM vw_channel_performance;", conn)
    orders_df = pd.read_sql("SELECT * FROM fact_orders;", conn)
    conn.close()
except Exception:
    run_etl_pipeline()
    conn = sqlite3.connect(DB_NAME)
    channel_df = pd.read_sql("SELECT * FROM vw_channel_performance;", conn)
    orders_df = pd.read_sql("SELECT * FROM fact_orders;", conn)
    conn.close()

# Top KPI Cards
total_gross = orders_df["gross_amount"].sum()
total_net = orders_df["net_revenue"].sum()
total_profit = orders_df["net_profit"].sum()
leakage = total_gross - total_net

col1, col2, col3, col4 = st.columns(4)
col1.metric("Gross Reported Sales", f"${total_gross:,.2f}")
col2.metric("True Net Revenue", f"${total_net:,.2f}", delta=f"-${leakage:,.2f} refunds/fees", delta_color="inverse")
col3.metric("True Net Profit (After Ad Spend)", f"${total_profit:,.2f}")
col4.metric("Orders Audited", f"{len(orders_df):,}")

st.markdown("---")

# Charts Row
c1, c2 = st.columns(2)

with c1:
    st.subheader("True Net Profit by Marketing Channel")
    fig_profit = px.bar(
        channel_df,
        x="channel",
        y="true_net_profit",
        color="true_roas",
        text_auto="$.2s",
        color_continuous_scale="Tealgrn",
        labels={"channel": "Channel", "true_net_profit": "Net Profit ($)", "true_roas": "True ROAS"}
    )
    st.plotly_chart(fig_profit, use_container_width=True)

with c2:
    st.subheader("Daily Net Revenue Trend")
    daily_df = orders_df.groupby("order_date", as_index=False)["net_revenue"].sum()
    fig_trend = px.line(
        daily_df,
        x="order_date",
        y="net_revenue",
        markers=True,
        labels={"order_date": "Date", "net_revenue": "Net Revenue ($)"}
    )
    st.plotly_chart(fig_trend, use_container_width=True)

# SQL Output Table
st.subheader("SQL Warehouse View: Channel Attribution & Refund Leakage")
st.dataframe(channel_df, use_container_width=True)