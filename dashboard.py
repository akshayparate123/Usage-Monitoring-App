import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta, timezone
import requests
import sys
import os

# API configuration - point to your Flask app
API_BASE_URL = os.getenv('MONITORING_API_URL', 'http://localhost:5001')

st.set_page_config(page_title="Groq API Monitoring Dashboard", layout="wide")

# --------------------------------------------------------------------------
# 🧠 Utility Functions (API-based)
# --------------------------------------------------------------------------

def load_data(selected_api=None, hours=1):
    """Load data from API instead of direct DB access"""
    try:
        params = {"hours": hours}
        if selected_api and selected_api != "All":
            params["api_key"] = selected_api
            
        response = requests.get(f"{API_BASE_URL}/api/monitoring/usage-data", params=params)
        response.raise_for_status()
        
        data = response.json()
        if data["status"] == "success":
            return pd.DataFrame(data["data"])
        else:
            st.error("Failed to load data from API")
            return pd.DataFrame()
            
    except requests.exceptions.RequestException as e:
        st.error(f"API error: {e}")
        return pd.DataFrame()

def get_available_keys():
    """Get available API keys from API"""
    try:
        response = requests.get(f"{API_BASE_URL}/api/monitoring/available-keys")
        response.raise_for_status()
        
        data = response.json()
        if data["status"] == "success":
            return data["available_keys"]
        return []
        
    except requests.exceptions.RequestException as e:
        st.error(f"API error: {e}")
        return []

def get_summary(selected_api=None, hours=1):
    """Get summary metrics from API"""
    try:
        params = {"hours": hours}
        if selected_api and selected_api != "All":
            params["api_key"] = selected_api
            
        response = requests.get(f"{API_BASE_URL}/api/monitoring/summary", params=params)
        response.raise_for_status()
        
        data = response.json()
        if data["status"] == "success":
            return data["summary"]
        return {}
        
    except requests.exceptions.RequestException as e:
        st.error(f"API error: {e}")
        return {}

def get_timeframe_hours(tf: str) -> int:
    """Convert timeframe to hours for API"""
    return {
        "5m": 1,  # Approximate to 1 hour for very short timeframes
        "15m": 1,
        "30m": 1,
        "1h": 1,
        "2h": 2,
        "7d": 168,  # 7 days * 24 hours
        "30d": 720, # 30 days * 24 hours
    }.get(tf, 1)

# --------------------------------------------------------------------------
# 🎛️ Sidebar Controls
# --------------------------------------------------------------------------

st.sidebar.title("Filters")

# Refresh rate
refresh_sec = st.sidebar.slider("Auto-refresh (seconds)", 10, 120, 30)

# Timeframe filter
time_filter = st.sidebar.selectbox(
    "Select Time Range",
    ["5m", "15m", "30m", "1h", "2h", "7d", "30d"],
    index=3
)

hours = get_timeframe_hours(time_filter)

# Load Available APIs from API
api_keys = get_available_keys()
selected_api = st.sidebar.selectbox("Select API Key / Endpoint", ["All"] + api_keys)
chart_type = st.sidebar.radio("Chart Type", ["Line", "Bar"])

# --------------------------------------------------------------------------
# 📥 Load Data from API
# --------------------------------------------------------------------------

df = load_data(selected_api=selected_api, hours=hours)

if df.empty:
    st.warning("No data found for the selected timeframe or API key.")
    st.stop()

# --------------------------------------------------------------------------
# 🧮 Metrics from API
# --------------------------------------------------------------------------

summary = get_summary(selected_api=selected_api, hours=hours)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Hits", summary.get("total_hits", 0))
col2.metric("Tokens Used", summary.get("total_tokens", 0))
col3.metric("Remaining Requests", summary.get("remaining_requests", 0))
col4.metric("Quota Used %", f"{summary.get('quota_used_percent', 0):.2f}%")

# --------------------------------------------------------------------------
# 📈 Charts
# --------------------------------------------------------------------------

df["ts"] = pd.to_datetime(df["ts"])

tab1, tab2, tab3 = st.tabs(["📊 Requests", "🧠 Tokens", "⚙️ Latency"])

# ---- Requests over Time ----
with tab1:
    if chart_type == "Line":
        fig = px.line(df, x="ts", y=["remaining_requests", "exhausted_hits"],
                      title="API Request Usage Over Time", markers=True)
    else:
        fig = px.bar(df, x="ts", y=["remaining_requests", "exhausted_hits"],
                     barmode="group", title="API Request Usage Over Time")
    st.plotly_chart(fig, use_container_width=True)

# ---- Tokens over Time ----
with tab2:
    if chart_type == "Line":
        fig2 = px.line(df, x="ts", y=["remaining_tokens", "exhausted_tokens"],
                       title="Token Usage Over Time", markers=True)
    else:
        fig2 = px.bar(df, x="ts", y=["remaining_tokens", "exhausted_tokens"],
                      barmode="group", title="Token Usage Over Time")
    st.plotly_chart(fig2, use_container_width=True)

# ---- Latency Metrics ----
with tab3:
    fig3 = px.line(
        df,
        x="ts",
        y=["completion_time", "queue_time", "total_time"],
        title="Response Latency Over Time",
        markers=True,
    )
    st.plotly_chart(fig3, use_container_width=True)

# --------------------------------------------------------------------------
# 📋 Recent Logs from API
# --------------------------------------------------------------------------

st.subheader("🧾 Recent API Calls")
try:
    response = requests.get(f"{API_BASE_URL}/api/monitoring/recent-logs", params={"limit": 20})
    response.raise_for_status()
    
    data = response.json()
    if data["status"] == "success":
        recent_logs_df = pd.DataFrame(data["data"])
        st.dataframe(recent_logs_df)
    else:
        st.error("Failed to load recent logs")
        
except requests.exceptions.RequestException as e:
    st.error(f"API error: {e}")

# --------------------------------------------------------------------------
# 🔁 Auto-Refresh
# --------------------------------------------------------------------------

st_autorefresh = st.sidebar.checkbox("Enable Auto-Refresh", value=True)
if st_autorefresh:
    st.sidebar.write(f"Refreshing every {refresh_sec} s…")
    st.rerun()