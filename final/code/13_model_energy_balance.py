"""Combine the stored 48-hour weather/PV/price snapshot with a demand reference.

Run outside QGIS: python -u final/code/13_model_energy_balance.py
Demand: mean 2023 E1A scenario for matching month, weekday and fixed CET hour.
PV: 0/25/50/100% uniform fractions of screened capacity, not observed adoption.
District-level hourly matching is an upper bound on simultaneous local use,
not physical household self-consumption or electrical network simulation.
"""
import csv
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

CET = timezone(timedelta(hours=1))
DEMANDS = ("low", "central", "high")
ADOPTIONS = (0, 25, 50, 100)
BASE = Path(__file__).resolve().parents[1] / "data/processed"

def read(name, base=BASE):
    with (base / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def stamp(value):
    t = datetime.fromisoformat(value)
    if t.utcoffset() != timedelta(0) or t.minute or t.second or t.microsecond:
        raise ValueError(f"Expected whole UTC hour: {value}")
    return t

def number(value, nonnegative=True):
    x = float(value)
    if not math.isfinite(x) or (nonnegative and x < 0):
        raise ValueError(f"Invalid value: {value}")
    return x

def key(t):
    t = t.astimezone(CET)
    return t.month, t.weekday(), t.hour

def profile(rows):
    groups = defaultdict(list)
    if len(rows) != 8760:
        raise ValueError("Expected 8760 demand reference hours (script 08).")
    start = datetime(2023, 1, 1, tzinfo=timezone.utc)
    for i, row in enumerate(rows):
        t = stamp(row["timestamp_utc"])
        if t != start + timedelta(hours=i):
            raise ValueError("Demand reference is not contiguous.")
        if row["boundary_proxy"] == "1":
            continue
        if row["boundary_proxy"] != "0":
            raise ValueError("Unrecognised boundary proxy flag.")
        v = tuple(number(row[f"demand_{s}_kwh"]) for s in DEMANDS)
        if not v[0] <= v[1] <= v[2]:
            raise ValueError("Demand scenarios out of order.")
        groups[key(t)].append(v)
    return {k: (tuple(math.fsum(v[i] for v in group)/len(group)
                      for i in range(len(DEMANDS))), len(group))
            for k, group in groups.items()}

def indexed(rows, retrieval_field):
    if len(rows) != 48:
        raise ValueError("Expected 48 rows in every forecast input.")
    result = {}
    retrieval = rows[0][retrieval_field]
    if datetime.fromisoformat(retrieval).utcoffset() != timedelta(0):
        raise ValueError("Expected UTC retrieval timestamp.")
    first = stamp(rows[0]["timestamp_utc"])
    for i, row in enumerate(rows):
        t = stamp(row["timestamp_utc"])
        if (row[retrieval_field] != retrieval or t != first + timedelta(hours=i)
                or stamp(row["interval_end_utc"]) != t + timedelta(hours=1)):
            raise ValueError("Inconsistent forecast timestamps.")
        result[t] = row
    return result, retrieval

def match(demand, generation, price):
    local = min(demand, generation)
    imported = max(demand-generation, 0)
    exported = max(generation-demand, 0)
    return (local, imported, exported,
            None if price is None else (imported-exported)*price)

def compute(demand_rows, weather_rows, pv_rows, price_rows):
    p = profile(demand_rows)
    weather, retrieved = indexed(weather_rows, "forecast_retrieved_utc")
    pv, pv_retrieved = indexed(pv_rows, "forecast_retrieved_utc")
    prices, price_retrieved = indexed(price_rows, "price_retrieved_utc")
    if pv_retrieved != retrieved or set(weather) != set(pv) or set(weather) != set(prices):
        raise ValueError("Forecast inputs refer to different windows; rerun 10–12 together.")
    if any(r["weather_retrieved_utc"] != retrieved for r in prices.values()):
        raise ValueError("Price CSV refers to a different weather snapshot.")
    result = []
    for t in weather:
        estimates, samples = p[key(t)]
        full_pv = number(pv[t]["generation_full_capacity_kwh"])
        pr = prices[t]
        status = pr["price_status"]
        n = int(pr["quarter_hours_available"])
        if status == "available" and n == 4:
            price = number(pr["day_ahead_eur_kwh"], False)
            if abs(price-number(pr["day_ahead_eur_mwh"], False)/1000) > 1e-8:
                raise ValueError("Price units disagree.")
        elif status == "unavailable" and 0 <= n < 4 and not pr["day_ahead_eur_kwh"] and not pr["day_ahead_eur_mwh"]:
            price = None
        else:
            raise ValueError("Inconsistent price status.")
        # Old committed snapshots intentionally contain no consumer fields.
        consumer_status=pr.get("consumer_price_status","unavailable")
        consumer_count=int(pr.get("consumer_quarter_hours_available",0))
        consumer_source=pr.get("consumer_price_source","")
        if consumer_status=="available" and consumer_count==4 and consumer_source:
            consumer=number(pr["consumer_eur_kwh"],False)
        elif consumer_status=="unavailable" and 0<=consumer_count<4 and not pr.get("consumer_eur_kwh") and not consumer_source:
            consumer=None
        else:
            raise ValueError("Inconsistent consumer price status.")
        for scenario, demand in zip(DEMANDS, estimates):
            for adoption in ADOPTIONS:
                generation = full_pv * adoption/100
                local, imported, exported, net_value = match(demand, generation, price)
                result.append(dict(
                    weather_retrieved_utc=retrieved, price_retrieved_utc=price_retrieved,
                    timestamp_utc=t.isoformat(), interval_end_utc=(t+timedelta(hours=1)).isoformat(),
                    demand_scenario=scenario, pv_capacity_fraction_pct=adoption,
                    reference_samples=samples, demand_kwh=demand, generation_kwh=generation,
                    district_matched_kwh=local, residual_import_kwh=imported,
                    residual_export_kwh=exported, net_generation_minus_demand_kwh=generation-demand,
                    price_status=status, day_ahead_eur_kwh=price,
                    consumer_price_status=consumer_status,consumer_eur_kwh=consumer,
                    consumer_price_source=consumer_source,
                    indicative_net_wholesale_cost_eur=net_value))
    return result

def summarize(rows):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["demand_scenario"], r["pv_capacity_fraction_pct"]].append(r)
    result = []
    for (scenario, adoption), group in grouped.items():
        total = lambda k: math.fsum(r[k] for r in group)
        priced = [r for r in group if r["price_status"] == "available"]
        d, g, m = (total(k) for k in ("demand_kwh", "generation_kwh", "district_matched_kwh"))
        result.append(dict(
            demand_scenario=scenario, pv_capacity_fraction_pct=adoption,
            hours=len(group), priced_hours=len(priced),
            consumer_priced_hours=sum(r["consumer_price_status"]=="available" for r in group),
            demand_kwh=d, generation_kwh=g, district_matched_kwh=m,
            residual_import_kwh=total("residual_import_kwh"),
            residual_export_kwh=total("residual_export_kwh"),
            demand_matched_pct=100*m/d if d else None,
            generation_matched_pct=100*m/g if g else None,
            peak_import_kw=max(r["residual_import_kwh"] for r in group),
            peak_export_kw=max(r["residual_export_kwh"] for r in group),
            priced_hours_net_wholesale_cost_eur=math.fsum(r["indicative_net_wholesale_cost_eur"] for r in priced) if priced else None))
    return result

def write(path, rows):
    temp = path.with_suffix(".csv.tmp")
    with temp.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:
            w.writerow({k: round(v, 9) if isinstance(v, float) else v for k,v in row.items()})
    temp.replace(path)

def main():
    rows = compute(read("noetsele_demand_hourly_2023.csv"),
                   read("noetsele_weather_forecast.csv"),
                   read("noetsele_pv_forecast_hourly.csv"),
                   read("noetsele_day_ahead_prices.csv"))
    summary = summarize(rows)
    write(BASE / "noetsele_energy_balance_hourly.csv", rows)
    write(BASE / "noetsele_energy_balance_summary.csv", summary)
    print(f"Done: {len(rows)} hourly scenario records; {len(summary)} scenarios.")
    print("Window (UTC):", rows[0]["timestamp_utc"], "to", rows[-1]["interval_end_utc"])
    print("Central demand scenario (48h):")
    for r in summary:
        if r["demand_scenario"] == "central":
            print(f"  {r['pv_capacity_fraction_pct']:3d}% capacity | demand {r['demand_kwh']/1000:.3f} MWh | "
                  f"PV {r['generation_kwh']/1000:.3f} MWh | "
                  f"import {r['residual_import_kwh']/1000:.3f} MWh | "
                  f"export {r['residual_export_kwh']/1000:.3f} MWh | "
                  f"demand matched {r['demand_matched_pct']:.1f}%")
    print(f"Prices: {summary[0]['priced_hours']} of 48 hours; wholesale value only for priced hours.")
    print(f"Consumer example prices: {summary[0]['consumer_priced_hours']} of 48 hours.")
    print("Saved: noetsele_energy_balance_hourly.csv and noetsele_energy_balance_summary.csv")
    print("Demand is a historical calendar reference, not measured or a trained forecast. "
          "Holiday and current temperature effects not modelled. No network constraints.")

if __name__ == "__main__":
    main()
