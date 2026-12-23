# Code

Scripts in this folder are designed to run in order from the QGIS Python Console editor, with `final/models/qgis/Noetsele.qgz` open. No separate Python or pip dependencies have been required for the implemented QGIS workflow (QGIS bundled Python 3.12). Record the exact QGIS version before submission.

| Script | Inputs | Outputs | Status |
| --- | --- | --- | --- |
| [01_extract_buildings.py](01_extract_buildings.py) | Dissolved AOI and local 3DBAG GeoPackage directory | noetsele_buildings.gpkg | Executed successfully |
| [02_extract_roof_planes.py](02_extract_roof_planes.py) | Building inventory and local CityJSON directory | noetsele_roof_planes.csv; noetsele_roof_coverage.csv | Executed successfully after compression fix |
| [03_download_bag_data.py](03_download_bag_data.py) | Building extent; internet connection | Local bag_pand.geojson; bag_verblijfsobject.geojson | Executed successfully; raw exports stay outside Git |
| [04_link_bag_dwellings.py](04_link_bag_dwellings.py) | Building inventory and local BAG exports | noetsele_building_use.csv | Executed successfully |
| [05_estimate_pv_capacity.py](05_estimate_pv_capacity.py) | Roof metrics, BAG use and building footprints | noetsele_pv_roofs.csv; noetsele_pv_buildings.csv | Prepared; not yet execution-verified |

Use **Plugins → Python Console → Show Editor → Open** and run the selected script. The first four steps prompt for local input/output folders when needed. Scripts protect existing output files against inadvertent overwrite; for reproduction, use a copy or move existing results aside.

## Next implementation stages

Annual PV yields and weather-based forecast, household demand model, scenario processing, REST service and 3D dashboard. Add dependency versions, tests and reproducible commands as they are developed.
