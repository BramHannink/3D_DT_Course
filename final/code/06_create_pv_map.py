"""Join PV screening results to building footprints and style them in QGIS.

Run with Noetsele.qgz open, after script 05. Saves one GeoPackage containing
all selected building footprints and attributes. Colours classify modelled
maximum rooftop capacity, not actual installed PV capacity.
"""
import csv
import math
from pathlib import Path
from qgis.PyQt.QtCore import QVariant
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsFeature, QgsField, QgsGeometry,
    QgsVectorFileWriter, QgsFillSymbol, QgsRendererCategory,
    QgsCategorizedSymbolRenderer,
)
from qgis.utils import iface

RESIDENTIAL = {"residential", "mixed_residential"}
CLASSES = [
    ("not_residential", "#d0d5d9", "Non-residential / no dwelling"),
    ("unknown", "#bd9eae", "Unknown building use"),
    ("zero", "#e7e5df", "Residential: no estimated capacity"),
    ("0_5", "#e2edbb", "Residential: >0–5 kWp"),
    ("5_10", "#a9ce82", "Residential: >5–10 kWp"),
    ("10_15", "#67b578", "Residential: >10–15 kWp"),
    ("15_20", "#32885f", "Residential: >15–20 kWp"),
    ("over_20", "#00533f", "Residential: >20 kWp"),
]


def pv_class(use, kwp):
    if use.startswith("unknown"):
        return "unknown"
    if use not in RESIDENTIAL:
        return "not_residential"
    if kwp <= 0:
        return "zero"
    if kwp <= 5:
        return "0_5"
    if kwp <= 10:
        return "5_10"
    if kwp <= 15:
        return "10_15"
    if kwp <= 20:
        return "15_20"
    return "over_20"


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Save your Noetsele QGIS project first.")
    final = Path(project.fileName()).resolve().parents[2]
    base = final / "data/processed"
    output = base / "noetsele_pv_map.gpkg"
    if output.exists():
        raise RuntimeError("Output already exists; keep or rename it before rerunning.")
    src = QgsVectorLayer(str(base / "noetsele_buildings.gpkg") +
                         "|layername=noetsele_buildings", "Building inventory", "ogr")
    if not src.isValid() or src.crs().authid() != "EPSG:28992":
        raise RuntimeError("Building inventory unavailable in EPSG:28992.")
    with (base / "noetsele_pv_buildings.csv").open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    by_id = {r["bag_id"]: r for r in rows}
    if not rows or len(by_id) != len(rows):
        raise RuntimeError("Missing or repeated PV building IDs.")
    layer = QgsVectorLayer("MultiPolygon?crs=EPSG:28992", "PV potential", "memory")
    provider = layer.dataProvider()
    fields = [
        QgsField("bag_id", QVariant.String),
        QgsField("building_use", QVariant.String),
        QgsField("dwellings", QVariant.Int),
        QgsField("roof_m2", QVariant.Double),
        QgsField("usable_m2", QVariant.Double),
        QgsField("panel_count", QVariant.Int),
        QgsField("capacity_kwp", QVariant.Double),
        QgsField("pv_class", QVariant.String),
    ]
    provider.addAttributes(fields)
    layer.updateFields()
    ids = set()
    features = []
    for f in src.getFeatures():
        bid = str(f["bag_id"])
        if bid not in by_id or bid in ids:
            raise RuntimeError("Missing or duplicate match: " + bid)
        ids.add(bid)
        r = by_id[bid]
        kwp = float(r["capacity_kwp"])
        panel_count = int(r["panel_count"])
        if not math.isfinite(kwp) or kwp < 0 or panel_count < 0:
            raise RuntimeError("Invalid capacity for " + bid)
        g = QgsGeometry(f.geometry())
        if not g.isMultipart():
            g.convertToMultiType()
        feature = QgsFeature(layer.fields())
        feature.setGeometry(g)
        feature.setAttributes([
            bid, r["building_use"], int(r["allocated_dwelling_count"]),
            float(r["roof_area_m2"]), float(r["usable_roof_area_m2"]),
            panel_count, kwp, pv_class(r["building_use"], kwp),
        ])
        features.append(feature)
    if ids != set(by_id):
        raise RuntimeError("PV table and geometry inventory do not have the same IDs.")
    ok, _ = provider.addFeatures(features)
    if not ok:
        raise RuntimeError("Building feature creation failed.")
    layer.updateExtents()
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = "noetsele_pv_map"
    status = QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, str(output), project.transformContext(), options
    )
    if status[0] != QgsVectorFileWriter.NoError:
        raise RuntimeError(str(status))
    out = QgsVectorLayer(str(output) + "|layername=noetsele_pv_map",
                         "Estimated rooftop PV capacity (kWp)", "ogr")
    if not out.isValid() or out.featureCount() != len(ids):
        raise RuntimeError("Output validation failed.")
    categories = []
    for key, color, label in CLASSES:
        symbol = QgsFillSymbol.createSimple({"color": color, "outline_color": "#495c56",
                                             "outline_width": "0.07"})
        categories.append(QgsRendererCategory(key, symbol, label))
    out.setRenderer(QgsCategorizedSymbolRenderer("pv_class", categories))
    project.addMapLayer(out)
    out.triggerRepaint()
    iface.mapCanvas().setExtent(out.extent())
    iface.mapCanvas().refresh()
    print(f"Saved {output.name}: {out.featureCount()} building footprints.")
    print("Map added: Estimated rooftop PV capacity (kWp).")
    print("Save Noetsele.qgz to retain the styling. Add data attribution to any published map.")
    print("Sources: CBS and Kadaster; © 3DBAG by tudelft3d and 3DGI.")
    print("Screening model only; not actual installed solar panels.")


main()
