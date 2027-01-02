"""Refresh Noetsele weather, PV, day-ahead prices, balance and advice in one run.
Run: python -u final/code/20_refresh_forecasts.py
All results are staged and validated outside Git before a snapshot is selected.
The original committed 30 December evidence is never overwritten.
Default: refresh then start the viewer with the new snapshot.
--refresh-only: create a snapshot without starting the server.
--latest: start the last successfully generated local snapshot without fetching.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime,timezone
from pathlib import Path

FINAL=Path(__file__).resolve().parents[1]
ROOT=Path.home()/"Noetsele_live_snapshots"
UTC=timezone.utc
INPUTS=("noetsele_pv_roofs.csv","noetsele_pv_buildings.csv",
        "noetsele_demand_hourly_2023.csv","noetsele_demand_buildings_2023.csv")
STEPS=(("10_fetch_weather_forecast.py",()),
       ("11_model_pv_forecast.py",()),
       ("12_fetch_day_ahead_prices.py",("--allow-missing",)),
       ("13_model_energy_balance.py",()),
       ("15_generate_energy_advice.py",("--live",)))
OUTPUTS=("noetsele_weather_forecast.csv","noetsele_weather_forecast.json",
         "noetsele_pv_forecast_hourly.csv","noetsele_pv_forecast_groups.csv",
         "noetsele_pv_forecast_buildings.csv","noetsele_day_ahead_prices.csv",
         "noetsele_day_ahead_prices.json","noetsele_energy_balance_hourly.csv",
         "noetsele_energy_balance_summary.csv","noetsele_energy_advice.csv",
         "noetsele_energy_advice_candidates.csv")

def api_module():
    spec=importlib.util.spec_from_file_location("noetsele_api",FINAL/"code"/"16_serve_api.py")
    if spec is None or spec.loader is None:raise RuntimeError("Missing API script")
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()

def select_latest(root,snapshot):
    temp=root/(".latest-"+snapshot.name+".tmp")
    temp.write_text(json.dumps({"snapshot_id":snapshot.name},indent=2),encoding="utf-8")
    os.replace(temp,root/"latest.json")

def latest(root):
    name=json.loads((root/"latest.json").read_text(encoding="utf-8"))["snapshot_id"]
    if not isinstance(name,str) or not name.startswith("snapshot-") or Path(name).name!=name:
        raise ValueError("Invalid snapshot pointer.")
    path=root/name
    if not (path/"manifest.json").is_file():raise ValueError("Latest snapshot is incomplete.")
    return path

def refresh(root=ROOT,final=FINAL,run=subprocess.run,api=None):
    root.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=".staging-",dir=root))
    try:
        code=stage/"code";data=stage/"data"/"processed"
        code.mkdir();data.mkdir(parents=True)
        for filename in INPUTS:shutil.copy2(final/"data"/"processed"/filename,data/filename)
        for name,_ in STEPS:shutil.copy2(final/"code"/name,code/name)
        for i,(name,flags) in enumerate(STEPS,1):
            print(f"\n[{i}/{len(STEPS)}] {name}",flush=True)
            run([sys.executable,"-u",str(code/name),*flags],check=True)
        for filename in OUTPUTS:
            if not (data/filename).is_file() or (data/filename).stat().st_size==0:
                raise RuntimeError("Missing output: "+filename)
        mod=api or api_module()
        model=mod.load(data)
        if datetime.now(UTC)>=datetime.fromisoformat(model["window_end_utc"]):
            raise RuntimeError("New forecast is already expired.")
        if len(model["buildings"])!=2332 or len(model["summaries"])!=12 or len(model["advice"])!=192:
            raise RuntimeError("Unexpected project inventory.")
        # Validate geometry agreement before offering the refreshed dashboard.
        g=json.loads((final/"models"/"3d"/"noetsele_lod22_geometry.json").read_text(encoding="utf-8"))
        ids=[b["bag_id"] for b in g["buildings"]]
        if len(ids)!=len(set(ids)) or set(ids)!=set(model["buildings"]):
            raise RuntimeError("Geometry and refreshed energy building inventory differ.")
        manifest={"created_utc":datetime.now(UTC).isoformat(),"weather_retrieved_utc":model["weather_retrieved_utc"],
            "price_retrieved_utc":model["price_retrieved_utc"],"window_start_utc":model["window_start_utc"],
            "window_end_utc":model["window_end_utc"],"buildings":len(model["buildings"]),
            "scenarios":len(model["summaries"]),"advice_records":len(model["advice"]),
            "priced_hours":model["summaries"][0]["priced_hours"],
            "consumer_priced_hours":model["summaries"][0]["consumer_priced_hours"],
            "price_availability_status":"available" if model["summaries"][0]["priced_hours"] else "unavailable",
            "input_sha256":{n:digest(data/n) for n in INPUTS},
            "script_sha256":{n:digest(code/n) for n,_ in STEPS},
            "output_sha256":{n:digest(data/n) for n in OUTPUTS}}
        (stage/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
        target=root/("snapshot-"+datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ"))
        stage.rename(target)
        select_latest(root,target)
        print("\nRefresh validated: 2332 buildings, 12 scenarios, 192 advice records.")
        print("Forecast (UTC):",model["window_start_utc"],"to",model["window_end_utc"])
        priced=model["summaries"][0]["priced_hours"]
        print(f"Wholesale price coverage: {priced}/48 hours.")
        print(f"Consumer example coverage: {model['summaries'][0]['consumer_priced_hours']}/48 hours.")
        if not priced: print("WARNING: no verified hourly prices; wholesale cost advice unavailable.")
        print("Published local snapshot:",target)
        print("Original GitHub evidence files unchanged.")
        return target
    finally:
        if stage.exists():shutil.rmtree(stage,ignore_errors=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--refresh-only",action="store_true")
    mode.add_argument("--latest",action="store_true")
    parser.add_argument("--port",type=int,default=8000)
    args=parser.parse_args()
    try:
        snap=latest(ROOT) if args.latest else refresh()
    except (OSError,ValueError,RuntimeError,subprocess.CalledProcessError) as e:
        print("\nRefresh could not complete:",e,file=sys.stderr)
        print("No incomplete snapshot was selected. Original evidence and previous successful snapshot are unchanged.",file=sys.stderr)
        raise SystemExit(1)
    if not args.refresh_only:
        print("\nStarting viewer with:",snap.name,flush=True)
        try:
            subprocess.run([sys.executable,"-u",str(FINAL/"code"/"18_serve_viewer.py"),
                            "--port",str(args.port),"--data-dir",str(snap/"data"/"processed")],check=True)
        except KeyboardInterrupt:pass

if __name__=="__main__":
    main()
