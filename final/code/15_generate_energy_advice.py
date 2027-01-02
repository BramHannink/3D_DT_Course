"""Rank example flexible electricity jobs using the stored district forecast.

Run: python -u final/code/15_generate_energy_advice.py
Default is a reproducible snapshot demonstration, NOT current advice.
Use --live for remaining forecast hours (fails when the window is expired).
Optional --deadline ISO timestamp with UTC offset, applies to all example jobs.
Each job is evaluated independently, as additional load, not a simultaneous
district-wide schedule. Costs are wholesale proxies and illustrative consumer energy charges (assuming full job grid purchase), not bills.
"""
import argparse
import csv
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "data/processed"
UTC = timezone.utc
HOUR = timedelta(hours=1)
# Example constant hourly kWh profiles, not measured appliance cycles.
JOBS = {
    "dishwasher": (0.5, 0.5),
    "washing_machine": (0.4, 0.4),
    "tumble_dryer": (1.0, 1.0),
    "electric_vehicle": (5.5, 5.5, 5.5, 5.5),
}
OBJECTIVES = ("lowest_consumer_cost", "lowest_wholesale_cost", "max_district_surplus_use", "lowest_window_import_peak")

def timestamp(s):
    t = datetime.fromisoformat(s)
    if t.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone offset.")
    return t.astimezone(UTC)

def ceil_hour(t):
    floor=t.replace(minute=0,second=0,microsecond=0)
    return floor if t==floor else floor+HOUR

def number(s, nonnegative=True):
    n=float(s)
    if not math.isfinite(n) or (nonnegative and n<0):
        raise ValueError("Invalid numeric input.")
    return n

def read(path):
    with path.open(newline="",encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def prepare(rows):
    groups=defaultdict(list)
    snapshots=set()
    for r in rows:
        t=timestamp(r["timestamp_utc"])
        if t!=ceil_hour(t) or timestamp(r["interval_end_utc"])!=t+HOUR:
            raise ValueError("Invalid hourly interval.")
        snapshots.add((timestamp(r["weather_retrieved_utc"]),timestamp(r["price_retrieved_utc"])))
        d,g,imp,exp=(number(r[k]) for k in ("demand_kwh","generation_kwh","residual_import_kwh","residual_export_kwh"))
        if abs(imp-max(d-g,0))>1e-5 or abs(exp-max(g-d,0))>1e-5:
            raise ValueError("Invalid residual energy balance.")
        if r["price_status"]=="available":
            price=number(r["day_ahead_eur_kwh"],False)
        elif r["price_status"]=="unavailable" and not r["day_ahead_eur_kwh"]:
            price=None
        else:
            raise ValueError("Inconsistent price availability.")
        consumer_status=r.get("consumer_price_status","unavailable")
        if consumer_status=="available" and r.get("consumer_price_source"):
            consumer=number(r["consumer_eur_kwh"],False)
        elif consumer_status=="unavailable" and not r.get("consumer_eur_kwh"):
            consumer=None
        else:
            raise ValueError("Inconsistent consumer availability.")
        groups[r["demand_scenario"],int(r["pv_capacity_fraction_pct"])].append((t,imp,exp,price,consumer))
    if len(snapshots)!=1 or set(groups)!={(d,a) for d in ("low","central","high") for a in (0,25,50,100)}:
        raise ValueError("Expected one snapshot and 12 energy-balance scenarios.")
    weather,prices=next(iter(snapshots))
    ref=None
    for group in groups.values():
        group.sort()
        times=[r[0] for r in group]
        if len(times)!=48 or any(t!=times[0]+i*HOUR for i,t in enumerate(times)):
            raise ValueError("Expected 48 contiguous UTC hours per scenario.")
        if ref is None: ref=group
        elif [(r[0],r[3],r[4]) for r in group]!=[(r[0],r[3],r[4]) for r in ref]:
            raise ValueError("Scenario time/price mismatch.")
    return groups,weather,prices

def evaluate(window, profile, base_peak):
    energy=sum(profile)
    matched=sum(min(q,r[2]) for r,q in zip(window,profile))
    additional_import=sum(max(q-r[2],0) for r,q in zip(window,profile))
    window_peak=max(r[1]+max(q-r[2],0) for r,q in zip(window,profile))
    prices=[r[3] for r in window]
    cost=sum(q*p for q,p in zip(profile,prices)) if all(p is not None for p in prices) else None
    consumer_prices=[r[4] for r in window]
    consumer_cost=math.fsum(q*p for q,p in zip(profile,consumer_prices)) if all(p is not None for p in consumer_prices) else None
    return dict(start_utc=window[0][0].isoformat(),end_utc=(window[-1][0]+HOUR).isoformat(),
                job_energy_kwh=energy,matched_district_surplus_kwh=matched,
                matched_district_surplus_pct=100*matched/energy,
                incremental_import_kwh=additional_import,window_peak_import_kw=window_peak,
                full_remaining_horizon_peak_import_kw=max(base_peak,window_peak),
                baseline_remaining_horizon_peak_import_kw=base_peak,
                price_coverage="complete" if cost is not None else "incomplete",
                wholesale_energy_cost_proxy_eur=cost,
                consumer_price_coverage="complete" if consumer_cost is not None else "incomplete",
                consumer_energy_cost_eur=consumer_cost)

def keys(objective, c):
    cost=c["wholesale_energy_cost_proxy_eur"]
    # Cost tie-breaks are only used where cost is known; unknown is never zero.
    cheap=(cost is None, cost if cost is not None else 0)
    surplus=-round(c["matched_district_surplus_kwh"],9)
    peak=round(c["window_peak_import_kw"],9)
    if objective=="lowest_consumer_cost":
        return (round(c["consumer_energy_cost_eur"],9),surplus,peak,c["start_utc"])
    if objective=="lowest_wholesale_cost":
        return (round(cost,9),surplus,peak,c["start_utc"])
    if objective=="max_district_surplus_use":
        return (surplus,peak,cheap,c["start_utc"])
    return (peak,surplus,cheap,c["start_utc"])

def plan(rows, as_of=None, deadline=None):
    groups,weather,prices=prepare(rows)
    snapshot_time=max(weather,prices)
    if as_of is not None and as_of<snapshot_time:
        raise ValueError("As-of time precedes data retrieval.")
    as_of=as_of or snapshot_time
    start=ceil_hour(as_of)
    finish=next(iter(groups.values()))[-1][0]+HOUR
    if deadline is not None: finish=min(finish,deadline)
    if start>=finish:
        raise ValueError("No complete future forecast intervals; refresh scripts 10–13.")
    results=[]; candidates=[]
    for (d,a),group in sorted(groups.items()):
        remaining=[r for r in group if start<=r[0] and r[0]+HOUR<=finish]
        if not remaining:
            raise ValueError("No complete hours within the requested scheduling window.")
        base_peak=max(r[1] for r in remaining)
        for job,profile in JOBS.items():
            windows=[evaluate(remaining[i:i+len(profile)],profile,base_peak)
                     for i in range(len(remaining)-len(profile)+1)]
            for c in windows:
                c.update(hours_after_first_feasible_start=(timestamp(c["start_utc"])-remaining[0][0]).total_seconds()/3600)
            meta=dict(weather_retrieved_utc=weather.isoformat(),price_retrieved_utc=prices.isoformat(),
                      advice_as_of_utc=as_of.isoformat(),eligible_window_end_utc=finish.isoformat(),
                      demand_scenario=d,pv_capacity_fraction_pct=a,appliance=job,
                      duration_hours=len(profile))
            candidates.extend(dict(meta,**c) for c in windows)
            reference=windows[0] if windows else None
            priced=[c for c in windows if c["price_coverage"]=="complete"]
            consumer_priced=[c for c in windows if c["consumer_price_coverage"]=="complete"]
            for objective in OBJECTIVES:
                pool=consumer_priced if objective=="lowest_consumer_cost" else priced if objective=="lowest_wholesale_cost" else windows
                best=min(pool,key=lambda c:keys(objective,c)) if pool else None
                if best is None:
                    results.append(dict(meta,objective=objective,status="no_feasible_window",
                                        candidate_windows=len(pool)))
                    continue
                rc=reference["wholesale_energy_cost_proxy_eur"]
                bc=best["wholesale_energy_cost_proxy_eur"]
                consumer_ref=reference["consumer_energy_cost_eur"]
                consumer_best=best["consumer_energy_cost_eur"]
                results.append(dict(meta,objective=objective,status="available",candidate_windows=len(pool),
                                    **best,reference_start_utc=reference["start_utc"],
                                    reference_wholesale_cost_proxy_eur=rc,
                                    reference_consumer_cost_eur=consumer_ref,
                                    consumer_cost_saving_vs_reference_eur=consumer_ref-consumer_best if consumer_ref is not None and consumer_best is not None else None,
                                    wholesale_cost_proxy_saving_vs_reference_eur=rc-bc if rc is not None and bc is not None else None,
                                    additional_surplus_use_vs_reference_kwh=best["matched_district_surplus_kwh"]-reference["matched_district_surplus_kwh"],
                                    window_import_peak_difference_vs_reference_kw=best["window_peak_import_kw"]-reference["window_peak_import_kw"]))
    return results,candidates,as_of

def write(path,rows):
    fields=list(dict.fromkeys(k for r in rows for k in r))
    temp=path.with_suffix(".csv.tmp")
    with temp.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow({k:round(v,9) if isinstance(v,float) else v for k,v in row.items()})
    temp.replace(path)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--live",action="store_true",help="Use actual current UTC time.")
    mode.add_argument("--as-of",help="Explicit ISO timestamp with offset.")
    parser.add_argument("--deadline",help="Latest job completion, ISO timestamp with offset.")
    args=parser.parse_args()
    as_of=datetime.now(UTC) if args.live else timestamp(args.as_of) if args.as_of else None
    deadline=timestamp(args.deadline) if args.deadline else None
    rows,candidates,ref=plan(read(BASE/"noetsele_energy_balance_hourly.csv"),as_of,deadline)
    if not candidates:
        raise ValueError("No example job fits in the remaining forecast window.")
    write(BASE/"noetsele_energy_advice.csv",rows)
    write(BASE/"noetsele_energy_advice_candidates.csv",candidates)
    print("Mode:", "live" if args.live else "stored snapshot demonstration")
    print("Advice reference time (UTC):",ref.isoformat())
    print(f"Done: {len(rows)} recommendations/status records, {len(candidates)} candidate windows.")
    print("Central demand / 100% screened PV capacity (independent example jobs):")
    for r in rows:
        if r["demand_scenario"]!="central" or r["pv_capacity_fraction_pct"]!=100: continue
        if r["status"]!="available":
            print(r["appliance"],r["objective"],"no feasible window");continue
        cost=r["wholesale_energy_cost_proxy_eur"]
        print(f"  {r['appliance']} | {r['objective']} | {r['start_utc']} | "
              f"surplus {r['matched_district_surplus_pct']:.1f}% | wholesale proxy "
              + (f"EUR {cost:.2f}" if cost is not None else "unavailable")
              + " | consumer example " + (f"EUR {r['consumer_energy_cost_eur']:.2f}" if r["consumer_energy_cost_eur"] is not None else "unavailable"))
    print("Saved: noetsele_energy_advice.csv and noetsele_energy_advice_candidates.csv")
    print("Single-job independent schedules; consumer costs assume all job energy purchased at the EnergyZero example tariff, not a household bill. District PV match is separate.")

if __name__=="__main__":
    main()
