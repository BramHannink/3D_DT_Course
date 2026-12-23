"""Download BAG pand and verblijfsobject data for the Noetsele study area.

Run from the QGIS Python Console editor with Noetsele.qgz open. Select an
output directory OUTSIDE the Git repository. The source is PDOK BAG OGC API
Features v2, queried within the selected building inventory extent plus 100 m.
Original API features are saved locally, not committed. Follow all next links.
"""
import json
import time
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from qgis.PyQt.QtWidgets import QFileDialog
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsRectangle,
)

BASE = "https://api.pdok.nl/kadaster/bag/ogc/v2"


def download(collection, bbox):
    url = f"{BASE}/collections/{collection}/items?" + urlencode({
        "bbox": ",".join(f"{n:.8f}" for n in bbox),
        "limit": 100,
    })
    seen_urls = set()
    features = []
    ids = set()
    while url:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.netloc != "api.pdok.nl" or not parsed.path.startswith("/kadaster/bag/ogc/v2/"):
            raise RuntimeError("Unexpected pagination URL: " + url)
        if url in seen_urls:
            raise RuntimeError("Repeated pagination link")
        seen_urls.add(url)
        if len(seen_urls) > 250:
            raise RuntimeError("Too many pages; verify the spatial filter.")
        req = Request(url, headers={"Accept": "application/geo+json",
                                    "User-Agent": "Noetsele-UT-student-prototype/1.0"})
        with urlopen(req, timeout=60) as response:
            data = json.load(response)
        if data.get("type") != "FeatureCollection":
            raise RuntimeError("Expected a GeoJSON FeatureCollection")
        for feat in data["features"]:
            fid = str(feat.get("id") or feat.get("properties", {}).get("identificatie") or "")
            if not fid:
                raise RuntimeError("Feature without identification")
            if fid in ids:
                raise RuntimeError("Duplicate feature in paginated response: " + fid)
            ids.add(fid)
            features.append(feat)
        next_link = next((l.get("href") for l in data.get("links", [])
                          if l.get("rel") == "next"), None)
        url = urljoin(url, next_link) if next_link else None
        if len(seen_urls) % 10 == 0:
            print(f"{collection}: {len(features)} features ({len(seen_urls)} pages)")
        if url:
            time.sleep(0.1)
    if not features:
        raise RuntimeError("No features returned for " + collection)
    print(f"{collection}: {len(features)} features in {len(seen_urls)} pages")
    return {"type": "FeatureCollection", "features": features}


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Open Noetsele.qgz first.")
    final = Path(project.fileName()).resolve().parents[2]
    buildings = QgsVectorLayer(str(final / "data/processed/noetsele_buildings.gpkg")
                               + "|layername=noetsele_buildings", "Buildings", "ogr")
    if not buildings.isValid() or buildings.featureCount() == 0:
        raise RuntimeError("Building inventory is missing or empty.")
    rd = QgsCoordinateReferenceSystem("EPSG:28992")
    if buildings.crs() != rd:
        raise RuntimeError("Expected building footprints in EPSG:28992.")
    extent = QgsRectangle(buildings.extent())
    extent.grow(100)
    to_wgs = QgsCoordinateTransform(rd, QgsCoordinateReferenceSystem("EPSG:4326"), project)
    rect = to_wgs.transformBoundingBox(extent)
    bbox = (rect.xMinimum(), rect.yMinimum(), rect.xMaximum(), rect.yMaximum())
    folder = QFileDialog.getExistingDirectory(None, "Choose LOCAL folder outside the Git repository")
    if not folder:
        return
    folder = Path(folder).resolve()
    repo = final.parent
    if folder == repo or repo in folder.parents:
        raise RuntimeError("Select a folder outside the public Git repository.")
    targets = {c: folder / f"bag_{c}.geojson" for c in ("pand", "verblijfsobject")}
    if any(p.exists() for p in targets.values()):
        raise RuntimeError("BAG output exists. Choose a new folder or rename the old files.")
    print("BAG query bbox (longitude, latitude):", bbox)
    results = {c: download(c, bbox) for c in targets}
    for c, path in targets.items():
        with path.open("w", encoding="utf-8") as dst:
            json.dump(results[c], dst, ensure_ascii=False, separators=(",", ":"))
        props = results[c]["features"][0].get("properties", {})
        print("Saved:", path.name, "| fields:", ", ".join(sorted(props)))
    print("BAG download finished. Raw files stay outside GitHub.")
    print("Next: link dwelling objects to building IDs and compare data coverage.")


main()
