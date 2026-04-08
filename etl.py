import requests
import pandas as pd
import sqlite3
import time
from datetime import datetime

# --- US CITIES LIST ---
# Each entry: (city name, state, latitude, longitude)
US_CITIES = [
    ("New York",     "NY", 40.71, -74.01),
    ("Los Angeles",  "CA", 34.05, -118.24),
    ("Chicago",      "IL", 41.85, -87.65),
    ("Houston",      "TX", 29.76, -95.37),
    ("Phoenix",      "AZ", 33.45, -112.07),
    ("Philadelphia", "PA", 39.95, -75.17),
    ("San Antonio",  "TX", 29.42, -98.49),
    ("San Diego",    "CA", 32.72, -117.15),
    ("Dallas",       "TX", 32.78, -96.80),
    ("Seattle",      "WA", 47.61, -122.33),
    ("Denver",       "CO", 39.74, -104.98),
    ("Miami",        "FL", 25.77, -80.19),
    ("Atlanta",      "GA", 33.75, -84.39),
    ("Boston",       "MA", 42.36, -71.06),
    ("Las Vegas",    "NV", 36.17, -115.14),
]

# --- EXTRACT (single city) ---
def extract(city_name, lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude":  lat,
        "longitude": lon,
        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum",
            "windspeed_10m_max",    # ← new field!
        ],
        "timezone":  "auto",        # ← auto-detects timezone per city
        "past_days": 7
    }
    response = requests.get(url, params=params)
    if response.status_code != 200:
        raise Exception(f"API failed for {city_name}: {response.status_code}")
    return response.json()

# --- TRANSFORM (single city) ---
def transform(raw_data, city_name, state):
    daily = raw_data["daily"]
    df = pd.DataFrame(daily)

    # Rename columns
    df = df.rename(columns={
        "time":                 "date",
        "temperature_2m_max":   "max_temp_c",
        "temperature_2m_min":   "min_temp_c",
        "precipitation_sum":    "precipitation_mm",
        "windspeed_10m_max":    "max_wind_kmh",
    })

    # Fix types
    df["date"] = pd.to_datetime(df["date"])

    # Handle nulls
    df["max_temp_c"]       = df["max_temp_c"].fillna(df["max_temp_c"].mean())
    df["min_temp_c"]       = df["min_temp_c"].fillna(df["min_temp_c"].mean())
    df["precipitation_mm"] = df["precipitation_mm"].fillna(0.0)
    df["max_wind_kmh"]     = df["max_wind_kmh"].fillna(df["max_wind_kmh"].mean())

    # Add city info columns
    df["city"]  = city_name
    df["state"] = state

    # Derived columns
    df["temp_range_c"] = (df["max_temp_c"] - df["min_temp_c"]).round(1)

    # Round floats
    float_cols = ["max_temp_c", "min_temp_c", "precipitation_mm",
                  "max_wind_kmh", "temp_range_c"]
    df[float_cols] = df[float_cols].round(1)

    # Load timestamp
    df["loaded_at"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    # Reorder columns nicely
    df = df[["city", "state", "date", "max_temp_c", "min_temp_c",
             "temp_range_c", "precipitation_mm", "max_wind_kmh", "loaded_at"]]
    return df

# --- LOAD ---
def load(df, first_run=False):
    conn = sqlite3.connect("weather.db")
    # Use replace on first city to wipe old data, append for the rest
    mode = "replace" if first_run else "append"
    df.to_sql("weather", conn, if_exists=mode, index=False)
    conn.close()

# --- VERIFY ---
def verify():
    conn = sqlite3.connect("weather.db")
    summary = pd.read_sql("""
        SELECT city, state, COUNT(*) as days,
               ROUND(AVG(max_temp_c), 1) as avg_max_temp
        FROM weather
        GROUP BY city, state
        ORDER BY avg_max_temp DESC
    """, conn)
    conn.close()
    print("\nDatabase summary:")
    print(summary.to_string(index=False))

# --- EXPORT JSON (for HTML dashboard) ---
def export_json():
    conn = sqlite3.connect("weather.db")
    df = pd.read_sql("SELECT * FROM weather ORDER BY city, date ASC", conn)
    conn.close()
    df.to_json("weather_data.json", orient="records", date_format="iso")
    print("Exported weather_data.json ✓")

# --- RUN FULL PIPELINE ---
if __name__ == "__main__":
    all_frames = []

    for i, (city, state, lat, lon) in enumerate(US_CITIES):
        print(f"Processing {city}, {state}...")
        try:
            raw   = extract(city, lat, lon)
            clean = transform(raw, city, state)
            all_frames.append(clean)
        except Exception as e:
            print(f"  ✗ Skipped {city}: {e}")

        # Be polite to the API — small pause between requests
        time.sleep(0.3)

    # Combine all cities into one DataFrame and load at once
    if all_frames:
        combined = pd.concat(all_frames, ignore_index=True)
        load(combined, first_run=True)
        print(f"\nLoaded {len(combined)} total rows ({len(all_frames)} cities)")
        verify()
        export_json()