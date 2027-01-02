# Data Sources

Source inventory (working version, 2 January 2027). Retain original data locally outside the public repository where large or unnecessary to publish. The processed results are in `processed/`. Dates are the reported project-processing date, not necessarily source reference dates.

| Dataset | Description | Provider | Open source or proprietary | Licence / sharing | Link or location | Date accessed |
| --- | --- | --- | --- | --- | --- | --- |
| Wijk- en Buurtkaart 2026 v1 | Neighbourhood boundaries and household statistics | CBS / Kadaster | Open | Geometry publication permitted with CBS and Kadaster attribution; [conditions](https://www.cbs.nl/nl-nl/longread/diversen/2026/toelichting-wijk-en-buurtkaart-2024-2025-en-2026) | [CBS download](https://www.cbs.nl/nl-nl/dossier/nederland-regionaal/geografische-data/wijk-en-buurtkaart-2026), local original | 2026-12-23 |
| 3DBAG v2025.09.03, GeoPackage | Building footprints, attributes | TU Delft 3D geoinformation / 3DGI | Open | [CC BY 4.0](https://docs.3dbag.nl/en/copyright/) | [3DBAG download](https://3dbag.nl/en/download), local original | 2026-12-23 |
| 3DBAG v2025.09.03, CityJSON | LoD 2.2 roof geometry and semantics | TU Delft 3D geoinformation / 3DGI | Open | [CC BY 4.0](https://docs.3dbag.nl/en/copyright/) | [3DBAG download](https://3dbag.nl/en/download), local original | 2026-12-23 |
| BAG pand + verblijfsobject | Building use, linked dwellings and floor area | Kadaster via PDOK | Open | [Public Domain Mark 1.0](https://api.pdok.nl/kadaster/bag/ogc/v2); raw addresses kept local | [OGC API Features v2](https://api.pdok.nl/kadaster/bag/ogc/v2), downloaded by script 03 | 2026-12-23 |
| CBS StatLine 85999NED | Mean annual electricity delivery and net delivery per dwelling, 2023 | CBS | Open | Source attribution: CBS | [Energy use in private dwellings, 2023](https://www.cbs.nl/nl-nl/cijfers/detail/85999NED) | 2026-12-29 |
| Standard electricity profiles 2023, v1.02 (22 June 2022) | E1A quarter-hour fractions for residential reference | Commission for consumption profiles / Energiedatawijzer | Public download | Original files retained locally; no raw profile redistributed | [Profiles 2023](https://energiedatawijzer.nl/documenten/profielen-elektriciteit-2023/) | 2026-12-29 |
| Open-Meteo Forecast API | Hourly radiation, temperature, cloud cover and wind speed | Open-Meteo | Open | [CC BY 4.0](https://open-meteo.com/en/license); attribution and transformation noted | [Forecast API](https://open-meteo.com/en/docs) | 2026-12-30 12:42:45 UTC |
| Energy-Charts / SMARD direct day-ahead price data, NL | Quarter-hour Dutch wholesale market prices | Fraunhofer ISE Energy-Charts / Bundesnetzagentur SMARD.de | Open for verified NL response | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); source licence checked | [API documentation](https://api.energy-charts.info/) | Energy-Charts returned 503; direct SMARD retrieval 2026-12-30 13:03:52 UTC |
| EnergyZero public price API | Dutch quarter-hour wholesale (`base`) and all-in consumer example (`all_in_with_vat`) prices | EnergyZero | Public API, redistribution licence unverified | Local use only; no raw or price-dependent derived values/screenshots in GitHub | [GetPrices API](https://docs.api.energyzero.nl/docs/api/swagger/public/energy-market-service-get-prices/) | 2027-01-02; live retrieval and tariff-stream tests passed |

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

| `noetsele_demand_buildings_2023.csv`, `noetsele_demand_neighbourhoods_2023.csv`, `noetsele_demand_hourly_2023.csv` | Residential demand scenarios at building, neighbourhood and district/hourly scales | Committed; totals independently checked |

| `noetsele_demand_map.gpkg` | Building geometries joined to annual demand scenarios | Committed; visual evidence in final answer sheet |

| `noetsele_weather_forecast.csv`, `noetsele_weather_forecast.json` | Historical 48-hour weather forecast and raw source snapshot with retrieval metadata | 30 December evidence committed; later live outputs local |

| `noetsele_pv_forecast_hourly.csv`, `noetsele_pv_forecast_groups.csv`, `noetsele_pv_forecast_buildings.csv` | Full screened-capacity 48-hour PV forecast | Committed; totals independently checked |
| `noetsele_day_ahead_prices.csv`, `noetsele_day_ahead_prices.json` | Hourly wholesale and (new local snapshots) example consumer price availability plus raw source provenance | 30 December historical SMARD evidence committed; EnergyZero live outputs local only |
| `noetsele_energy_balance_hourly.csv`, `noetsele_energy_balance_summary.csv` | 48-hour district demand/PV matching, residual imports/exports, separate wholesale and consumer price coverage for 12 scenarios | Historical wholesale-only snapshot committed; new results local |
| `noetsele_energy_advice.csv`, `noetsele_energy_advice_candidates.csv` | Independent illustrative appliance window recommendations and candidates; separate wholesale and example consumer costs, savings and district surplus/import metrics | Historical 144-record snapshot committed; fresh 192-record outputs local only |

### Electricity demand reference

CBS table 85999NED, reference year 2023, dwelling characteristic `Totaal woningen`, selected neighbourhoods Noetsele I and Noetsele II en III. Values transcribed from the student's screenshot on 29 December 2026: 2,710 / 1,840 kWh and 3,550 / 1,980 kWh respectively (mean grid delivery / mean net grid delivery per dwelling). CBS labels these revised 2023 values provisional. Grid delivery excludes directly self-consumed PV electricity and is not total end-use demand. Net delivery is delivery minus export with a zero floor at the connection level according to CBS; the difference between the two published averages is therefore not an exact export estimate. A demand model will need an explicit self-consumption correction or sensitivity scenario. Do not treat either column as measured hourly consumption.

Standard profile files obtained from Energiedatawijzer: `profielen elektriciteit 2023 versie 1.02.csv`, readme (filename says 1.01, document contents describe 1.02), and `verslag profielen elektriciteit 2023 1.02.pdf`. CSV SHA256: `d33b351b131d185ebef3c18aac011d18f9ff2cf092b1943de326a94fab355d76`. The report describes E1A as a weighted mixture of small-connection E1B/E1C smart-meter profiles (approximately 74%/26%). It is an allocation profile for the 2023 calendar, not observed Noetsele consumption. Use as a common normalized demand shape because the actual household category mixture is unknown. The supplied E1A fractions total 1.00000015 across 35,040 quarter-hours. Script 08 sums four fractions per hour and normalizes to one. The first column is fixed UTC+1 interval-end time; subtract 15 minutes and convert to UTC before summing. The first source hour (2022-12-31 23:00 UTC) is moved to the final UTC hour (2023-12-31 23:00 UTC) as a flagged cyclic boundary proxy, conserving the annual total and aligning with the PVGIS UTC year. This affects one hour, not a measured value.

The 2023 CBS mean grid delivery is applied to allocated BAG dwelling counts within each 2026 study neighbourhood. Historical boundary and stock differences, vacancy, collective building loads and non-residential use are not accounted for. To illustrate uncertainty in self-consumed PV, gross demand is represented by 0%, 20% and 40% uplifts over the grid-delivery reference (central scenario 20%). These are modelling assumptions, not empirically calibrated values, bounds or confidence intervals. The hourly shape is shared across all dwellings. No individual consumption is inferred as a measurement. The script ran successfully and produced 1,026 + 471 = 1,497 allocated dwellings and 8,760 consecutive UTC hourly records. Annual central scenario totals 5,343.012 MWh; hourly and building totals agree within 0.01 kWh.

PVGIS historical solar resource: [PVGIS API v5.3](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en), SARAH3, year 2023. Script 07 is prepared; raw responses will be cached outside Git. Record access date and reuse terms after execution.

PVGIS execution is temporarily blocked: [JRC maintenance notice](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/general-information/updates-and-bug-fixes_en) announces service interruption 23 December 2026–3 January 2027, expected resumption 4 January 2027.

Planned sources (not yet downloaded/integrated): Private reference Home Assistant P1/PV timeseries. No credentials or raw reference household data should be committed. The source inventory will be expanded after successful integration.

Direct SMARD fallback: Dutch market price filter 256, source Bundesnetzagentur | SMARD.de ([website](https://www.smard.de/), CC BY 4.0). Student-reported snapshot 2026-12-30 13:03:52 UTC, 34 complete hourly prices and 14 unavailable. Four quarter-hour prices averaged to EUR/MWh, then converted to EUR/kWh. No extrapolation or household tariff assumptions.

3D viewer geometry (script 17, local execution successful; geometry rendered in the viewer): `models/3d/noetsele_lod22_geometry.json` is a selected LoD 2.2 derivative of the six source CityJSON tiles, retaining BAG identifiers, vertex positions relative to a shared RD/NAP origin, polygon rings and surface types. Attribution: © 3DBAG by tudelft3d and 3DGI (CC BY 4.0). Original files stay outside Git.

Student-reported export: 2,332 buildings, 2,333 ground surfaces, 32,345 wall surfaces, 7,092 roof surfaces (41,770 total); RD/NAP origin [227000, 486000, 0] m, 3.68 MiB. All per-building roof counts reconciled.

Live refresh (step 20): local generated snapshots are outside Git under `~/Noetsele_live_snapshots`. Each successful snapshot contains copies of static input files, scripts, refreshed weather/PV/price/balance/advice outputs and a manifest of SHA256 hashes and forecast/retrieval timestamps. The `latest.json` pointer is replaced only after validation. The 30 December evidence in `processed/` remains unchanged. First refresh: 2 January 2027; weather and PV succeeded, direct SMARD had no verified prices and staging was discarded. Revised pipeline permits all prices to be unavailable, with explicit null values and logged attempt errors; it does not reuse historical prices. Rerun on 2 January succeeded: snapshot `snapshot-20270102T124324357155Z`, 48 hours weather/PV/balance, 0 verified price hours, 144 recommendation/status records and 2,232 candidates; original GitHub evidence unchanged. A later live run on 2 January confirmed the EnergyZero fallback and successful snapshot activation after Energy-Charts (HTTP 504) and SMARD failed. The price-source coverage is an operational test; no actual EnergyZero price values or dependent results are published.

### Live price schema and redistribution boundary

- `day_ahead_eur_mwh`, `day_ahead_eur_kwh`, `price_status`, `quarter_hours_available`: wholesale market price excluding VAT, taxes and supplier charges, obtained from a verified complete hourly source (Energy-Charts, SMARD or EnergyZero `base`).
- `consumer_eur_kwh`, `consumer_price_status`, `consumer_quarter_hours_available`, `consumer_price_source`: separate EnergyZero `all_in_with_vat` example rate (VAT and surcharges included). It is not a particular resident's contract. The consumer series may be missing even if wholesale prices are known.
- Both hourly rates require four valid quarter-hour values and use the arithmetic mean. Incomplete prices remain empty in CSV/null in API. Source provenance and retrieval errors are recorded in the JSON file; do not infer missing prices. For district economic analysis, the existing net wholesale cost remains `(residual import − residual export) × wholesale EUR/kWh`.
- `consumer_energy_cost_eur`, `reference_consumer_cost_eur`, `consumer_cost_saving_vs_reference_eur` in the advice CSV are estimates for the entire example device job bought at the example consumer tariff. Savings compare against the first feasible start; they exclude household PV allocation, fixed charges and actual contract terms. A missing required hour means a missing cost. New snapshots contain 192 recommendation/status records (12 scenarios × 4 jobs × 4 objectives); the historical 144 records remain supported.
- The local refresh optionally retrieves EnergyZero only in staging below `~/Noetsele_live_snapshots`; a manual run inside the repository does not retrieve EnergyZero. Do not copy raw tariff CSV/JSON, price-dependent outputs, or unredacted price-bearing screenshots from these snapshots into the repository unless redistribution rights are confirmed. The existing 30 December CC BY 4.0 SMARD evidence is retained. The committed [synthetic regression tests](../tests/test_retail_prices.py) contain no live tariff data and can be shared/reproduced.
