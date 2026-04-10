import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3

st.set_page_config(
    page_title="US Weather Dashboard",
    page_icon="🌎",
    layout="wide"
)

@st.cache_data
@st.cache_data
def load_data():
    import os
    from pathlib import Path
    base = Path(__file__).parent
    df = pd.read_csv(base / "weather_data.csv")
    df["date"] = pd.to_datetime(df["date"])
    return df

df = load_data()

# --- Sidebar filters ---
st.sidebar.title("Filters")

all_states = sorted(df["state"].unique())
selected_states = st.sidebar.multiselect(
    "Filter by state", all_states, default=all_states  # ← default = ALL states
)

# Guard: if no state selected, fall back to all states
active_states = selected_states if selected_states else all_states

all_cities = sorted(df[df["state"].isin(active_states)]["city"].unique())
selected_cities = st.sidebar.multiselect(
    "Filter by city", all_cities, default=all_cities   # ← default = ALL cities
)

# Guard: if no city selected, fall back to all cities in active states
active_cities = selected_cities if selected_cities else all_cities

filtered = df[df["city"].isin(active_cities)]

# --- Header ---
st.title("🌎 US Weather Dashboard")
st.caption(f"Showing {len(active_cities)} cities · Last 7 days · Open-Meteo API")

# --- Safety check before rendering anything ---
if filtered.empty:
    st.warning("No data found. Please run `python3 etl.py` first to populate the database.")
    st.stop()

# --- Metric cards ---
city_avg = filtered.groupby("city")["max_temp_c"].mean()
city_rain = filtered.groupby("city")["precipitation_mm"].sum()
city_wind = filtered.groupby("city")["max_wind_kmh"].mean()

col1, col2, col3, col4 = st.columns(4)
col1.metric("🌡 Hottest city",  city_avg.idxmax(),  f"{city_avg.max():.1f} °C")
col2.metric("❄️ Coolest city",  city_avg.idxmin(),  f"{city_avg.min():.1f} °C")
col3.metric("🌧 Most rain",     city_rain.idxmax(), f"{city_rain.max():.1f} mm")
col4.metric("💨 Windiest city", city_wind.idxmax(), f"{city_wind.max():.1f} km/h")

st.divider()

# --- Max temp comparison across cities ---
st.subheader("Average max temperature by city")
avg_temp = (
    filtered.groupby(["city", "state"])["max_temp_c"]
    .mean().round(1).reset_index()
    .sort_values("max_temp_c", ascending=True)
)
fig_bar = px.bar(
    avg_temp, x="max_temp_c", y="city", orientation="h",
    color="max_temp_c",
    color_continuous_scale=["#378ADD", "#1D9E75", "#EF9F27", "#E8593C"],
    labels={"max_temp_c": "Avg max temp (°C)", "city": ""},
)
fig_bar.update_layout(coloraxis_showscale=False, margin=dict(l=0,r=0,t=10,b=0))
st.plotly_chart(fig_bar, use_container_width=True)

# --- Temperature trend over time ---
st.subheader("Temperature trend over time")
fig_line = px.line(
    filtered, x="date", y="max_temp_c", color="city",
    labels={"max_temp_c": "Max temp (°C)", "date": "Date", "city": "City"},
)
fig_line.update_layout(margin=dict(l=0,r=0,t=10,b=0))
st.plotly_chart(fig_line, use_container_width=True)

# --- Rain and wind side by side ---
col_l, col_r = st.columns(2)

with col_l:
    st.subheader("Total precipitation by city")
    rain = (
        filtered.groupby("city")["precipitation_mm"]
        .sum().round(1).reset_index()
        .sort_values("precipitation_mm", ascending=True)
    )
    fig_rain = px.bar(
        rain, x="precipitation_mm", y="city", orientation="h",
        color_discrete_sequence=["#378ADD"],
        labels={"precipitation_mm": "Total (mm)", "city": ""}
    )
    fig_rain.update_layout(margin=dict(l=0,r=0,t=10,b=0))
    st.plotly_chart(fig_rain, use_container_width=True)

with col_r:
    st.subheader("Avg wind speed by city")
    wind = (
        filtered.groupby("city")["max_wind_kmh"]
        .mean().round(1).reset_index()
        .sort_values("max_wind_kmh", ascending=True)
    )
    fig_wind = px.bar(
        wind, x="max_wind_kmh", y="city", orientation="h",
        color_discrete_sequence=["#1D9E75"],
        labels={"max_wind_kmh": "Avg max (km/h)", "city": ""}
    )
    fig_wind.update_layout(margin=dict(l=0,r=0,t=10,b=0))
    st.plotly_chart(fig_wind, use_container_width=True)

# --- Raw data ---
with st.expander("View raw data"):
    st.dataframe(filtered.sort_values(["city","date"]), use_container_width=True)