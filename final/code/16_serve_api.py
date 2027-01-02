"""Local read-only REST/JSON service for the Noetsele Digital Twin.
Run: python -u final/code/16_serve_api.py
No pip dependencies. Binds only to 127.0.0.1. Restart after refreshing data.
This is a snapshot service; it never claims stored forecasts are live readings.
"""
import argparse
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

BASE=Path(__file__).resolve().parents[1]/"data/processed"
UTC=timezone.utc
PREFIX="/api/v1"
DEMANDS=("low","central","high")
FRACTIONS=(0,25,50,100)
OBJECTIVES=("lowest_consumer_cost","lowest_wholesale_cost","max_district_surplus_use","lowest_window_import_peak")
APPLIANCES=("dishwasher","washing_machine","tumble_dryer","electric_vehicle")

def timestamp(s):
    t=datetime.fromisoformat(s)
    if t.utcoffset() is None: raise ValueError("Missing timezone offset")
    return t.astimezone(UTC)

def num(s):
    v=float(s)
    if not math.isfinite(v): raise ValueError("Nonfinite CSV number")
    return v

def read(base,name,numeric=(),integer=(),optional=()):
    with (base/name).open(newline="",encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
    if not rows: raise ValueError(f"{name}: no data")
    for row in rows:
        for k in numeric:
            row[k]=None if k in optional and row[k]=="" else num(row[k])
        for k in integer:
            row[k]=int(row[k])
    return rows

def unique_by(rows,key):
    result={r[key]:r for r in rows}
    if len(result)!=len(rows): raise ValueError(f"Duplicate {key}")
    return result

def load(base):
    hourly=read(base,"noetsele_energy_balance_hourly.csv",
        numeric=("demand_kwh","generation_kwh","district_matched_kwh","residual_import_kwh",
                 "residual_export_kwh","net_generation_minus_demand_kwh","day_ahead_eur_kwh",
                 "indicative_net_wholesale_cost_eur"),
        integer=("pv_capacity_fraction_pct","reference_samples"),
        optional=("day_ahead_eur_kwh","indicative_net_wholesale_cost_eur"))
    consumer_schema="consumer_price_status" in hourly[0]
    for r in hourly:
        status=r.get("consumer_price_status","unavailable")
        price=r.get("consumer_eur_kwh","")
        source=r.get("consumer_price_source","")
        if status=="available" and price not in ("",None) and source:
            r["consumer_eur_kwh"]=num(price)
        elif status=="unavailable" and price in ("",None) and not source:
            r["consumer_eur_kwh"]=None
        else:
            raise ValueError("Invalid consumer price row")
        r["consumer_price_status"]=status
        r["consumer_price_source"]=source or None
    summaries=read(base,"noetsele_energy_balance_summary.csv",
        numeric=("demand_kwh","generation_kwh","district_matched_kwh","residual_import_kwh",
                 "residual_export_kwh","demand_matched_pct","generation_matched_pct",
                 "peak_import_kw","peak_export_kw","priced_hours_net_wholesale_cost_eur"),
        integer=("pv_capacity_fraction_pct","hours","priced_hours"),
        optional=("generation_matched_pct","demand_matched_pct","priced_hours_net_wholesale_cost_eur"))
    advice=read(base,"noetsele_energy_advice.csv")
    scen=lambda r:(r["demand_scenario"],int(r["pv_capacity_fraction_pct"]))
    expected={(d,a) for d in DEMANDS for a in FRACTIONS}
    groups=defaultdict(list)
    for r in hourly:
        groups[scen(r)].append(r)
    if set(groups)!=expected or len(summaries)!=12 or {scen(r) for r in summaries}!=expected:
        raise ValueError("Incomplete scenario inventory")
    metadata={(r["weather_retrieved_utc"],r["price_retrieved_utc"]) for r in hourly}
    if len(metadata)!=1: raise ValueError("Inconsistent hourly snapshot")
    w,p=next(iter(metadata))
    for k,g in groups.items():
        g.sort(key=lambda r:r["timestamp_utc"])
        t=[timestamp(r["timestamp_utc"]) for r in g]
        if len(t)!=48 or any(x!=t[0]+timedelta(hours=i) for i,x in enumerate(t)):
            raise ValueError(f"Incomplete or discontinuous 48h series: {k}")
    ref=groups["central",100]
    ref_times=[r["timestamp_utc"] for r in ref]
    for g in groups.values():
        if [r["timestamp_utc"] for r in g]!=ref_times: raise ValueError("Scenario windows differ")
    for r in summaries:
        g=groups[scen(r)]
        n=sum(x["consumer_price_status"]=="available" for x in g)
        if r.get("consumer_priced_hours") not in ("",None) and int(r["consumer_priced_hours"])!=n:
            raise ValueError("Consumer price coverage mismatch")
        r["consumer_priced_hours"]=n
        for k in ("demand_kwh","generation_kwh","district_matched_kwh","residual_import_kwh","residual_export_kwh"):
            if abs(math.fsum(x[k] for x in g)-r[k])>0.01:
                raise ValueError(f"Summary mismatch: {k}")
    objectives=OBJECTIVES if consumer_schema or any(r["objective"]=="lowest_consumer_cost" for r in advice) else OBJECTIVES[1:]
    expected_advice={(d,a,j,o) for d,a in expected for j in APPLIANCES for o in objectives}
    seen=set()
    numeric_advice=("job_energy_kwh","matched_district_surplus_kwh","matched_district_surplus_pct",
        "incremental_import_kwh","window_peak_import_kw","full_remaining_horizon_peak_import_kw",
        "baseline_remaining_horizon_peak_import_kw","wholesale_energy_cost_proxy_eur",
        "hours_after_first_feasible_start","reference_wholesale_cost_proxy_eur",
        "wholesale_cost_proxy_saving_vs_reference_eur","additional_surplus_use_vs_reference_kwh",
        "window_import_peak_difference_vs_reference_kw","consumer_energy_cost_eur",
        "reference_consumer_cost_eur","consumer_cost_saving_vs_reference_eur")
    for r in advice:
        if (r["weather_retrieved_utc"],r["price_retrieved_utc"])!=(w,p):
            raise ValueError("Advice snapshot mismatch; rerun script 15")
        k=(*scen(r),r["appliance"],r["objective"])
        if k in seen: raise ValueError("Duplicate advice")
        seen.add(k)
        for field in numeric_advice:
            r[field]=num(r[field]) if r.get(field) not in ("",None) else None
        for field in ("pv_capacity_fraction_pct","duration_hours","candidate_windows"):
            r[field]=int(r[field])
        for field in ("start_utc","end_utc","reference_start_utc","price_coverage","consumer_price_coverage"):
            if not r.get(field): r[field]=None
        if r["consumer_price_coverage"]=="complete" and r["consumer_energy_cost_eur"] is None:
            raise ValueError("Complete retail advice missing cost")
        if r["consumer_price_coverage"]!="complete" and r["consumer_energy_cost_eur"] is not None:
            raise ValueError("Incomplete retail advice has cost")
        if r["objective"]=="lowest_consumer_cost" and r["status"]=="available" and r["consumer_price_coverage"]!="complete":
            raise ValueError("Consumer objective without complete prices")
        if r["status"]=="available" and not r["start_utc"]:
            raise ValueError("Advice missing start")
    if seen!=expected_advice: raise ValueError("Incomplete advice inventory")
    buildings=unique_by(read(base,"noetsele_pv_buildings.csv",
        numeric=("roof_area_m2","eligible_roof_area_m2","usable_roof_area_m2","capacity_kwp"),
        integer=("allocated_dwelling_count","panel_count","suitable_roof_count","roof_count")),"bag_id")
    demand=unique_by(read(base,"noetsele_demand_buildings_2023.csv",
        numeric=("grid_delivery_reference_kwh","demand_low_kwh","demand_central_kwh","demand_high_kwh"),
        integer=("allocated_dwelling_count",)),"bag_id")
    pv=unique_by(read(base,"noetsele_pv_forecast_buildings.csv",
        numeric=("capacity_kwp","generation_48h_kwh")),"bag_id")
    if set(buildings)!=set(demand) or set(buildings)!=set(pv):
        raise ValueError("Building identifiers differ across files")
    for bid,b in buildings.items():
        d,f=demand[bid],pv[bid]
        if f["forecast_retrieved_utc"]!=w or abs(f["capacity_kwp"]-b["capacity_kwp"])>0.001:
            raise ValueError("Building forecast snapshot/capacity mismatch")
        if d["allocated_dwelling_count"]!=b["allocated_dwelling_count"]:
            raise ValueError("Building dwelling count mismatch")
        b.update(neighbourhood=d["neighbourhood"],
                 annual_demand_2023_kwh={k:d[f"demand_{k}_kwh"] for k in DEMANDS},
                 forecast_generation_full_capacity_48h_kwh=f["generation_48h_kwh"])
    return dict(groups=dict(groups),summaries=summaries,advice=advice,buildings=buildings,
                weather_retrieved_utc=w,price_retrieved_utc=p,
                window_start_utc=ref[0]["timestamp_utc"],window_end_utc=ref[-1]["interval_end_utc"])

def snapshot(data):
    now=datetime.now(UTC)
    return dict(mode="stored_model_snapshot",weather_retrieved_utc=data["weather_retrieved_utc"],
        price_retrieved_utc=data["price_retrieved_utc"],window_start_utc=data["window_start_utc"],
        window_end_utc=data["window_end_utc"],served_at_utc=now.isoformat(),
        forecast_window_expired=now>=timestamp(data["window_end_utc"]))

ROUTES={
 "/api/v1/health":"Service status, counts and snapshot metadata",
 "/api/v1/scenarios":"12 district scenario summaries",
 "/api/v1/hourly?demand=central&pv=100":"48 hourly scenario records",
 "/api/v1/advice?demand=central&pv=100":"Appliance advice (optional appliance and objective filters)",
 "/api/v1/buildings":"Building inventory & annual demand, capacity and 48h PV attributes",
 "/api/v1/buildings/{bag_id}":"One building by full BAG identifier",
}

def dispatch(data,path):
    url=urlsplit(path)
    route=url.path.rstrip("/") or "/"
    q=parse_qs(url.query,keep_blank_values=True)
    def params(allowed):
        if set(q)-set(allowed) or any(len(v)!=1 for v in q.values()):
            raise ValueError("Unknown or repeated query parameter")
    def scenario():
        d=q.get("demand",["central"])[0]
        a=int(q.get("pv",["100"])[0])
        if d not in DEMANDS or a not in FRACTIONS: raise ValueError("Invalid scenario")
        return d,a
    def response(payload):
        return 200,{"snapshot":snapshot(data),**payload}
    if route in ("/",PREFIX):
        params(())
        return response({"title":"Noetsele Energy Digital Twin API","version":"1.1","endpoints":ROUTES,
          "limitations":"Modelled estimates; not observed supply, household bills, or physical grid flows."})
    if route==PREFIX+"/health":
        params(())
        return response({"status":"ok","buildings":len(data["buildings"]),
                         "scenarios":len(data["summaries"]),"advice_records":len(data["advice"])})
    if route==PREFIX+"/scenarios":
        params(())
        return response({"items":data["summaries"]})
    if route==PREFIX+"/hourly":
        params(("demand","pv"));d,a=scenario()
        return response({"demand_scenario":d,"pv_capacity_fraction_pct":a,"items":data["groups"][d,a]})
    if route==PREFIX+"/advice":
        params(("demand","pv","appliance","objective"));d,a=scenario()
        app=q.get("appliance",[None])[0];obj=q.get("objective",[None])[0]
        if app is not None and app not in APPLIANCES: raise ValueError("Invalid appliance")
        if obj is not None and obj not in OBJECTIVES: raise ValueError("Invalid objective")
        items=[r for r in data["advice"] if r["demand_scenario"]==d and r["pv_capacity_fraction_pct"]==a
               and (app is None or r["appliance"]==app) and (obj is None or r["objective"]==obj)]
        return response({"items":items,"notice":"Example schedules; retail estimate uses EnergyZero all-in, full job grid purchase, not a household contract or live notification."})
    if route==PREFIX+"/buildings":
        params(())
        return response({"count":len(data["buildings"]),"items":list(data["buildings"].values())})
    if route.startswith(PREFIX+"/buildings/"):
        params(())
        bid=unquote(route[len(PREFIX+"/buildings/"):])
        if bid not in data["buildings"]: return 404,{"error":"Unknown building"}
        return response({"item":data["buildings"][bid]})
    return 404,{"error":"Unknown endpoint"}

def handler(data):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                status,payload=dispatch(data() if callable(data) else data,self.path)
            except ValueError as exc:
                status,payload=400,{"error":str(exc)}
            raw=json.dumps(payload,ensure_ascii=False,allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.end_headers()
            self.wfile.write(raw)
    return Handler

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8000)
    args=parser.parse_args()
    data=load(BASE)
    server=ThreadingHTTPServer(("127.0.0.1",args.port),handler(data))
    print(f"Loaded: {len(data['buildings'])} buildings, {len(data['summaries'])} scenarios, {len(data['advice'])} advice records.")
    print("Stored forecast window (UTC):",data["window_start_utc"],"to",data["window_end_utc"])
    print(f"Noetsele REST API: http://127.0.0.1:{server.server_port}/api/v1")
    print("Local only. Press Ctrl+C to stop; restart to load refreshed CSVs.",flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: print("\nServer stopped.")
    finally: server.server_close()

if __name__=="__main__":
    main()
