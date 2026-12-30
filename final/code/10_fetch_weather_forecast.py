"""Fetch a fresh 48-hour weather forecast for the Noetsele study area.

Run outside QGIS: python -u final/code/10_fetch_weather_forecast.py
No API key or third-party packages required. Source: Open-Meteo (CC BY 4.0).
Each row represents one complete future UTC hour [start, end).
Radiation is returned by Open-Meteo as a preceding-hour mean: align it
to the row's end timestamp, not its start. Air temperature, cloud cover
and wind speed are instantaneous values at the interval start.
"""
import csv
import json
import math
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://api.open-meteo.com/v1/forecast"
LAT, LON = 52.3585948, 6.45786997
HORIZON = 48
INSTANT = ("temperature_2m", "cloud_cover", "wind_speed_10m")
RADIATION = ("shortwave_radiation", "direct_radiation",
             "direct_normal_irradiance", "diffuse_radiation")
VARIABLES = INSTANT + RADIATION
UNITS = {"temperature_2m": "°C", "cloud_cover": "%",
         "wind_speed_10m": "m/s", **{v: "W/m²" for v in RADIATION}}
COLUMNS = ("forecast_retrieved_utc", "timestamp_utc", "interval_end_utc",
           "temperature_2m_start_c", "cloud_cover_start_pct", "wind_speed_10m_start_m_s",
           "ghi_w_m2", "direct_horizontal_w_m2", "dni_w_m2", "dhi_w_m2")


def request_url():
    return API + "?" + urlencode({
        "latitude": LAT, "longitude": LON, "hourly": ",".join(VARIABLES),
        "timezone": "GMT", "forecast_days": 4,
        "temperature_unit": "celsius", "wind_speed_unit": "ms",
    })


def fetch(url):
    # The Windows system curl uses the OS certificate store, avoiding known
    # QGIS/OpenSSL CA errors. Never bypass TLS or use --insecure.
    curl = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
    if os.name == "nt" and curl.is_file():
        result = subprocess.run(
            [str(curl), "-q", "--proto", "=https", "--location",
             "--proto-redir", "=https", "--max-redirs", "5", "--compressed",
             "--fail", "--silent", "--show-error", "--connect-timeout", "20",
             "--max-time", "60", "--retry", "2", "--retry-max-time", "100",
             "--header", "Accept: application/json", url],
            capture_output=True, timeout=180, check=False)
        if result.returncode:
            raise RuntimeError(f"Open-Meteo curl exit {result.returncode}: "
                               + result.stderr.decode("utf-8", errors="replace"))
        body = result.stdout
    else:
        with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=60) as response:
            body = response.read()
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise RuntimeError(f"Open-Meteo returned non-JSON data ({len(body)} bytes).") from exc
    if not isinstance(payload, dict) or payload.get("error"):
        raise RuntimeError("Open-Meteo API error: " + str(payload.get("reason", "unexpected response")
                                                        if isinstance(payload, dict) else "not an object"))
    return payload


def parse_forecast(payload, retrieved):
    if retrieved.tzinfo is None or retrieved.utcoffset() != timedelta(0):
        raise ValueError("Retrieval timestamp must be UTC-aware.")
    if payload.get("utc_offset_seconds") != 0:
        raise ValueError("Expected UTC (GMT) data.")
    hourly = payload["hourly"]
    units = payload["hourly_units"]
    for v in VARIABLES:
        if units.get(v) != UNITS[v]:
            raise ValueError(f"Unexpected unit for {v}: {units.get(v)!r}")
    timestamps = [datetime.fromisoformat(t).replace(tzinfo=timezone.utc) for t in hourly["time"]]
    if not timestamps or any(b - a != timedelta(hours=1) for a,b in zip(timestamps,timestamps[1:])):
        raise ValueError("Forecast timestamps are not consecutive UTC hours.")
    if any(len(hourly[v]) != len(timestamps) for v in VARIABLES):
        raise ValueError("Weather field and timestamp counts disagree.")
    lookup = {stamp: i for i, stamp in enumerate(timestamps)}
    first = retrieved.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    rows = []
    for i in range(HORIZON):
        start = first + timedelta(hours=i)
        end = start + timedelta(hours=1)
        if start not in lookup or end not in lookup:
            raise ValueError("Response does not cover 48 complete future UTC hours.")
        values = [hourly[v][lookup[start]] for v in INSTANT]
        values += [hourly[v][lookup[end]] for v in RADIATION]
        if any(v is None or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ValueError(f"Missing or invalid forecast value at {start.isoformat()}")
        if not 0 <= values[1] <= 100 or any(v < 0 for v in values[2:]):
            raise ValueError(f"Invalid cloud, wind or irradiance value at {start.isoformat()}")
        rows.append([retrieved.isoformat(), start.isoformat(), end.isoformat(), *values])
    return rows


def main():
    base = Path(__file__).resolve().parents[1] / "data/processed"
    if not base.is_dir():
        raise RuntimeError("Processed data directory not found.")
    url = request_url()
    print("Retrieving fresh Open-Meteo forecast for Noetsele ...", flush=True)
    payload = fetch(url)
    retrieved = datetime.now(timezone.utc).replace(microsecond=0)
    rows = parse_forecast(payload, retrieved)
    csv_path = base / "noetsele_weather_forecast.csv"
    json_path = base / "noetsele_weather_forecast.json"
    # Latest snapshot is deliberately refreshed only after validation.
    raw = {"source": "Open-Meteo", "license": "CC BY 4.0",
           "license_url": "https://open-meteo.com/en/license",
           "request_url": url, "retrieved_utc": retrieved.isoformat(),
           "requested_latitude": LAT, "requested_longitude": LON,
           "forecast_start_utc": rows[0][1], "forecast_end_utc": rows[-1][2],
           "note": "Retrieval time, not forecast model initialization time. "
                   "CSV selects and aligns 48 complete future intervals from the raw response.",
           "raw_response": payload}
    tmp_csv = csv_path.with_suffix(".csv.tmp")
    tmp_json = json_path.with_suffix(".json.tmp")
    with tmp_csv.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    tmp_json.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_csv.replace(csv_path)
    tmp_json.replace(json_path)
    print(f"Done: {len(rows)} complete hourly intervals (UTC).")
    print("Retrieved UTC:", retrieved.isoformat())
    print("Forecast from:", rows[0][1], "to", rows[-1][2])
    print("API grid coordinates:", payload.get("latitude"), payload.get("longitude"))
    for j in range(2):
        chunk = rows[j*24:(j+1)*24]
        print(f"24h block {j+1}: GHI {sum(r[6] for r in chunk)/1000:.3f} kWh/m2; "
              f"temperature {min(r[3] for r in chunk):.1f} to {max(r[3] for r in chunk):.1f} C")
    print("Saved:", csv_path.name, "and", json_path.name)
    print("Weather forecast only; PV generation is not yet calculated. Data: Open-Meteo CC BY 4.0.")


if __name__ == "__main__":
    main()
