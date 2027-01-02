"""Synthetic regression tests: python final/tests/test_retail_prices.py. No API data or network requests."""
import importlib.util,csv,math,json,tempfile
from pathlib import Path
from datetime import datetime,timedelta,timezone
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def mod(n):
 p=next((ROOT/'code').glob(n+'_*'));spec=importlib.util.spec_from_file_location('s'+n,p)
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
price,bal,advice,api=[mod(n) for n in ('12','13','15','16')]
UTC=timezone.utc; start=datetime(2027,1,2,14,tzinfo=UTC); hours=[start+timedelta(hours=i) for i in range(48)]
w=(start-timedelta(hours=1)).isoformat();r=(start-timedelta(minutes=50)).isoformat()
def series(stream, vals):
 return [{"start":(start+timedelta(minutes=15*i)).isoformat(),"end":(start+timedelta(minutes=15*(i+1))).isoformat(),"price":{"value":str(x)}} for i,x in enumerate(vals)]
# synthetic tariff series deliberately differ; first 33h wholesale, 32h consumer, one missing quarter within consumer.
market=[.10]*4+[.20]*4+[.30]*4+[.40]*4+[.50]*(132-16)
retail=[.40]*4+[.50]*4+[.10]*4+[.15]*4+[.60]*(128-16)
payload={"interval":"RESPONSE_INTERVAL_QUARTER","base":series("base",market),"all_in_with_vat":series("all_in_with_vat",retail)}
payload["all_in_with_vat"].pop(4*6+2)
v=price.parse_energyzero(payload,start,hours[-1]+timedelta(minutes=45))
c=price.parse_energyzero(payload,start,hours[-1]+timedelta(minutes=45),"all_in_with_vat")
rows=[dict(zip(price.COLUMNS,q)) for q in price.aggregate(hours,v,w,r,c)]
assert sum(x["price_status"]=="available" for x in rows)==33
assert sum(x["consumer_price_status"]=="available" for x in rows)==31
assert rows[6]["consumer_price_status"]=="unavailable" and rows[6]["consumer_eur_kwh"]==""
assert rows[0]["day_ahead_eur_kwh"]==.10 and rows[0]["consumer_eur_kwh"]==.40
assert price.local_live_stage(Path.home()/"Noetsele_live_snapshots"/".staging-test"/"data"/"processed")
assert not price.local_live_stage(Path("/tmp/repo/final/data/processed"))
# Use synthetic profiles for all 8760 hours and then exercise both old and new CSV flows.
ref=datetime(2023,1,1,tzinfo=UTC)
demand=[dict(timestamp_utc=(ref+timedelta(hours=i)).isoformat(),boundary_proxy="0",demand_low_kwh=1,demand_central_kwh=2,demand_high_kwh=3) for i in range(8760)]
weather=[dict(timestamp_utc=h.isoformat(),interval_end_utc=(h+timedelta(hours=1)).isoformat(),forecast_retrieved_utc=w) for h in hours]
pv=[dict(x,generation_full_capacity_kwh=4 if i==4 else .1) for i,x in enumerate(weather)]
# prices are read through CSV strings in actual code.
rows=[{k:str(v) for k,v in x.items()} for x in rows]
def write(path,rows):
 keys=list(dict.fromkeys(k for row in rows for k in row))
 with path.open('w',newline='') as f:
  wr=csv.DictWriter(f,fieldnames=keys);wr.writeheader();wr.writerows(rows)
def run(old=False):
 p=[{k:v for k,v in row.items() if not k.startswith('consumer_')} for row in rows] if old else rows
 h=bal.compute(demand,weather,pv,p)
 summary=bal.summarize(h)
 assert len(h)==576 and len(summary)==12
 assert summary[0]['priced_hours']==33 and summary[0]['consumer_priced_hours']==(0 if old else 31)
 for x in h:
  assert x['indicative_net_wholesale_cost_eur']==None or abs(x['indicative_net_wholesale_cost_eur']-(x['residual_import_kwh']-x['residual_export_kwh'])*x['day_ahead_eur_kwh'])<1e-10
 with tempfile.TemporaryDirectory() as d:
  b=Path(d)
  write(b/'noetsele_energy_balance_hourly.csv',h)
  a,candidates,_=advice.plan(advice.read(b/'noetsele_energy_balance_hourly.csv'),datetime.fromisoformat(r))
  assert len(a)==192
  k=lambda objective:next(x for x in a if x['demand_scenario']=='central' and x['pv_capacity_fraction_pct']==100 and x['appliance']=='dishwasher' and x['objective']==objective)
  cheap=k('lowest_consumer_cost');wholesale=k('lowest_wholesale_cost')
  assert wholesale['start_utc']==start.isoformat()
  if not old:
   assert cheap['start_utc']==hours[2].isoformat()
   assert abs(cheap['consumer_energy_cost_eur']-.125)<1e-10
   assert abs(cheap['reference_consumer_cost_eur']-.45)<1e-10
   assert abs(cheap['consumer_cost_saving_vs_reference_eur']-.325)<1e-10
   assert all(x['consumer_energy_cost_eur'] is None for x in candidates if x['consumer_price_coverage']=='incomplete')
  else:
   assert cheap['status']=='no_feasible_window'
   # mimic historical committed 144 rows plus no consumer fields
   h=[{k:v for k,v in x.items() if not k.startswith('consumer_')} for x in h]
   summary=[{k:v for k,v in x.items() if not k.startswith('consumer_')} for x in summary]
   a=[{k:v for k,v in x.items() if not k.startswith(('consumer_','reference_consumer_'))} for x in a if x['objective']!='lowest_consumer_cost']
  write(b/'noetsele_energy_balance_hourly.csv',h)
  write(b/'noetsele_energy_balance_summary.csv',summary);advice.write(b/'noetsele_energy_advice.csv',a)
  write(b/'noetsele_pv_buildings.csv',[dict(bag_id='x',roof_area_m2=10,eligible_roof_area_m2=8,usable_roof_area_m2=4,capacity_kwp=1,allocated_dwelling_count=1,panel_count=2,suitable_roof_count=1,roof_count=1)])
  write(b/'noetsele_demand_buildings_2023.csv',[dict(bag_id='x',neighbourhood='test',grid_delivery_reference_kwh=2000,demand_low_kwh=2000,demand_central_kwh=2400,demand_high_kwh=2800,allocated_dwelling_count=1)])
  write(b/'noetsele_pv_forecast_buildings.csv',[dict(bag_id='x',capacity_kwp=1,generation_48h_kwh=2,forecast_retrieved_utc=w)])
  m=api.load(b)
  assert len(m['advice'])==(144 if old else 192)
  status,data=api.dispatch(m,'/api/v1/hourly?demand=central&pv=100')
  assert status==200 and len(data['items'])==48
  assert data['items'][0]['consumer_eur_kwh']==(None if old else .4)
  status,data=api.dispatch(m,'/api/v1/advice?demand=central&pv=100&appliance=dishwasher&objective=lowest_consumer_cost')
  assert status==200 and len(data['items'])==(0 if old else 1)
  json.dumps(data,allow_nan=False)
  print('Legacy 144 records validated' if old else 'New 192 records validated; distinct cheapest windows, consumer cost, savings, partial price handling, wholesale district balance and API.')
run();run(True)

