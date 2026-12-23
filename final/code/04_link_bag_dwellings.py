"""Join local BAG building and dwelling records to the 3DBAG inventory.

Run from QGIS Python console, select folder with bag_pand.geojson and
bag_verblijfsobject.geojson. No network required. Outputs one record per
selected building (including unknown/missing matches). Raw address records
are not copied. Dwelling counts are unique across the selected buildings;
multi-building dwellings are assigned to the lowest selected BAG ID for
demand accounting, while all linked buildings retain residential status.
This deterministic allocation is a provisional modelling assumption.
"""
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from qgis.PyQt.QtWidgets import QFileDialog
from qgis.core import QgsProject, QgsVectorLayer

KEY_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|(?<!\d)\d{16}(?!\d)", re.I)
ACTIVE_VBO = {"verblijfsobject in gebruik", "verblijfsobject in gebruik (niet ingemeten)",
              "verbouwing verblijfsobject"}


def keys(value):
    """Recognize UUIDs and BAG IDs in strings, hrefs or nested relation arrays."""
    if isinstance(value, dict):
        return set().union(*(keys(v) for v in value.values())) if value else set()
    if isinstance(value, (list, tuple)):
        return set().union(*(keys(v) for v in value)) if value else set()
    return {s.lower() for s in KEY_PATTERN.findall(str(value or ""))}


def bag_key(value):
    ids = {x for x in keys(value) if x.isdigit() and len(x) == 16}
    if len(ids) != 1:
        raise ValueError("Expected one 16-digit BAG identifier: " + str(value))
    return ids.pop()


def has_residential(value):
    return "woonfunctie" in str(value or "").casefold()


def load(path):
    with path.open(encoding="utf-8-sig") as src:
        data = json.load(src)
    if data.get("type") != "FeatureCollection":
        raise RuntimeError("Not a GeoJSON FeatureCollection: " + path.name)
    return data["features"]


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Open Noetsele.qgz first.")
    final = Path(project.fileName()).resolve().parents[2]
    base = final / "data/processed"
    buildings = QgsVectorLayer(str(base / "noetsele_buildings.gpkg") +
                               "|layername=noetsele_buildings", "Buildings", "ogr")
    if not buildings.isValid():
        raise RuntimeError("Building inventory unavailable.")
    selected = {bag_key(f["bag_id"]): str(f["bag_id"]) for f in buildings.getFeatures()}
    if not selected or len(selected) != buildings.featureCount():
        raise RuntimeError("Building IDs missing or duplicated.")
    folder = QFileDialog.getExistingDirectory(None, "Select local BAG folder")
    if not folder:
        return
    folder = Path(folder)
    pands = load(folder / "bag_pand.geojson")
    vbos = load(folder / "bag_verblijfsobject.geojson")
    output = base / "noetsele_building_use.csv"
    if output.exists():
        raise RuntimeError("Output already exists; keep or rename it before rerunning.")

    pand_by_id = {}
    pand_alias = defaultdict(set)
    reverse = defaultdict(set)
    for f in pands:
        p = f.get("properties", {})
        bid = bag_key(p.get("identificatie"))
        if bid in pand_by_id:
            raise RuntimeError("Duplicate BAG pand ID: " + bid)
        pand_by_id[bid] = p
        for alias in keys([f.get("id"), p.get("identificatie")]):
            pand_alias[alias].add(bid)
        for alias in keys([p.get("verblijfsobject.href"), p.get("verblijfsobject")]):
            reverse[alias].add(bid)
    matched = set(selected) & set(pand_by_id)
    print(f"Selected buildings matched in BAG: {len(matched)} / {len(selected)}")

    linked = defaultdict(set)
    allocated = defaultdict(set)
    allocated_area = defaultdict(float)
    missing_area = defaultdict(int)
    active_other = defaultdict(set)
    mixed = set()
    status_counter = Counter()
    seen_vbos = set()
    unresolved_residential = 0
    residential_total_linked = 0
    multi = 0
    boundary_multi = 0
    residential_all = 0
    for f in vbos:
        p = f.get("properties", {})
        vid = bag_key(p.get("identificatie"))
        if vid in seen_vbos:
            raise RuntimeError("Duplicate verblijfsobject ID")
        seen_vbos.add(vid)
        status = str(p.get("status", "")).strip().casefold()
        status_counter[status] += 1
        if status not in ACTIVE_VBO:
            continue
        direct = set()
        for alias in keys([p.get("pand.href"), p.get("pand")]):
            direct.update(pand_alias.get(alias, set()))
            if alias.isdigit() and len(alias) == 16 and alias in pand_by_id:
                direct.add(alias)
        back = set()
        for alias in keys([f.get("id"), p.get("identificatie")]):
            back.update(reverse.get(alias, set()))
        all_links = direct | back
        in_area = sorted(all_links & matched)
        residential = has_residential(p.get("gebruiksdoel"))
        if residential:
            residential_all += 1
            if not all_links:
                unresolved_residential += 1
            if not in_area:
                continue
            residential_total_linked += 1
            if len(all_links) > 1:
                multi += 1
            if all_links - matched:
                boundary_multi += 1
            for bid in in_area:
                linked[bid].add(vid)
            primary = in_area[0]
            allocated[primary].add(vid)
            area = p.get("oppervlakte")
            try:
                area = float(area)
                if area <= 0:
                    raise ValueError()
                allocated_area[primary] += area
            except (TypeError, ValueError):
                missing_area[primary] += 1
            # Mixed-purpose units still count once as a dwelling, not as multiple objects.
            if re.search(r"(?:bijeenkomst|cel|gezondheidszorg|industrie|kantoor|logies|onderwijs|sport|winkel|overige gebruiks)functie", str(p.get("gebruiksdoel", "")).casefold()):
                mixed.update(in_area)
        else:
            for bid in in_area:
                active_other[bid].add(vid)
    print("VBO statuses:", dict(status_counter))
    print("Active residential objects in downloaded area:", residential_all)
    print("Active residential objects with no resolved building link:", unresolved_residential)
    print("Unique active residential objects linked to selected buildings:", residential_total_linked)
    print("Residential objects linked to multiple buildings:", multi)
    print("Residential objects also linked outside selected inventory:", boundary_multi)
    if not matched or not residential_total_linked:
        raise RuntimeError("No matching residential buildings; inspect BAG keys/statuses.")
    rows = []
    counts = Counter()
    for bid, original in sorted(selected.items()):
        p = pand_by_id.get(bid)
        if p is None:
            category = "unknown_missing_bag"
        elif linked[bid]:
            category = "mixed_residential" if active_other[bid] or bid in mixed else "residential"
        elif has_residential(p.get("gebruiksdoel")):
            category = "unknown_unresolved_residential"
        elif active_other[bid]:
            category = "non_residential"
        elif p.get("aantal_verblijfsobjecten") in (0, "0"):
            category = "no_verblijfsobject"
        else:
            category = "unknown_no_active_vbo"
        counts[category] += 1
        rows.append([original, category, int(p is not None),
                     len(linked[bid]), len(allocated[bid]),
                     round(allocated_area[bid], 2), missing_area[bid],
                     len(active_other[bid]),
                     p.get("bouwjaar", "") if p else "",
                     p.get("status", "") if p else ""])
    if sum(len(v) for v in allocated.values()) != residential_total_linked:
        raise RuntimeError("Unique dwelling count mismatch.")
    with output.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.writer(dst)
        writer.writerow(["bag_id", "building_use", "bag_matched", "linked_dwelling_count",
                         "allocated_dwelling_count", "allocated_dwelling_floor_m2",
                         "allocated_dwelling_missing_area_count", "other_active_vbo_count",
                         "construction_year", "bag_status"])
        writer.writerows(rows)
    print("Building classification:", dict(counts))
    print("Saved:", output.name, "| rows:", len(rows))
    print("Dwelling counts are allocated once. Check unknown categories and compare against CBS.")


main()
