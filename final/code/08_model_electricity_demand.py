"""Build a 2023 residential electricity demand scenario in QGIS.

Run from the QGIS Python console editor with Noetsele.qgz open. Select the
original Energiedatawijzer 2023 v1.02 electricity profile CSV. No PVGIS or
third-party Python packages required. Outputs are estimates, not meter data.
"""
import csv
import hashlib
import math
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

YEAR = 2023
CATEGORY = "E1A"
N_HOURS = 8760
CET = timezone(timedelta(hours=1))  # fixed winter time, NOT Europe/Amsterdam
UTC_START = datetime(YEAR, 1, 1, tzinfo=timezone.utc)
# Illustrative self-consumption correction relative to CBS grid delivery.
# Neither the central uplift nor the range is observed or a confidence interval.
UPLIFTS = (0.0, 0.20, 0.40)
NEIGHBOURHOODS = ("Noetsele I", "Noetsele II en III")
OUTPUTS = ("noetsele_demand_buildings_2023.csv",
           "noetsele_demand_neighbourhoods_2023.csv",
           "noetsele_demand_hourly_2023.csv")


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path, columns, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)


def read_hourly_profile(path):
    """Sum four quarter-hour fractions; label by UTC interval START.

    Source calendar is fixed UTC+1: 2022-12-31 23:00 UTC through
    2023-12-31 22:00 UTC inclusive (hour starts). Move the first hour
    fraction to the final UTC hour as an explicit cyclic boundary proxy,
    preserving annual energy and aligning with PVGIS's UTC calendar year.
    """
    with path.open(newline="", encoding="ascii") as f:
        rows = list(csv.reader(f))
    if len(rows) < 6 or rows[2][2] != "Categoriecode":
        raise ValueError("Not the expected electricity profile CSV.")
    j = rows[2].index(CATEGORY)
    if rows[0][j] != "1.02_" + CATEGORY or rows[1][j] != str(YEAR):
        raise ValueError("Expected 2023 v1.02 E1A profile.")
    data = rows[6:]
    if len(data) != N_HOURS * 4:
        raise ValueError(f"Expected {N_HOURS * 4} quarter-hours, got {len(data)}.")
    weights = defaultdict(float)
    counts = Counter()
    start_cet = datetime(YEAR, 1, 1, tzinfo=CET)
    for i, row in enumerate(data):
        end = datetime.strptime(row[0], "%d-%m-%Y %H:%M").replace(tzinfo=CET)
        if end != start_cet + timedelta(minutes=15*(i+1)):
            raise ValueError(f"Unexpected interval end on data row {i+1}.")
        start = (end - timedelta(minutes=15)).astimezone(timezone.utc)
        hour = start.replace(minute=0)
        value = float(row[j])
        if not math.isfinite(value) or value < 0:
            raise ValueError("Negative or invalid profile fraction.")
        weights[hour] += value
        counts[hour] += 1
    if len(weights) != N_HOURS or any(n != 4 for n in counts.values()):
        raise ValueError("Incomplete hourly profile.")
    total = math.fsum(weights.values())
    if not math.isclose(total, 1.0, abs_tol=0.0001):
        raise ValueError(f"Unexpected sum of annual fractions: {total}")
    final_hour = UTC_START + timedelta(hours=N_HOURS-1)
    prior_hour = UTC_START - timedelta(hours=1)
    if prior_hour not in weights or final_hour in weights:
        raise ValueError("Unexpected CET-to-UTC boundary.")
    weights[final_hour] = weights.pop(prior_hour)
    result = [(UTC_START+timedelta(hours=i), weights[UTC_START+timedelta(hours=i)]/total)
              for i in range(N_HOURS)]
    if not math.isclose(math.fsum(w for _, w in result), 1.0, abs_tol=1e-12):
        raise ValueError("Normalized annual fractions do not sum to one.")
    print(f"Profile: {CATEGORY}, {len(data)} quarter-hours, {len(result)} UTC hours")
    print(f"Original fraction sum: {total:.8f}; normalized to 1.0")
    print("Final UTC hour is a cyclic boundary proxy (one hour; annual energy conserved).")
    print("Original profile SHA256:", hashlib.sha256(path.read_bytes()).hexdigest())
    return result


def read_benchmarks(path):
    rows = read_csv(path)
    result = {}
    for row in rows:
        name = row["neighbourhood"]
        if (name not in NEIGHBOURHOODS or name in result or
                row["reference_year"] != str(YEAR) or row["source_table"] != "85999NED"):
            raise ValueError("Unexpected CBS benchmark record.")
        gross = float(row["mean_grid_delivery_kwh_per_dwelling"])
        net = float(row["mean_net_grid_delivery_kwh_per_dwelling"])
        if not (math.isfinite(gross) and math.isfinite(net) and 0 <= net <= gross and gross > 0):
            raise ValueError("Invalid CBS benchmark value.")
        result[name] = (gross, net)
    if set(result) != set(NEIGHBOURHOODS):
        raise ValueError("Missing CBS neighbourhood benchmark.")
    return result


def spatial_assignments(base, project):
    from qgis.core import QgsVectorLayer, QgsGeometry, QgsCoordinateTransform
    regions = QgsVectorLayer(str(base / "noetsele_boundaries.gpkg"), "Noetsele neighbourhoods", "ogr")
    buildings = QgsVectorLayer(str(base / "noetsele_buildings.gpkg") +
                               "|layername=noetsele_buildings", "Buildings", "ogr")
    if not regions.isValid() or not buildings.isValid():
        raise RuntimeError("Cannot open neighbourhood or building GeoPackage.")
    if not regions.crs().isValid() or not buildings.crs().isValid():
        raise RuntimeError("Missing CRS.")
    # Detect the exact neighbourhood names without relying on a CBS field alias.
    geometries = {}
    transform = QgsCoordinateTransform(regions.crs(), buildings.crs(), project)
    for f in regions.getFeatures():
        names = {str(v).strip() for v in f.attributes()} & set(NEIGHBOURHOODS)
        if len(names) != 1:
            raise RuntimeError("Cannot uniquely identify a Noetsele neighbourhood in the boundary layer.")
        name = names.pop()
        g = QgsGeometry(f.geometry())
        if regions.crs() != buildings.crs():
            g.transform(transform)
        if g.isEmpty() or not g.isGeosValid():
            raise RuntimeError("Invalid neighbourhood geometry: " + name)
        geometries.setdefault(name, []).append(g)
    if set(geometries) != set(NEIGHBOURHOODS):
        raise RuntimeError("Expected both Noetsele neighbourhoods.")
    geometries = {k: QgsGeometry.unaryUnion(v) for k, v in geometries.items()}
    result = {}
    for f in buildings.getFeatures():
        bid = str(f["bag_id"]).strip()
        if not bid or bid in result:
            raise RuntimeError("Missing or duplicate BAG geometry ID.")
        point = f.geometry().pointOnSurface()
        matches = [k for k, g in geometries.items() if g.intersects(point)]
        if len(matches) != 1:
            raise RuntimeError(f"Building {bid} has {len(matches)} neighbourhood matches; inspect boundary.")
        result[bid] = matches[0]
    return result


def model(building_rows, assignments, benchmarks, profile):
    # Use allocated (not linked) counts to avoid counting a dwelling twice.
    seen = set()
    dwelling_counts = Counter()
    annual = Counter()
    buildings = []
    for row in building_rows:
        bid = row["bag_id"]
        if bid not in assignments or bid in seen:
            raise ValueError("Missing or duplicate building ID: " + bid)
        seen.add(bid)
        n = int(row["allocated_dwelling_count"])
        if n < 0:
            raise ValueError("Negative allocated dwelling count.")
        name = assignments[bid]
        if name not in benchmarks:
            raise ValueError("Unknown neighbourhood: " + name)
        reference = n * benchmarks[name][0]
        dwelling_counts[name] += n
        annual[name] += reference
        buildings.append([bid, name, row["building_use"], n, reference,
                          *[round(reference*(1+u), 4) for u in UPLIFTS]])
    if seen != set(assignments):
        raise ValueError("Geometry and building-use tables do not have matching IDs.")
    if set(dwelling_counts) != set(NEIGHBOURHOODS) or any(dwelling_counts[k] <= 0 for k in NEIGHBOURHOODS):
        raise ValueError("Incomplete neighbourhood dwelling allocation.")
    total = sum(annual.values())
    if not math.isclose(math.fsum(r[4] for r in buildings), total):
        raise ValueError("Building and neighbourhood totals disagree.")
    hourly = []
    for i, (stamp, weight) in enumerate(profile):
        hourly.append([stamp.isoformat(), round(weight, 12), int(i==N_HOURS-1),
                       *[round(annual[k]*weight, 6) for k in NEIGHBOURHOODS],
                       *[round(total*(1+u)*weight, 6) for u in UPLIFTS]])
    for idx, uplift in enumerate(UPLIFTS, 5):
        if not math.isclose(sum(row[idx] for row in hourly), total*(1+uplift), abs_tol=0.01):
            raise ValueError("Hourly energy does not match annual scenario.")
    summary = [[k, dwelling_counts[k], *benchmarks[k], annual[k],
                *[round(annual[k]*(1+u),4) for u in UPLIFTS]] for k in NEIGHBOURHOODS]
    return buildings, summary, hourly


def main():
    from qgis.core import QgsProject
    from qgis.PyQt.QtWidgets import QFileDialog
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Open and save Noetsele.qgz first.")
    base = Path(project.fileName()).resolve().parents[2] / "data/processed"
    if any((base / p).exists() for p in OUTPUTS):
        raise RuntimeError("One or more output files already exist. Move them aside to rerun.")
    file, _ = QFileDialog.getOpenFileName(None, "Select original 2023 electricity profile v1.02 CSV", "", "CSV (*.csv)")
    if not file:
        print("Cancelled.")
        return
    profile = read_hourly_profile(Path(file))
    benchmarks = read_benchmarks(base / "noetsele_cbs_electricity_2023.csv")
    assignments = spatial_assignments(base, project)
    buildings, summary, hourly = model(read_csv(base / "noetsele_building_use.csv"),
                                       assignments, benchmarks, profile)
    scenarios = ["demand_low_kwh", "demand_central_kwh", "demand_high_kwh"]
    write_csv(base / OUTPUTS[0], ["bag_id", "neighbourhood", "building_use", "allocated_dwelling_count",
                                 "grid_delivery_reference_kwh", *scenarios], buildings)
    write_csv(base / OUTPUTS[1], ["neighbourhood", "allocated_dwelling_count",
                                 "cbs_mean_grid_delivery_kwh", "cbs_mean_net_grid_delivery_kwh",
                                 "grid_delivery_reference_kwh", *scenarios], summary)
    write_csv(base / OUTPUTS[2], ["timestamp_utc", "profile_fraction", "boundary_proxy",
                                 "noetsele_i_grid_delivery_reference_kwh", "noetsele_ii_iii_grid_delivery_reference_kwh",
                                 *scenarios], hourly)
    print(f"Done: {len(buildings)} buildings, {sum(r[1] for r in summary)} allocated dwellings.")
    for r in summary:
        print(f"{r[0]}: {r[1]} dwellings, grid-delivery reference {r[4]/1000:.2f} MWh/year")
    print("District demand scenarios (0%, 20%, 40% illustrative uplift):")
    for j in range(5, 8):
        print(f"  {scenarios[j-5]}: {sum(r[j] for r in summary)/1000:.2f} MWh/year; peak {max(r[j] for r in hourly):.2f} kW hourly average")
    for p in OUTPUTS:
        print("Saved:", p)
    print("Residential scenario using the common E1A shape, not measured 2023 total consumption.")


if __name__ == "__main__":
    main()
