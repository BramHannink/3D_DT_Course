# Model Files

| File or link | Format | LOD | Software needed to open it |
| --- | --- | --- | --- |
| [qgis/Noetsele.qgz](qgis/Noetsele.qgz) | QGIS project | 2D study area and footprints | QGIS |
| [../data/processed/noetsele_buildings.gpkg](../data/processed/noetsele_buildings.gpkg) | GeoPackage | 2D building footprints, linked to LoD 2.2 source | QGIS |
| Six 3DBAG CityJSON tiles; see [data source inventory](../data/README.md) | CityJSON | LoD 2.2 roof-resolved source geometry | CityJSON viewer / Python |
| [3d/noetsele_lod22_geometry.json](3d/noetsele_lod22_geometry.json) | Custom polygon JSON | LoD 2.2, 2,332 buildings | Local [Three.js viewer](../viewer/index.html) served by Python | 

The [PV capacity map](../data/processed/noetsele_pv_map.gpkg) has been added to the QGIS project. The current 3D analysis uses the CityJSON source geometry. Interactive 3D model rendering is implemented in the local viewer, with BAG-linked energy scenarios, forecast charts and appliance advice. Run `python -u final/code/21_run_auto_refresh.py --refresh-now` from the repository root and open `http://127.0.0.1:8000/viewer`. Paired price cards and an EV consumer-cost recommendation are visually verified locally; the lower appliance cost/saving fields still require a visual check. The deployment remains localhost-only. Raw tile downloads are retained locally and can be obtained from the documented source.
