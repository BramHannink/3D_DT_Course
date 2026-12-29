# Data Sources

Source inventory (working version, 29 December 2026). Retain original data locally outside the public repository where large or unnecessary to publish. The processed results are in `processed/`. Dates are the reported project-processing date, not necessarily source reference dates.

| Dataset | Description | Provider | Open source or proprietary | Licence / sharing | Link or location | Date accessed |
| --- | --- | --- | --- | --- | --- | --- |
| Wijk- en Buurtkaart 2026 v1 | Neighbourhood boundaries and household statistics | CBS / Kadaster | Open | Geometry publication permitted with CBS and Kadaster attribution; [conditions](https://www.cbs.nl/nl-nl/longread/diversen/2026/toelichting-wijk-en-buurtkaart-2024-2025-en-2026) | [CBS download](https://www.cbs.nl/nl-nl/dossier/nederland-regionaal/geografische-data/wijk-en-buurtkaart-2026), local original | 2026-12-23 |
| 3DBAG v2025.09.03, GeoPackage | Building footprints, attributes | TU Delft 3D geoinformation / 3DGI | Open | [CC BY 4.0](https://docs.3dbag.nl/en/copyright/) | [3DBAG download](https://3dbag.nl/en/download), local original | 2026-12-23 |
| 3DBAG v2025.09.03, CityJSON | LoD 2.2 roof geometry and semantics | TU Delft 3D geoinformation / 3DGI | Open | [CC BY 4.0](https://docs.3dbag.nl/en/copyright/) | [3DBAG download](https://3dbag.nl/en/download), local original | 2026-12-23 |
| BAG pand + verblijfsobject | Building use, linked dwellings and floor area | Kadaster via PDOK | Open | [Public Domain Mark 1.0](https://api.pdok.nl/kadaster/bag/ogc/v2); raw addresses kept local | [OGC API Features v2](https://api.pdok.nl/kadaster/bag/ogc/v2), downloaded by script 03 | 2026-12-23 |
| CBS StatLine 85999NED | Mean annual electricity delivery and net delivery per dwelling, 2023 | CBS | Open | Source attribution: CBS | [Energy use in private dwellings, 2023](https://www.cbs.nl/nl-nl/cijfers/detail/85999NED) | 2026-12-29 |

3DBAG tile IDs: 8-848-712, 8-848-720, 9-856-712, 9-856-716, 9-856-720, 9-860-712. For each tile download both CityJSON and GeoPackage; the compression may differ from the filename. Download and the data processing do not change the original source files.

**Attribution:** © 3DBAG by tudelft3d and 3DGI ([licence and attribution](https://docs.3dbag.nl/en/copyright/)). Source of CBS neighbourhood geometry and household statistics: CBS and Kadaster. Our published processed layers are spatial selections, dissolved geometries, derived building attributes and calculated roof metrics; they are not unmodified source releases.

## Processed files

| File | Description | Status |
| --- | --- | --- |
| `noetsele_boundaries.gpkg` | Selected two CBS neighbourhood polygons | Committed |
| `noetsele_aoi.gpkg` | Dissolved AOI | Committed |
| `noetsele_buildings.gpkg` | 2,332 selected whole building footprints and BAG IDs | Committed |
| `noetsele_roof_planes.csv` | 7,092 roof faces, calculated area, slope, grid azimuth and quality | Committed |
| `noetsele_roof_coverage.csv` | Per-building roof geometry coverage check | Committed |
| `noetsele_building_use.csv` | BAG linkage and dwelling counts per building (no address fields) | Committed |
| `noetsele_pv_roofs.csv`, `noetsele_pv_buildings.csv` | Indicative residential PV capacity screening | Committed |

| `noetsele_pv_map.gpkg` | Building footprints joined with capacity indicators | Committed |
| `noetsele_cbs_electricity_2023.csv` | Two neighbourhood electricity delivery benchmarks; manually transcribed from the CBS StatLine filtered table | Committed |

### Electricity demand reference

CBS table 85999NED, reference year 2023, dwelling characteristic `Totaal woningen`, selected neighbourhoods Noetsele I and Noetsele II en III. Values transcribed from the student's screenshot on 29 December 2026: 2,710 / 1,840 kWh and 3,550 / 1,980 kWh respectively (mean grid delivery / mean net grid delivery per dwelling). CBS labels these revised 2023 values provisional. Grid delivery excludes directly self-consumed PV electricity and is not total end-use demand. Net delivery is delivery minus export with a zero floor at the connection level according to CBS; the difference between the two published averages is therefore not an exact export estimate. A demand model will need an explicit self-consumption correction or sensitivity scenario. Do not treat either column as measured hourly consumption.

PVGIS historical solar resource: [PVGIS API v5.3](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en), SARAH3, year 2023. Script 07 is prepared; raw responses will be cached outside Git. Record access date and reuse terms after execution.

PVGIS execution is temporarily blocked: [JRC maintenance notice](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/general-information/updates-and-bug-fixes_en) announces service interruption 23 December 2026–3 January 2027, expected resumption 4 January 2027.

Planned sources (not yet downloaded/integrated): Open-Meteo forecast, 2023 standard electricity profiles and private reference Home Assistant P1/PV timeseries. No credentials or raw reference household data should be committed. The source inventory will be expanded after successful integration.
