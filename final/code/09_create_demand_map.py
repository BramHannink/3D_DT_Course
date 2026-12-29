"""Join scenario demand to building footprints in Noetsele (QGIS).
Run with Noetsele.qgz open. Annual central scenario, not measured load.
"""
import csv
import math
from pathlib import Path
from qgis.PyQt.QtCore import QVariant
from qgis.core import (QgsProject, QgsVectorLayer, QgsFeature, QgsField,
                       QgsGeometry, QgsVectorFileWriter, QgsFillSymbol,
                       QgsRendererCategory, QgsCategorizedSymbolRenderer)
from qgis.utils import iface

CLASSES = [
    ("none", "#d0d5d9", "No allocated dwelling / not modelled"),
    ("0_5", "#e0f0f7", ">0–5 MWh/year"),
    ("5_10", "#a9d2e7", ">5–10 MWh/year"),
    ("10_25", "#67a7cb", ">10–25 MWh/year"),
    ("over_25", "#205b85", ">25 MWh/year"),
]


def demand_class(kwh):
    if kwh == 0:
        return "none"
    if kwh <= 5000:
        return "0_5"
    if kwh <= 10000:
        return "5_10"
    if kwh <= 25000:
        return "10_25"
    return "over_25"


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Open and save Noetsele.qgz first.")
    base = Path(project.fileName()).resolve().parents[2] / "data/processed"
    output = base / "noetsele_demand_map.gpkg"
    if output.exists():
        raise RuntimeError("Output already exists; move it aside before rerunning.")
    src = QgsVectorLayer(str(base / "noetsele_buildings.gpkg") +
                         "|layername=noetsele_buildings", "Building inventory", "ogr")
    if not src.isValid() or src.crs().authid() != "EPSG:28992":
        raise RuntimeError("Building inventory unavailable in EPSG:28992.")
    with (base / "noetsele_demand_buildings_2023.csv").open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    by_id = {r["bag_id"]: r for r in rows}
    if not rows or len(by_id) != len(rows):
        raise RuntimeError("Missing or repeated demand building IDs.")
    layer = QgsVectorLayer("MultiPolygon?crs=EPSG:28992", "Residential demand", "memory")
    provider = layer.dataProvider()
    provider.addAttributes([
        QgsField("bag_id", QVariant.String), QgsField("neighbourhood", QVariant.String),
        QgsField("building_use", QVariant.String), QgsField("dwellings", QVariant.Int),
        QgsField("grid_ref_kwh", QVariant.Double), QgsField("demand_low_kwh", QVariant.Double),
        QgsField("demand_central_kwh", QVariant.Double), QgsField("demand_high_kwh", QVariant.Double),
        QgsField("demand_central_mwh", QVariant.Double), QgsField("demand_class", QVariant.String),
    ])
    layer.updateFields()
    ids = set()
    features = []
    total = 0.0
    counts = {key: 0 for key, _, _ in CLASSES}
    for f in src.getFeatures():
        bid = str(f["bag_id"])
        if bid not in by_id or bid in ids:
            raise RuntimeError("Missing or duplicate match: " + bid)
        ids.add(bid)
        r = by_id[bid]
        n = int(r["allocated_dwelling_count"])
        values = [float(r[c]) for c in ("grid_delivery_reference_kwh", "demand_low_kwh",
                                          "demand_central_kwh", "demand_high_kwh")]
        if n < 0 or any(not math.isfinite(v) or v < 0 for v in values):
            raise RuntimeError("Invalid scenario data for " + bid)
        if (n == 0) != (values[2] == 0):
            raise RuntimeError("Unexpected dwelling and demand combination for " + bid)
        cls = demand_class(values[2])
        counts[cls] += 1
        total += values[2]
        g = QgsGeometry(f.geometry())
        if not g.isMultipart():
            g.convertToMultiType()
        feature = QgsFeature(layer.fields())
        feature.setGeometry(g)
        feature.setAttributes([bid, r["neighbourhood"], r["building_use"], n,
                               *values, values[2] / 1000, cls])
        features.append(feature)
    if ids != set(by_id):
        raise RuntimeError("Demand table and geometry have different building IDs.")
    ok, _ = provider.addFeatures(features)
    if not ok:
        raise RuntimeError("Could not create map features.")
    layer.updateExtents()
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = "noetsele_demand_map"
    status = QgsVectorFileWriter.writeAsVectorFormatV3(
        layer, str(output), project.transformContext(), options)
    if status[0] != QgsVectorFileWriter.NoError:
        raise RuntimeError(str(status))
    out = QgsVectorLayer(str(output) + "|layername=noetsele_demand_map",
                         "Estimated annual residential demand (MWh; central)", "ogr")
    if not out.isValid() or out.featureCount() != len(ids):
        raise RuntimeError("Output validation failed.")
    categories = [
        QgsRendererCategory(key, QgsFillSymbol.createSimple({
            "color": color, "outline_color": "#435663", "outline_width": "0.07"
        }), label) for key, color, label in CLASSES
    ]
    out.setRenderer(QgsCategorizedSymbolRenderer("demand_class", categories))
    project.addMapLayer(out)
    out.triggerRepaint()
    iface.mapCanvas().setExtent(out.extent())
    iface.mapCanvas().refresh()
    print(f"Saved {output.name}: {out.featureCount()} footprints.")
    print("Central annual district demand (MWh):", round(total/1000, 3))
    print("Map classes:", counts)
    print("Save Noetsele.qgz to retain the style.")
    print("Modelled year 2023 central scenario, not measured consumption. Sources: CBS, Energiedatawijzer, BAG, 3DBAG.")


main()
