"""Fetch Dutch day-ahead spot prices for the stored 48-hour weather window.

Run outside QGIS: python -u final/code/12_fetch_day_ahead_prices.py
Energy-Charts API, bidding zone NL. Source attribution: Bundesnetzagentur /
SMARD.de via Fraunhofer ISE Energy-Charts (CC BY 4.0; verify response).
Four valid quarter-hour prices are required for an hourly average. Missing
hours are explicitly unavailable, not zero or estimates. Prices are wholesale
market prices, not household retail tariffs. Negative values are valid.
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

API = "https://api.energy-charts.info/price"
ZONE = "NL"
HORIZON = 48
COLUMNS = ("weather_retrieved_utc", "price_retrieved_utc", "timestamp_utc",
           "interval_end_utc", "quarter_hours_available", "price_status",
           "day_ahead_eur_mwh", "day_ahead_eur_kwh")


def read_weather(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    if len(rows) != HORIZON:
        raise ValueError("Expected 48 weather rows; run script 10 first.")
    hours = []
    weather_retrieved = rows[0]["forecast_retrieved_utc"]
    for row in rows:
        t = datetime.fromisoformat(row["timestamp_utc"])
        end = datetime.fromisoformat(row["interval_end_utc"])
        if (row["forecast_retrieved_utc"] != weather_retrieved
                or t.utcoffset() != timedelta(0) or end.utcoffset() != timedelta(0)
                or end-t != timedelta(hours=1) or t.minute or t.second or t.microsecond
                or (hours and t-hours[-1] != timedelta(hours=1))):
            raise ValueError("Invalid or inconsistent weather timestamps.")
        hours.append(t)
    return weather_retrieved, hours


def fetch(url):
    curl = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "curl.exe"
    if os.name == "nt" and curl.is_file():
        result = subprocess.run(
            [str(curl), "-q", "--proto", "=https", "--location", "--proto-redir", "=https",
             "--max-redirs", "5", "--compressed", "--fail", "--silent", "--show-error",
             "--connect-timeout", "20", "--max-time", "60", "--retry", "2",
             "--retry-max-time", "100", "--header", "Accept: application/json", url],
            capture_output=True, timeout=180, check=False)
        if result.returncode:
            raise RuntimeError(f"Energy-Charts curl exit {result.returncode}: "
                               + result.stderr.decode("utf-8", errors="replace"))
        body = result.stdout
    else:
        with urlopen(Request(url, headers={"Accept":"application/json"}),timeout=60) as response:
            body = response.read()
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise RuntimeError(f"Energy-Charts returned non-JSON data ({len(body)} bytes).") from exc
    if not isinstance(payload,dict) or "unix_seconds" not in payload or "price" not in payload:
        raise RuntimeError("Unexpected Energy-Charts response.")
    return payload


def parse_prices(payload):
    license_info = str(payload.get("license_info",""))
    if "cc by 4.0" not in license_info.lower() or "smard" not in license_info.lower():
        raise ValueError("Expected publicly reusable NL prices from SMARD (CC BY 4.0); "
                         "verify response licence before publishing. " + license_info[:250])
    unit = str(payload.get("unit","")).replace(" ","").replace("€","EUR").upper()
    if unit != "EUR/MWH":
        raise ValueError("Unexpected price unit: " + str(payload.get("unit")))
    timestamps = payload["unix_seconds"]
    prices = payload["price"]
    if not isinstance(timestamps,list) or not isinstance(prices,list) or len(timestamps)!=len(prices):
        raise ValueError("Invalid price arrays.")
    values = {}
    seen = set()
    for ts,price in zip(timestamps,prices):
        if not isinstance(ts,int) or ts % 900:
            raise ValueError("Price timestamp is not aligned to a UTC quarter-hour.")
        if ts in seen:
            raise ValueError("Duplicate price timestamp.")
        seen.add(ts)
        if price is None:
            continue
        if not isinstance(price,(int,float)) or not math.isfinite(price):
            raise ValueError("Invalid price.")
        values[ts]=float(price)
    return values,license_info


def aggregate(hours, values, weather_retrieved, price_retrieved):
    result = []
    for t in hours:
        stamp=int(t.timestamp())
        quarters=[values[stamp+j*900] for j in range(4) if stamp+j*900 in values]
        if len(quarters)==4:
            avg=math.fsum(quarters)/4
            status="available"
            mwh,kwh=round(avg,6),round(avg/1000,9)
        else:
            status="unavailable"
            mwh=kwh=""
        result.append([weather_retrieved,price_retrieved,t.isoformat(),
                       (t+timedelta(hours=1)).isoformat(),len(quarters),status,mwh,kwh])
    return result


def main():
    base=Path(__file__).resolve().parents[1]/"data/processed"
    weather_retrieved,hours=read_weather(base/"noetsele_weather_forecast.csv")
    start=hours[0]
    end=hours[-1]+timedelta(minutes=45)
    url=API+"?"+urlencode({"bzn":ZONE,"start":start.isoformat(),"end":end.isoformat()})
    print("Retrieving Dutch day-ahead prices from Energy-Charts ...",flush=True)
    payload=fetch(url)
    retrieved=datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    values,license_info=parse_prices(payload)
    rows=aggregate(hours,values,weather_retrieved,retrieved)
    available=[r for r in rows if r[5]=="available"]
    if not available:
        raise RuntimeError("No complete hourly prices available. Market results may not yet "
                           "be published or the chosen snapshot is unavailable; retry later.")
    output=base/"noetsele_day_ahead_prices.csv"
    raw=base/"noetsele_day_ahead_prices.json"
    temp=output.with_suffix(".csv.tmp")
    rawtemp=raw.with_suffix(".json.tmp")
    with temp.open("w",newline="",encoding="utf-8") as file:
        writer=csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    rawtemp.write_text(json.dumps({
        "source":"Fraunhofer ISE Energy-Charts / Bundesnetzagentur SMARD.de",
        "license_info":license_info,"license_url":"https://creativecommons.org/licenses/by/4.0/",
        "bidding_zone":ZONE,"request_url":url,"price_retrieved_utc":retrieved,
        "weather_retrieved_utc":weather_retrieved,
        "transformation":"Mean of four quarter-hour EUR/MWh prices divided by 1000 for EUR/kWh; incomplete hours unavailable.",
        "raw_response":payload},ensure_ascii=False,indent=2),encoding="utf-8")
    temp.replace(output)
    rawtemp.replace(raw)
    print("Price retrieval UTC:",retrieved)
    print(f"Done: {len(available)} of {len(rows)} hours have complete day-ahead prices; "
          f"{len(rows)-len(available)} unavailable.")
    print("First / last available hour (UTC):",available[0][2],"/",available[-1][2])
    low=min(available,key=lambda r:r[6]); high=max(available,key=lambda r:r[6])
    print(f"Lowest hourly price: {low[6]:.2f} EUR/MWh at {low[2]}")
    print(f"Highest hourly price: {high[6]:.2f} EUR/MWh at {high[2]}")
    print("Saved:",output.name,"and",raw.name)
    print("Wholesale market prices only; taxes, VAT, supplier charges and retail contract terms excluded.")
    print("Source:",license_info)


if __name__=="__main__":
    main()
