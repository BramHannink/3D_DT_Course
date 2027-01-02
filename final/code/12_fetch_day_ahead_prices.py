"""Fetch Dutch day-ahead spot prices for the stored 48-hour weather window.

Run outside QGIS: python -u final/code/12_fetch_day_ahead_prices.py
Energy-Charts API (NL), direct SMARD, and EnergyZero for local staged refreshes only.
Use --smard to skip Energy-Charts (manual mode). --allow-missing explicitly
permits unavailable hours if no verified complete prices can be retrieved. Source: Bundesnetzagentur | SMARD.de
(CC BY 4.0; verify Energy-Charts response licence).
Four valid quarter-hour prices are required for an hourly average. Missing
hours are explicitly unavailable, not zero or estimates. Prices are wholesale
market prices. Local EnergyZero all-in prices are a separate example retail tariff, not the resident's contract. Negative values are valid.
"""
import argparse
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
SMARD_BASE = "https://www.smard.de/app/chart_data/256"
ENERGYZERO_API = "https://public.api.energyzero.nl/v1/prices"
ENERGYZERO_SOURCE = "EnergyZero public API (local only; redistribution licence unverified)"
SMARD_LICENSE = "CC BY 4.0 - Bundesnetzagentur | SMARD.de"
HORIZON = 48
COLUMNS = ("weather_retrieved_utc", "price_retrieved_utc", "timestamp_utc",
           "interval_end_utc", "quarter_hours_available", "price_status",
           "day_ahead_eur_mwh", "day_ahead_eur_kwh",
           "consumer_quarter_hours_available", "consumer_price_status", "consumer_eur_kwh", "consumer_price_source")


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
            raise RuntimeError(f"Price API curl exit {result.returncode}: "
                               + result.stderr.decode("utf-8", errors="replace"))
        body = result.stdout
    else:
        with urlopen(Request(url, headers={"Accept":"application/json"}),timeout=60) as response:
            body = response.read()
    try:
        payload = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise RuntimeError(f"Price API returned non-JSON data ({len(body)} bytes).") from exc
    if not isinstance(payload,dict):
        raise RuntimeError("Unexpected price API response.")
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


def smard_chunks(index, start_ms, end_ms):
    timestamps = index.get("timestamps")
    if not isinstance(timestamps, list) or not timestamps or any(not isinstance(t,int) for t in timestamps):
        raise ValueError("Invalid SMARD quarter-hour index.")
    timestamps = sorted(set(timestamps))
    prior = [t for t in timestamps if t <= start_ms]
    if not prior:
        raise ValueError("SMARD index does not cover the requested date.")
    return [prior[-1]] + [t for t in timestamps if start_ms < t <= end_ms]


def parse_smard_series(payload, start_ms, end_ms, values):
    series = payload.get("series")
    if not isinstance(series, list):
        raise ValueError("Invalid SMARD chart series.")
    for row in series:
        if not isinstance(row,list) or len(row)!=2:
            raise ValueError("Unexpected SMARD price record.")
        ts,price = row
        if not isinstance(ts,int) or ts % 900000:
            raise ValueError("SMARD timestamp is not a UTC quarter-hour in milliseconds.")
        if not start_ms <= ts <= end_ms or price is None:
            continue
        if not isinstance(price,(int,float)) or not math.isfinite(price):
            raise ValueError("Invalid SMARD price.")
        stamp=ts//1000
        if stamp in values and values[stamp] != float(price):
            raise ValueError("Conflicting SMARD prices for one quarter-hour.")
        values[stamp]=float(price)


def fetch_smard(start, end):
    """Direct public chart-data fallback. Filter 256 = Netherlands price, EUR/MWh.
    DE/DE-LU is the chart namespace, not the bidding zone of the price.
    """
    st, en = int(start.timestamp()*1000), int(end.timestamp()*1000)
    errors=[]
    for region in ("DE","DE-LU"):
        try:
            index_url=f"{SMARD_BASE}/{region}/index_quarterhour.json"
            index=fetch(index_url)
            chunks=smard_chunks(index,st,en)
            values={}
            raw=[]
            for chunk in chunks:
                url=f"{SMARD_BASE}/{region}/256_{region}_quarterhour_{chunk}.json"
                payload=fetch(url)
                parse_smard_series(payload,st,en,values)
                raw.append({"url":url,"response":payload})
            if not values:
                raise ValueError("No published SMARD prices for requested interval.")
            return values, SMARD_LICENSE, {
                "index_url":index_url,"selected_chunk_timestamps_ms":chunks,"chunks":raw}
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            errors.append(f"{region}: {exc}")
    raise RuntimeError("Direct SMARD price retrieval failed: " + "; ".join(errors))


def parse_energyzero(payload, start, end, stream="base"):
    """EnergyZero base or all_in_with_vat, EUR/kWh converted to EUR/MWh internally."""
    if stream not in ("base","all_in_with_vat"):
        raise ValueError("Unsupported EnergyZero tariff stream.")
    if payload.get("interval") != "RESPONSE_INTERVAL_QUARTER":
        raise ValueError("Unexpected EnergyZero price interval.")
    records = payload.get(stream)
    if not isinstance(records, list):
        raise ValueError("Missing EnergyZero price stream: "+stream)
    values = {}
    seen = set()
    for row in records:
        if not isinstance(row, dict):
            raise ValueError("Invalid EnergyZero price record.")
        t = datetime.fromisoformat(row["start"])
        stop = datetime.fromisoformat(row["end"])
        if (t.utcoffset() is None or stop.utcoffset() is None
                or stop-t != timedelta(minutes=15) or t.microsecond
                or int(t.timestamp()) % 900):
            raise ValueError("Invalid EnergyZero quarter-hour timestamps.")
        ts = int(t.timestamp())
        if ts in seen:
            raise ValueError("Duplicate EnergyZero price timestamp.")
        seen.add(ts)
        price = row["price"]
        if price is None:
            continue
        if not isinstance(price, dict) or not isinstance(price.get("value"), str):
            raise ValueError("Unexpected EnergyZero price representation.")
        amount = float(price["value"])*1000
        if not math.isfinite(amount):
            raise ValueError("Invalid EnergyZero price.")
        if start <= t <= end:
            values[ts] = amount
    return values


def fetch_energyzero(start, end):
    """Query calendar dates covering the UTC window, including NL summer time.

    Public API documents date, interval, energy type and base-price stream:
    https://docs.api.energyzero.nl/docs/api/swagger/public/energy-market-service-get-prices/
    EUR/kWh and MARKET/base meaning corroborated by python-energyzero docs:
    https://pypi.org/project/energyzero/5.1.1/
    Data redistribution licence not confirmed. Local staged refreshes only.
    """
    day = start.date()
    last_day = (end+timedelta(hours=2)).date()
    values, consumer, raw, errors = {}, {}, [], []
    while day <= last_day:
        url = ENERGYZERO_API+"?"+urlencode({
            "date":day.strftime("%d-%m-%Y"), "interval":"INTERVAL_QUARTER",
            "energyType":"ENERGY_TYPE_ELECTRICITY"})
        try:
            payload = fetch(url)
            for field,target in (("base",values),("all_in_with_vat",consumer)):
                try:
                    daily = parse_energyzero(payload,start,end,field)
                    if any(k in target and abs(target[k]-v)>1e-8 for k,v in daily.items()):
                        raise ValueError("Conflicting EnergyZero prices for one quarter-hour.")
                    target.update(daily)
                except (ValueError,TypeError,KeyError) as exc:
                    errors.append(f"{day} {field}: {exc}")
            raw.append({"url":url,"response":{k:payload[k] for k in
                        ("interval","range","base","all_in_with_vat") if k in payload}})
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            errors.append(f"{day}: {exc}")
        day += timedelta(days=1)
    if not values and not consumer:
        raise RuntimeError("No EnergyZero price data: "+"; ".join(errors))
    return values, consumer, {"days":raw,"date_errors":errors}


def local_live_stage(base):
    # The refresh runner stages data in this folder outside the Git repository.
    # Manual runs inside final/data/processed must not retrieve unlicensed data.
    stage = base.resolve().parents[1]
    return (stage.name.startswith(".staging-")
            and stage.parent == (Path.home()/"Noetsele_live_snapshots").resolve())


def complete_hour_count(hours, values):
    return sum(all(int(t.timestamp())+j*900 in values for j in range(4)) for t in hours)


def select_hours(hours, providers):
    """Select whole hours in source priority order, never mix quarter-hours."""
    values, hour_sources = {}, {}
    for t in hours:
        keys = [int(t.timestamp())+j*900 for j in range(4)]
        candidates = [(name, {k:series[k] for k in keys if k in series})
                      for name,series in providers]
        if not candidates:
            continue
        name, best = max(candidates, key=lambda x:len(x[1]))
        values.update(best)
        if len(best)==4:
            hour_sources[t.isoformat()] = name
    return values,hour_sources


def aggregate(hours, values, weather_retrieved, price_retrieved, consumer=None):
    consumer = consumer or {}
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
        retail=[consumer[stamp+j*900] for j in range(4) if stamp+j*900 in consumer]
        retail_ok=len(retail)==4
        result.append([weather_retrieved,price_retrieved,t.isoformat(),
                       (t+timedelta(hours=1)).isoformat(),len(quarters),status,mwh,kwh,
                       len(retail),"available" if retail_ok else "unavailable",
                       round(math.fsum(retail)/4000,9) if retail_ok else "",
                       "EnergyZero all-in (incl. VAT; example)" if retail_ok else ""])
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smard",action="store_true",help="Use direct SMARD source without trying Energy-Charts first.")
    parser.add_argument("--allow-missing",action="store_true",help="Save unavailable price hours if no verified complete prices can be retrieved.")
    args=parser.parse_args()
    base=Path(__file__).resolve().parents[1]/"data/processed"
    weather_retrieved,hours=read_weather(base/"noetsele_weather_forecast.csv")
    start=hours[0]
    end=hours[-1]+timedelta(minutes=45)
    url=API+"?"+urlencode({"bzn":ZONE,"start":start.isoformat(),"end":end.isoformat()})
    primary_source="Fraunhofer ISE Energy-Charts / Bundesnetzagentur SMARD.de"
    smard_source="Bundesnetzagentur | SMARD.de (direct chart data)"
    errors={}
    providers=[]
    records={}
    consumer={}
    request_url=url
    if not args.smard:
        try:
            print("Retrieving Dutch day-ahead prices from Energy-Charts ...",flush=True)
            payload=fetch(url)
            values,license_info=parse_prices(payload)
            providers.append((primary_source,values))
            records[primary_source]={"license_info":license_info,"request_url":url,"raw_response":payload}
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            errors["energy_charts"]=str(exc)
            print("Energy-Charts unavailable:",exc,flush=True)
    values,hour_sources=select_hours(hours,providers)
    if args.smard or len(hour_sources)<len(hours):
        print("Retrieving Dutch day-ahead prices directly from SMARD ...",flush=True)
        try:
            series,license_info,payload=fetch_smard(start,end)
            providers.append((smard_source,series))
            records[smard_source]={"license_info":license_info,"request_url":payload["index_url"],"raw_response":payload}
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            errors["smard"]=str(exc)
            print("WARNING: No verified SMARD data:",exc,flush=True)
        values,hour_sources=select_hours(hours,providers)
    if not args.smard and local_live_stage(base):
        print("Retrieving EnergyZero example consumer prices and missing market hours (local only) ...",flush=True)
        try:
            series,consumer,payload=fetch_energyzero(start,end)
            providers.append((ENERGYZERO_SOURCE,series))
            records[ENERGYZERO_SOURCE]={"license_info":None,"request_url":ENERGYZERO_API,"raw_response":payload}
            values,hour_sources=select_hours(hours,providers)
        except (OSError, RuntimeError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            errors["energyzero"]=str(exc)
            print("WARNING: No verified EnergyZero data:",exc,flush=True)
    selected=list(dict.fromkeys(hour_sources.values()))
    source="; ".join(selected) if selected else "unavailable (no verified price data)"
    local_only=ENERGYZERO_SOURCE in records
    license_info=None if local_only or not selected else SMARD_LICENSE
    # Preserve complete-hour provenance for mixed sources and avoid a blanket CC BY claim.
    url=records[selected[0]]["request_url"] if len(selected)==1 else None
    payload=records[selected[0]]["raw_response"] if len(selected)==1 else None
    retrieved=datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    rows=aggregate(hours,values,weather_retrieved,retrieved,consumer)
    consumer_hours=sum(r[9]=="available" for r in rows)
    available=[r for r in rows if r[5]=="available"]
    if not available:
        if not args.allow_missing:
            raise RuntimeError("No complete hourly prices available. Market results may not yet "
                               "be published or the chosen snapshot is unavailable; retry later.")
        print("WARNING: No complete hourly prices. Wholesale cost-based advice will be unavailable; "
              "solar and demand modelling can continue.",flush=True)
    output=base/"noetsele_day_ahead_prices.csv"
    raw=base/"noetsele_day_ahead_prices.json"
    temp=output.with_suffix(".csv.tmp")
    rawtemp=raw.with_suffix(".json.tmp")
    with temp.open("w",newline="",encoding="utf-8") as file:
        writer=csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    rawtemp.write_text(json.dumps({
        "source":source,"primary_api_error":errors.get("energy_charts"),"smard_api_error":errors.get("smard"),
        "energyzero_api_error":errors.get("energyzero"),"source_by_hour_utc":hour_sources,
        "source_records":records,"local_only_no_redistribution":local_only,
        "retrieval_status":"available" if available else "unavailable",
        "hours_available":len(available),
        "consumer_hours_available":consumer_hours,
        "consumer_tariff":"EnergyZero all_in_with_vat (EUR/kWh), example only; not a resident contract",
        "license_info":license_info,"license_url":"https://creativecommons.org/licenses/by/4.0/" if license_info and not local_only else None,
        "bidding_zone":ZONE,"request_url":url,"energy_charts_request_url":request_url if not args.smard else None,"price_retrieved_utc":retrieved,
        "weather_retrieved_utc":weather_retrieved,
        "transformation":"EnergyZero base EUR/kWh multiplied by 1000; mean of four same-source quarter-hour EUR/MWh prices divided by 1000 for EUR/kWh; consumer mean of four all_in_with_vat quarter-hour prices; incomplete hours unavailable.",
        "raw_response":payload},ensure_ascii=False,indent=2),encoding="utf-8")
    temp.replace(output)
    rawtemp.replace(raw)
    print("Price retrieval UTC:",retrieved)
    print(f"Done: {len(available)} of {len(rows)} hours have complete day-ahead prices; "
          f"{len(rows)-len(available)} unavailable.")
    if available:
        print("First / last available hour (UTC):",available[0][2],"/",available[-1][2])
        low=min(available,key=lambda r:r[6]); high=max(available,key=lambda r:r[6])
        print(f"Lowest hourly price: {low[6]:.2f} EUR/MWh at {low[2]}")
        print(f"Highest hourly price: {high[6]:.2f} EUR/MWh at {high[2]}")
    print("Saved:",output.name,"and",raw.name)
    print("Wholesale prices exclude taxes and charges; EnergyZero consumer example includes VAT and surcharges.")
    print(f"Consumer price coverage: {consumer_hours}/{len(rows)} hours.")
    print("Source:",source, "|",license_info)
    for name in selected:
        print(f"  {sum(v==name for v in hour_sources.values())} complete hours: {name}")
    if local_only:
        print("EnergyZero data and derived results are local only; do not upload to GitHub.")


if __name__=="__main__":
    main()
