"""Extract LoD 2.2 roof-plane metrics from local 3DBAG CityJSON tiles.

Run in the QGIS Python console editor with Noetsele.qgz open. Select the
directory containing the CityJSON tiles (.city.json or .city.json.gz).
Produces a roof CSV and a per-building coverage/quality CSV; both use
the BAG IDs in noetsele_buildings.gpkg. No raw files are uploaded.
"""
import csv
import gzip
import json
import math
import re
from pathlib import Path
from qgis.PyQt.QtWidgets import QFileDialog
from qgis.core import QgsProject, QgsVectorLayer


def building_key(value):
    """Match full BAG IDs or the 16-digit BAG suffix, preserving leading zeros."""
    match = re.fullmatch(r"(?:NL\.IMBAG\.Pand\.)?(\d{16})", str(value).strip())
    return match.group(1) if match else str(value).strip()


def surface_pairs(boundaries, values):
    """Walk CityJSON semantic indices and their corresponding polygon rings."""
    if isinstance(values, list):
        if not isinstance(boundaries, list) or len(boundaries) != len(values):
            raise ValueError("CityJSON boundaries and semantics do not match")
        for b, v in zip(boundaries, values):
            yield from surface_pairs(b, v)
    elif values is not None:
        if not isinstance(values, int):
            raise ValueError("Invalid semantic index")
        yield boundaries, values


def ring_vector(points):
    """Twice the oriented area vector, using local coordinates for stability."""
    x0, y0, z0 = points[0]
    local = [(x-x0, y-y0, z-z0) for x,y,z in points]
    vector = [0.0, 0.0, 0.0]
    for a, b in zip(local, local[1:] + local[:1]):
        vector[0] += a[1]*b[2] - a[2]*b[1]
        vector[1] += a[2]*b[0] - a[0]*b[2]
        vector[2] += a[0]*b[1] - a[1]*b[0]
    return vector


def roof_metrics(rings):
    """Area in m², slope from horizontal, azimuth clockwise from RD grid north.
    Holes are subtracted and flat roofs have no intrinsic azimuth.
    Nonplanar polygons are flagged: their vector area is an approximation.
    """
    if not rings or any(len(r) < 3 for r in rings):
        raise ValueError("Roof ring contains fewer than three vertices")
    if not all(math.isfinite(c) for ring in rings for p in ring for c in p):
        raise ValueError("Non-finite roof coordinates")
    n = ring_vector(rings[0])
    length = math.hypot(*n)
    if length <= 1e-8:
        raise ValueError("Degenerate surface")
    unit = [v / length for v in n]
    hole_area = sum(abs(sum(a*b for a,b in zip(ring_vector(r), unit))) / 2
                    for r in rings[1:])
    area = length / 2 - hole_area
    if area <= 1e-8:
        raise ValueError("Nonpositive net roof area")
    if unit[2] < 0:
        unit = [-v for v in unit]
    slope = math.degrees(math.atan2(math.hypot(unit[0], unit[1]), unit[2]))
    azimuth = (math.degrees(math.atan2(unit[0], unit[1])) % 360
               if slope > 0.1 else None)
    origin = rings[0][0]
    departure = max(abs(sum((p[i]-origin[i])*unit[i] for i in range(3)))
                    for ring in rings for p in ring)
    return area, slope, azimuth, departure


def read_tile(path):
    # HTTP clients may decompress a download while retaining its .gz suffix.
    # Detect actual gzip bytes rather than relying on the filename.
    with path.open("rb") as stream:
        gzip_magic = stream.read(2) == b"\x1f\x8b"
    opener = gzip.open if gzip_magic else open
    if path.name.endswith(".gz") and not gzip_magic:
        print(f"{path.name}: reading uncompressed JSON despite .gz extension")
    with opener(path, "rt", encoding="utf-8-sig") as src:
        doc = json.load(src)
    if doc.get("type") != "CityJSON":
        raise ValueError("Expected standard CityJSON document: " + path.name)
    reference = str(doc.get("metadata", {}).get("referenceSystem", ""))
    if reference and not any(code in reference for code in ("7415", "28992")):
        raise ValueError("Unexpected coordinate reference system: " + reference)
    transform = doc.get("transform", {})
    scale = transform.get("scale", [1, 1, 1])
    translate = transform.get("translate", [0, 0, 0])
    def vertex(index):
        v = doc["vertices"][index]
        return tuple(v[i]*scale[i]+translate[i] for i in range(3))
    return doc["CityObjects"], vertex, reference


def lod22_geometry(obj):
    return [g for g in obj.get("geometry", []) if str(g.get("lod")) == "2.2"]


def geometry_objects(objects, root_id):
    """Prefer LoD 2.2 BuildingPart geometries when present, avoiding double counting."""
    root = objects[root_id]
    parts = []
    visited = {root_id}
    queue = list(root.get("children", []))
    while queue:
        oid = queue.pop()
        if oid in visited:
            continue
        visited.add(oid)
        child = objects.get(oid, {})
        if child.get("type") == "BuildingPart":
            if lod22_geometry(child):
                parts.append((oid, child))
            else:
                queue.extend(child.get("children", []))
    return parts or [(root_id, root)]


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Save your Noetsele QGIS project first.")
    final = Path(project.fileName()).resolve().parents[2]
    base = final / "data" / "processed"
    buildings = QgsVectorLayer(str(base / "noetsele_buildings.gpkg") +
                               "|layername=noetsele_buildings", "Buildings", "ogr")
    if not buildings.isValid():
        raise RuntimeError("Could not read the buildings extracted by script 01.")
    wanted = {}
    for feat in buildings.getFeatures():
        bid = str(feat["bag_id"])
        key = building_key(bid)
        if key in wanted:
            raise RuntimeError("Duplicate normalized BAG ID: " + key)
        wanted[key] = (bid, str(feat["source_tile"]))
    if not wanted:
        raise RuntimeError("No building IDs found.")
    folder = QFileDialog.getExistingDirectory(None, "Select local 3DBAG CityJSON folder")
    if not folder:
        return
    paths = {}
    for p in sorted(Path(folder).rglob("*.city.json.gz")):
        paths[p.name[:-len(".city.json.gz")]] = p
    for p in sorted(Path(folder).rglob("*.city.json")):
        paths[p.name[:-len(".city.json")]] = p
    expected_tiles = {tile for bid, tile in wanted.values()}
    missing = expected_tiles - paths.keys()
    if missing:
        raise RuntimeError("Missing CityJSON tiles: " + ", ".join(sorted(missing)))
    out = base / "noetsele_roof_planes.csv"
    summary = base / "noetsele_roof_coverage.csv"
    if out.exists() or summary.exists():
        raise RuntimeError("Roof output already exists. Keep or rename it before rerunning.")
    rows = []
    stats = {k: {"found": False, "roofs": 0, "invalid": 0, "flagged": 0} for k in wanted}
    for tile in sorted(expected_tiles):
        objects, vertex, reference = read_tile(paths[tile])
        if not reference:
            print("Warning: no CRS metadata in " + tile + "; assuming 3DBAG RD/NAP metres.")
        before = len(rows)
        for obj_id, obj in objects.items():
            if obj.get("type") != "Building":
                continue
            keys = [building_key(obj.get("attributes", {}).get("identificatie", "")),
                    building_key(obj_id)]
            match = next((k for k in keys if k in wanted and wanted[k][1] == tile), None)
            if match is None:
                continue
            st = stats[match]
            if st["found"]:
                raise RuntimeError("Repeated Building ID in tile: " + obj_id)
            st["found"] = True
            for part_id, part in geometry_objects(objects, obj_id):
                for gi, geom in enumerate(lod22_geometry(part)):
                    sem = geom.get("semantics")
                    if not sem:
                        continue
                    types = sem["surfaces"]
                    for si, (ring_indices, sem_index) in enumerate(
                        surface_pairs(geom["boundaries"], sem["values"])
                    ):
                        if types[sem_index].get("type") != "RoofSurface":
                            continue
                        try:
                            rings = [[vertex(i) for i in ring] for ring in ring_indices]
                            area, slope, azimuth, departure = roof_metrics(rings)
                        except (ValueError, IndexError, TypeError):
                            st["invalid"] += 1
                            continue
                        quality = "nonplanar" if departure > 0.05 else "ok"
                        if quality != "ok":
                            st["flagged"] += 1
                        st["roofs"] += 1
                        rows.append([
                            wanted[match][0], tile, part_id, gi, si,
                            round(area, 4), round(slope, 3),
                            "" if azimuth is None else round(azimuth, 3),
                            round(departure, 4), quality,
                        ])
        print(f"{tile}: {len(rows)-before} roof faces")
    if not rows:
        raise RuntimeError("No LoD 2.2 roof surfaces matched the selected building IDs.")
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["bag_id", "source_tile", "cityobject_id", "geometry_index",
                         "surface_index", "roof_area_m2", "slope_deg", "azimuth_grid_deg",
                         "max_plane_deviation_m", "quality"])
        writer.writerows(rows)
    with summary.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["bag_id", "source_tile", "building_found", "roof_count",
                         "invalid_roof_count", "nonplanar_roof_count"])
        for k, (bid, tile) in sorted(wanted.items()):
            st = stats[k]
            writer.writerow([bid, tile, int(st["found"]), st["roofs"],
                             st["invalid"], st["flagged"]])
    covered = sum(st["roofs"] > 0 for st in stats.values())
    print(f"Done: {len(rows)} roof faces for {covered} of {len(wanted)} buildings.")
    print("Buildings without a valid roof:", len(wanted)-covered)
    print("Invalid roof faces:", sum(st["invalid"] for st in stats.values()))
    print("Flagged nonplanar faces:", sum(st["flagged"] for st in stats.values()))
    print("Outputs:", out.name, "and", summary.name)
    print("Grid north azimuth is not corrected to true north. Roof suitability is not yet calculated.")


main()
