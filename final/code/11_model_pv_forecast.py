"""Estimate 48-hour rooftop PV generation from the Open-Meteo weather snapshot.

Run after 10_fetch_weather_forecast.py, outside QGIS. Python standard library.
Full screened capacity scenario, not installed PV or observed generation.
Uses the same 15-degree tilt / 45-degree true-north azimuth grouping as script 07.
"""
import calendar
import csv
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

LAT, LON = 52.3585948, 6.45786997
LOSS = 0.14
ALBEDO = 0.20
NOCT = 45.0  # assumed nominal operating cell temperature at 800 W/m2 and 20 C
TEMP_COEFF = -0.004  # assumed per degree Celsius
SAMPLES = 12  # five-minute midpoint samples, solar geometry only
HORIZON = 48


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def write_csv(path, columns, rows):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(rows)
    tmp.replace(path)


def group_key(tilt, az):
    if not (math.isfinite(tilt) and math.isfinite(az) and 0 <= tilt <= 90):
        raise ValueError("Invalid panel orientation")
    return (int(math.floor(tilt/15 + 0.5)*15),
            int(math.floor((az % 360)/45 + 0.5)*45) % 360)


def name(g):
    return f"tilt{g[0]:02d}_az{g[1]:03d}"


def capacity_groups(roofs, buildings):
    expected = {r["bag_id"]: float(r["capacity_kwp"]) for r in buildings}
    if not expected or len(expected) != len(buildings):
        raise ValueError("Empty inventory or duplicate building IDs.")
    if any(not math.isfinite(v) or v < 0 for v in expected.values()):
        raise ValueError("Invalid building capacity.")
    by_building = defaultdict(lambda: defaultdict(float))
    group_total = defaultdict(float)
    for r in roofs:
        bid = r["bag_id"]
        cap = float(r["capacity_kwp"])
        if bid not in expected or not math.isfinite(cap) or cap < 0:
            raise ValueError("Unknown building or invalid roof capacity.")
        if cap == 0:
            continue
        if r["screening_class"] != "eligible":
            raise ValueError("Positive capacity on ineligible roof.")
        g = group_key(float(r["install_tilt_deg"]), float(r["install_azimuth_deg"]))
        by_building[bid][g] += cap
        group_total[g] += cap
    if not group_total:
        raise ValueError("No screened PV capacity.")
    for bid, value in expected.items():
        if abs(sum(by_building[bid].values())-value) > 0.002:
            raise ValueError("Roof and building capacity mismatch: " + bid)
    return expected, by_building, dict(group_total)


def solar_vector(stamp):
    """Approximate geometric sun direction (east, north, up), NOAA equations."""
    day = stamp.timetuple().tm_yday
    hour = stamp.hour + stamp.minute/60 + stamp.second/3600
    gamma = 2*math.pi/(366 if calendar.isleap(stamp.year) else 365) * (day-1+(hour-12)/24)
    eq = 229.18*(0.000075+0.001868*math.cos(gamma)-0.032077*math.sin(gamma)
                 -0.014615*math.cos(2*gamma)-0.040849*math.sin(2*gamma))
    decl = (0.006918-0.399912*math.cos(gamma)+0.070257*math.sin(gamma)
            -0.006758*math.cos(2*gamma)+0.000907*math.sin(2*gamma)
            -0.002697*math.cos(3*gamma)+0.00148*math.sin(3*gamma))
    ha = math.radians(((hour*60+eq+4*LON) % 1440)/4-180)
    lat = math.radians(LAT)
    return (-math.cos(decl)*math.sin(ha),
            math.sin(decl)*math.cos(lat)-math.cos(decl)*math.cos(ha)*math.sin(lat),
            math.sin(decl)*math.sin(lat)+math.cos(decl)*math.cos(ha)*math.cos(lat))


def daylight_vectors(start):
    vectors = [solar_vector(start + timedelta(minutes=(i+0.5)*60/SAMPLES))
               for i in range(SAMPLES)]
    return [v for v in vectors if v[2] > 0]


def plane_irradiance(g, ghi, dni, dhi, vectors):
    """Isotropic sky + ground reflection + approximate direct beam.
    DNI is a whole-hour average. Use the mean incidence over sunlit
    samples (not another daylight fraction) to approximate the hourly beam.
    """
    if ghi <= 0 and dni <= 0 and dhi <= 0:
        return 0.0
    tilt, az = map(math.radians, g)
    if g[0] == 0:
        return ghi  # horizontal surface uses supplied GHI
    c = math.cos(tilt)
    normal = (math.sin(tilt)*math.sin(az), math.sin(tilt)*math.cos(az), c)
    incidence = [max(0.0, sum(a*b for a,b in zip(v,normal))) for v in vectors]
    beam = dni * sum(incidence)/len(incidence) if incidence else 0.0
    sky = dhi * (1+c)/2
    ground = ghi * ALBEDO * (1-c)/2
    return max(0.0, beam + sky + ground)


def specific_yield(poa, ambient):
    """Approximate AC kWh per kWp over one hour; not a calibrated inverter model."""
    cell = ambient + (NOCT-20)/800*poa
    factor = max(0.0, 1 + TEMP_COEFF*(cell-25))
    kw_per_kwp = poa/1000*factor*(1-LOSS)
    return min(1.0, max(0.0, kw_per_kwp))  # assumed AC rating equals DC nameplate


def validate_weather(rows, meta):
    if len(rows) != HORIZON:
        raise ValueError("Expected 48 weather intervals.")
    if meta.get("source") != "Open-Meteo":
        raise ValueError("Unexpected weather source.")
    if abs(float(meta["requested_latitude"])-LAT)>1e-6 or abs(float(meta["requested_longitude"])-LON)>1e-6:
        raise ValueError("Weather forecast location differs from study area.")
    retrieve = meta["retrieved_utc"]
    previous_end = None
    data = []
    for r in rows:
        start = datetime.fromisoformat(r["timestamp_utc"])
        end = datetime.fromisoformat(r["interval_end_utc"])
        if (start.utcoffset() != timedelta(0) or end.utcoffset() != timedelta(0)
                or end-start != timedelta(hours=1) or start.minute or start.second or start.microsecond):
            raise ValueError("Expected complete UTC hourly intervals.")
        if previous_end is not None and previous_end != start:
            raise ValueError("Nonconsecutive forecast hours.")
        previous_end = end
        if r["forecast_retrieved_utc"] != retrieve:
            raise ValueError("Weather CSV and JSON snapshots do not match.")
        vals = [float(r[k]) for k in ("temperature_2m_start_c", "ghi_w_m2", "dni_w_m2", "dhi_w_m2")]
        if any(not math.isfinite(v) for v in vals) or any(v<0 for v in vals[1:]):
            raise ValueError("Missing or invalid forecast variables.")
        data.append((start,end,*vals))
    if (data[0][0] != datetime.fromisoformat(meta["forecast_start_utc"])
            or data[-1][1] != datetime.fromisoformat(meta["forecast_end_utc"])):
        raise ValueError("Weather CSV and JSON coverage differ.")
    return retrieve,data


def model(data, retrieve, group_total, expected, by_building):
    hourly, group_rows = [], []
    group_energy = defaultdict(float)
    for start,end,ambient,ghi,dni,dhi in data:
        vectors = daylight_vectors(start)
        energies = []
        for g, cap in sorted(group_total.items()):
            poa = plane_irradiance(g,ghi,dni,dhi,vectors)
            kwh_per_kwp = specific_yield(poa,ambient)
            energy = cap * kwh_per_kwp
            group_energy[g] += kwh_per_kwp
            energies.append(energy)
            group_rows.append([retrieve,start.isoformat(),name(g),*g,round(cap,3),
                               round(poa,4),round(kwh_per_kwp,9),round(energy,6)])
        hourly.append([retrieve,start.isoformat(),end.isoformat(),ghi,ambient,round(math.fsum(energies),6)])
    building_rows = [[retrieve,bid,round(cap,3),
                      round(math.fsum(c*group_energy[g] for g,c in by_building[bid].items()),6)]
                     for bid,cap in sorted(expected.items())]
    if not math.isclose(math.fsum(r[3] for r in building_rows),math.fsum(r[5] for r in hourly),abs_tol=0.01):
        raise ValueError("District and building forecast totals disagree.")
    return hourly,group_rows,building_rows


def main():
    base = Path(__file__).resolve().parents[1] / "data/processed"
    expected, by_building, group_total = capacity_groups(
        read_csv(base/"noetsele_pv_roofs.csv"),read_csv(base/"noetsele_pv_buildings.csv"))
    meta = json.loads((base/"noetsele_weather_forecast.json").read_text(encoding="utf-8"))
    retrieve,data = validate_weather(read_csv(base/"noetsele_weather_forecast.csv"),meta)
    if data[0][0] < datetime.now(timezone.utc):
        print("Note: stored forecast has already started; reproducible snapshot, not a fresh forecast.")
    hourly,group_rows,building_rows = model(data,retrieve,group_total,expected,by_building)
    paths = [base/"noetsele_pv_forecast_hourly.csv",base/"noetsele_pv_forecast_groups.csv",
             base/"noetsele_pv_forecast_buildings.csv"]
    write_csv(paths[0],["forecast_retrieved_utc","timestamp_utc","interval_end_utc","ghi_w_m2",
                        "temperature_2m_start_c","generation_full_capacity_kwh"],hourly)
    write_csv(paths[1],["forecast_retrieved_utc","timestamp_utc","group","tilt_deg","azimuth_true_deg",
                        "capacity_kwp","poa_w_m2","generation_kwh_per_kwp","generation_kwh"],group_rows)
    write_csv(paths[2],["forecast_retrieved_utc","bag_id","capacity_kwp","generation_48h_kwh"],building_rows)
    cap = math.fsum(group_total.values())
    print(f"Done: {len(hourly)} hours, {len(group_total)} orientation groups, {len(expected)} buildings.")
    print("Forecast retrieved UTC:",retrieve)
    print("Full screened capacity (kWp):",round(cap,3))
    print("48h forecast generation (MWh):",round(math.fsum(r[5] for r in hourly)/1000,3))
    for j in range(2):
        chunk=hourly[j*24:(j+1)*24]
        print(f"24h block {j+1}: {math.fsum(r[5] for r in chunk)/1000:.3f} MWh")
    peak=max(hourly,key=lambda r:r[5])
    print("Peak forecast hourly power (kW):",round(peak[5],2),"at",peak[1])
    for p in paths:
        print("Saved:",p.name)
    print("Full screened-capacity forecast; no observed installed PV, local shading or calibrated inverter model.")


if __name__ == "__main__":
    main()
