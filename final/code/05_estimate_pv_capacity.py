"""Screen rooftop PV capacity using 3DBAG LoD 2.2 roof metrics and BAG use.

Run in QGIS Python console editor with Noetsele.qgz open. No network needed.
This is a screening model, NOT a roof layout, structural check or verified
installation potential. Assumptions are intentionally simple and editable.
"""
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path
from qgis.core import QgsProject, QgsVectorLayer, QgsDistanceArea, QgsPointXY

# Model assumptions (not measurements)
PANEL_WP = 450
PANEL_AREA_M2 = 2.0
FLAT_MAX_SLOPE = 5.0
FLAT_USABLE_FRACTION = 0.45  # Includes indicative spacing and setbacks
PITCHED_USABLE_FRACTION = 0.65  # Includes indicative obstacles and setbacks
FLAT_INSTALL_TILT = 15.0
FLAT_INSTALL_AZIMUTH = 180.0  # South, clockwise from geographic north
MAX_PITCH = 60.0
NORTH_EXCLUDE_MIN_PITCH = 15.0
NORTH_HALF_WIDTH = 45.0
RESIDENTIAL = {"residential", "mixed_residential"}


def read_csv(path):
    with path.open(newline="", encoding="utf-8-sig") as src:
        return list(csv.DictReader(src))


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Save your Noetsele QGIS project first.")
    final = Path(project.fileName()).resolve().parents[2]
    base = final / "data/processed"
    usage = read_csv(base / "noetsele_building_use.csv")
    roofs = read_csv(base / "noetsele_roof_planes.csv")
    by_id = {r["bag_id"]: r for r in usage}
    if len(by_id) != len(usage):
        raise RuntimeError("Repeated building ID in BAG usage table")
    out_roofs = base / "noetsele_pv_roofs.csv"
    out_buildings = base / "noetsele_pv_buildings.csv"
    if out_roofs.exists() or out_buildings.exists():
        raise RuntimeError("Output already exists. Keep or rename it before rerunning.")
    layer = QgsVectorLayer(str(base / "noetsele_buildings.gpkg") +
                           "|layername=noetsele_buildings", "Buildings", "ogr")
    if not layer.isValid() or layer.crs().authid() != "EPSG:28992":
        raise RuntimeError("Need the building inventory in EPSG:28992.")
    # Bearing of grid north measured geodetically at each building.
    # Convert grid azimuth A to true azimuth by adding that bearing.
    d = QgsDistanceArea()
    d.setSourceCrs(layer.crs(), project.transformContext())
    d.setEllipsoid("WGS84")
    if not d.willUseEllipsoid():
        raise RuntimeError("Ellipsoidal bearing is unavailable.")
    correction = {}
    for f in layer.getFeatures():
        p = f.geometry().pointOnSurface().asPoint()
        gamma = math.degrees(d.bearing(QgsPointXY(p.x(), p.y()),
                                      QgsPointXY(p.x(), p.y()+100.0)))
        if not math.isfinite(gamma) or abs(gamma) > 5:
            raise RuntimeError("Unexpected grid convergence angle")
        correction[str(f["bag_id"])] = gamma
    if set(correction) != set(by_id):
        raise RuntimeError("Building GeoPackage and BAG usage table do not match.")

    counts = Counter()
    bstats = defaultdict(lambda: {"roof_area_m2": 0.0, "eligible_roof_area_m2": 0.0,
                                  "usable_roof_area_m2": 0.0, "panel_count": 0,
                                  "suitable_roof_count": 0, "roof_count": 0})
    roof_rows = []
    for row in roofs:
        bid = row["bag_id"]
        use = by_id[bid]["building_use"]
        area, slope = float(row["roof_area_m2"]), float(row["slope_deg"])
        if not math.isfinite(area) or area <= 0 or not 0 <= slope <= 90.01:
            raise RuntimeError("Invalid area/slope in roof table.")
        grid_az = row["azimuth_grid_deg"]
        az = (float(grid_az) + correction[bid]) % 360 if grid_az != "" else None
        flat = slope <= FLAT_MAX_SLOPE
        install_tilt = FLAT_INSTALL_TILT if flat else slope
        install_az = FLAT_INSTALL_AZIMUTH if flat else az
        north = az is not None and min(az, 360-az) <= NORTH_HALF_WIDTH
        fraction = FLAT_USABLE_FRACTION if flat else PITCHED_USABLE_FRACTION
        if use not in RESIDENTIAL:
            reason = "excluded_building_use"
        elif row["quality"] != "ok":
            reason = "excluded_geometry_quality"
        elif slope > MAX_PITCH:
            reason = "excluded_steep"
        elif not flat and az is None:
            reason = "excluded_missing_azimuth"
        elif north and slope >= NORTH_EXCLUDE_MIN_PITCH:
            reason = "excluded_north_facing"
        elif math.floor(area*fraction/PANEL_AREA_M2) < 1:
            reason = "excluded_small"
        else:
            reason = "eligible"
        usable = area*fraction if reason == "eligible" else 0.0
        panels = math.floor(usable/PANEL_AREA_M2)
        b = bstats[bid]
        b["roof_count"] += 1
        b["roof_area_m2"] += area
        if reason == "eligible":
            b["eligible_roof_area_m2"] += area
            b["usable_roof_area_m2"] += usable
            b["panel_count"] += panels
            b["suitable_roof_count"] += 1
        counts[reason] += 1
        roof_rows.append({
            **row, "building_use": use,
            "azimuth_true_deg": "" if az is None else round(az, 3),
            "grid_to_true_deg": round(correction[bid], 5),
            "screening_class": reason,
            "install_tilt_deg": round(install_tilt, 3),
            "install_azimuth_deg": "" if install_az is None else round(install_az, 3),
            "usable_fraction": fraction if reason == "eligible" else 0.0,
            "usable_area_m2": round(usable, 4), "panel_count": panels,
            "capacity_kwp": round(panels * PANEL_WP / 1000, 3),
        })
    building_rows = []
    for bid, u in sorted(by_id.items()):
        b = bstats[bid]
        building_rows.append({
            "bag_id": bid, "building_use": u["building_use"],
            "allocated_dwelling_count": u["allocated_dwelling_count"],
            **{k: round(v, 3) if isinstance(v, float) else v for k,v in b.items()},
            "capacity_kwp": round(b["panel_count"] * PANEL_WP / 1000, 3),
        })
    write_csv(out_roofs, list(roof_rows[0].keys()), roof_rows)
    write_csv(out_buildings, list(building_rows[0].keys()), building_rows)
    residential = [r for r in building_rows if r["building_use"] in RESIDENTIAL]
    n_panels = sum(r["panel_count"] for r in residential)
    eligible = sum(r["panel_count"] > 0 for r in residential)
    print("Roof screening classes:", dict(counts))
    print("Residential/mixed buildings:", len(residential))
    print("Residential/mixed buildings with estimated PV potential:", eligible)
    print("Residential roof area m2:", round(sum(r["roof_area_m2"] for r in residential), 1))
    print("Estimated usable area m2:", round(sum(r["usable_roof_area_m2"] for r in residential), 1))
    print("Estimated panels:", n_panels)
    print("Estimated capacity kWp:", round(n_panels*PANEL_WP/1000, 2))
    print("Grid-to-true correction range deg:", round(min(correction.values()), 4),
          round(max(correction.values()), 4))
    print("Saved:", out_roofs.name, "and", out_buildings.name)
    print("No shadow, structure, existing panels or exact panel packing modelled.")


main()
