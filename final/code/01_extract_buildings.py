"""Extract whole 3DBAG building footprints inside Noetsele (QGIS Python console).

Open Noetsele.qgz, then use the QGIS Python console editor to open and run
this script. Select the local folder containing the six 3DBAG GeoPackages.
Both .gpkg and .gpkg.gz are supported; uncompressed files take precedence.

Selection rule: a building is in the AOI when its footprint's point on
surface intersects the AOI. Do not clip building footprints at the boundary.
This is a building inventory, not yet a residential dwelling inventory.
"""
from pathlib import Path
import gzip
import shutil
import tempfile

from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtWidgets import QFileDialog
from qgis.core import (
    QgsProject, QgsVectorLayer, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsGeometry, QgsFeature, QgsField,
    QgsVectorFileWriter, QgsWkbTypes,
)


def main():
    project = QgsProject.instance()
    if not project.fileName():
        raise RuntimeError("Open and save Noetsele.qgz first.")
    final = Path(project.fileName()).resolve().parents[2]
    aoi_path = final / "data" / "processed" / "noetsele_aoi.gpkg"
    output = final / "data" / "processed" / "noetsele_buildings.gpkg"
    if not aoi_path.is_file():
        raise RuntimeError("Missing AOI file: " + str(aoi_path))
    if output.exists():
        raise RuntimeError("Output already exists. Keep or rename it before rerunning.")
    folder = QFileDialog.getExistingDirectory(None, "Select local 3DBAG GPKG folder")
    if not folder:
        print("Cancelled.")
        return
    root = Path(folder)
    sources = {}
    for p in sorted(root.rglob("*.gpkg.gz")):
        sources[p.name[:-len(".gpkg.gz")]] = p
    for p in sorted(root.rglob("*.gpkg")):
        sources[p.stem] = p
    if not sources:
        raise RuntimeError("No GeoPackage files found.")

    crs = QgsCoordinateReferenceSystem("EPSG:28992")
    aoi = QgsVectorLayer(str(aoi_path), "AOI", "ogr")
    if not aoi.isValid() or not aoi.crs().isValid():
        raise RuntimeError("Cannot read AOI or its CRS.")
    aoi_transform = QgsCoordinateTransform(aoi.crs(), crs, project)
    parts = []
    for feat in aoi.getFeatures():
        g = QgsGeometry(feat.geometry())
        if g.isEmpty():
            continue
        if aoi.crs() != crs:
            g.transform(aoi_transform)
        if not g.isGeosValid():
            raise RuntimeError("Invalid AOI geometry; use Fix geometries first.")
        parts.append(g)
    region = QgsGeometry.unaryUnion(parts) if parts else QgsGeometry()
    if region.isEmpty():
        raise RuntimeError("AOI is empty.")

    result = QgsVectorLayer("MultiPolygon?crs=EPSG:28992", "Noetsele buildings", "memory")
    provider = result.dataProvider()
    provider.addAttributes([
        QgsField("bag_id", QVariant.String),
        QgsField("source_tile", QVariant.String),
        QgsField("footprint_m2", QVariant.Double),
    ])
    result.updateFields()
    seen = set()
    duplicates = 0
    with tempfile.TemporaryDirectory(prefix="noetsele_3dbag_") as tmp:
        for tile, source in sorted(sources.items()):
            if source.name.endswith(".gz"):
                unpacked = Path(tmp) / (tile + ".gpkg")
                with gzip.open(source, "rb") as src, unpacked.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
            else:
                unpacked = source
            layer = QgsVectorLayer(str(unpacked) + "|layername=pand", tile, "ogr")
            if not layer.isValid() or not layer.crs().isValid():
                raise RuntimeError("Cannot read pand layer or CRS for " + tile)
            if "identificatie" not in layer.fields().names():
                raise RuntimeError("Missing identificatie field in " + tile)
            transform = QgsCoordinateTransform(layer.crs(), crs, project)
            batch = []
            for feat in layer.getFeatures():
                g = QgsGeometry(feat.geometry())
                if g.isEmpty():
                    continue
                if layer.crs() != crs:
                    g.transform(transform)
                if not g.boundingBox().intersects(region.boundingBox()):
                    continue
                if not g.isGeosValid():
                    raise RuntimeError("Invalid footprint in " + tile + ": " + str(feat.id()))
                if not region.intersects(g.pointOnSurface()):
                    continue
                bag_id = str(feat["identificatie"]).strip()
                if not bag_id or bag_id.upper() == "NULL":
                    raise RuntimeError("Missing building ID in " + tile)
                if bag_id in seen:
                    duplicates += 1
                    continue
                if QgsWkbTypes.geometryType(g.wkbType()) != QgsWkbTypes.PolygonGeometry:
                    raise RuntimeError("Non-polygon footprint in " + tile)
                if not g.isMultipart():
                    g.convertToMultiType()
                f = QgsFeature(result.fields())
                f.setGeometry(g)
                f.setAttributes([bag_id, tile, g.area()])
                batch.append(f)
                seen.add(bag_id)
            if batch:
                ok, _ = provider.addFeatures(batch)
                if not ok:
                    raise RuntimeError("Could not add output features for " + tile)
            print(f"{tile}: {len(batch)} unique buildings selected")
            del layer

    if not seen:
        raise RuntimeError("No buildings found in the AOI. Check tile coverage and CRS.")
    result.updateExtents()
    output.parent.mkdir(parents=True, exist_ok=True)
    opt = QgsVectorFileWriter.SaveVectorOptions()
    opt.driverName = "GPKG"
    opt.layerName = "noetsele_buildings"
    status = QgsVectorFileWriter.writeAsVectorFormatV3(
        result, str(output), project.transformContext(), opt
    )
    if status[0] != QgsVectorFileWriter.NoError:
        raise RuntimeError(str(status))
    out = QgsVectorLayer(str(output) + "|layername=noetsele_buildings", "Noetsele Buildings", "ogr")
    if not out.isValid() or out.featureCount() != len(seen):
        raise RuntimeError("Output validation failed.")
    project.addMapLayer(out)
    print(f"Done: {len(seen)} buildings; {duplicates} duplicate IDs skipped.")
    print("Inspect the output on the map. Tile coverage has not been validated.")


main()
