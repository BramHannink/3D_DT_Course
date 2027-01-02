# Code

Scripts 01–06 are designed to run in order from the QGIS Python Console editor, with `final/models/qgis/Noetsele.qgz` open. No separate Python or pip dependencies have been required for the implemented QGIS workflow (QGIS bundled Python 3.12). Record the exact QGIS version before submission.

| Script | Inputs | Outputs | Status |
| --- | --- | --- | --- |
| [01_extract_buildings.py](01_extract_buildings.py) | Dissolved AOI and local 3DBAG GeoPackage directory | noetsele_buildings.gpkg | Executed successfully |
| [02_extract_roof_planes.py](02_extract_roof_planes.py) | Building inventory and local CityJSON directory | noetsele_roof_planes.csv; noetsele_roof_coverage.csv | Executed successfully after compression fix |
| [03_download_bag_data.py](03_download_bag_data.py) | Building extent; internet connection | Local bag_pand.geojson; bag_verblijfsobject.geojson | Executed successfully; raw exports stay outside Git |
| [04_link_bag_dwellings.py](04_link_bag_dwellings.py) | Building inventory and local BAG exports | noetsele_building_use.csv | Executed successfully |
| [05_estimate_pv_capacity.py](05_estimate_pv_capacity.py) | Roof metrics, BAG use and building footprints | noetsele_pv_roofs.csv; noetsele_pv_buildings.csv | Executed successfully |
| [06_create_pv_map.py](06_create_pv_map.py) | Building footprints and PV capacity results | noetsele_pv_map.gpkg | Executed successfully |
| [07_model_pvgis_generation.py](07_model_pvgis_generation.py) | PV roof/building capacity and PVGIS 5.3 API | 2023 hourly profiles, capacity groups, annual building yields and district hourly generation | Prepared; PVGIS maintenance until 2027-01-03; execution pending |
| [08_model_electricity_demand.py](08_model_electricity_demand.py) | Building inventory, neighbourhoods, dwelling counts, CBS 2023 benchmarks, E1A 2023 v1.02 CSV | Annual building and neighbourhood scenarios; 8,760 UTC hourly fractions and district demand estimates | Executed successfully; 8,760 UTC hours; committed outputs independently validated |
| [09_plot_demand.js](09_plot_demand.js) | Committed hourly scenario CSV | `05_demand_profiles.svg` | Completed; figure checked visually |
| [09_create_demand_map.py](09_create_demand_map.py) | Building footprints and annual demand scenario CSV | `noetsele_demand_map.gpkg` | Executed locally; GeoPackage and screenshot committed |
| [10_fetch_weather_forecast.py](10_fetch_weather_forecast.py) | Open-Meteo Forecast API | `noetsele_weather_forecast.csv` and `.json` (48 future hours) | Executed successfully; both source snapshot and CSV committed |
| [11_model_pv_forecast.py](11_model_pv_forecast.py) | Latest weather snapshot and screened PV capacities | 48-hour district, orientation group and building PV forecasts | Executed successfully; all three forecast totals checked |
| [12_fetch_day_ahead_prices.py](12_fetch_day_ahead_prices.py) | Energy-Charts / direct SMARD price data (NL), weather snapshot | Hourly price availability CSV and raw price JSON | Live SMARD retrieval successful (34/48 hours); outputs committed |
| [13_model_energy_balance.py](13_model_energy_balance.py) | 2023 demand reference, weather, PV and prices | 48-hour balance and summary (12 scenarios) | Executed; committed and independently validated |
| [14_plot_energy_balance.py](14_plot_energy_balance.py) | Hourly and summary balance CSVs | `07_energy_balance.svg` | Executed; committed SVG inspected |
| [15_generate_energy_advice.py](15_generate_energy_advice.py) | Hourly energy balance CSV | Ranked example job recommendations and candidate windows | Executed locally; outputs committed |
| [16_serve_api.py](16_serve_api.py) | Balance, recommendations and building CSVs | Local REST/JSON endpoints | HTTP-tested; student browser health/index verified |
| [17_export_3d_geometry.py](17_export_3d_geometry.py) | Original CityJSON tiles, roof coverage and PV building inventory | `models/3d/noetsele_lod22_geometry.json` | Executed locally; 2,332 buildings and 41,770 surfaces |
| [18_serve_viewer.py](18_serve_viewer.py) | Geometry JSON, existing API data, [viewer HTML](../viewer/index.html) | Local interactive 3D viewer and geometry endpoint | Initial WebGL render verified: 2,332 buildings, 119,028 triangles, 35 skipped surfaces (0 roofs) |
| [viewer/index.html](../viewer/index.html) (Step 19) | Existing hourly, scenario and advice REST endpoints | District dashboard, scenario layers and appliance advice | Initial 50% scenario and advice display verified |
| [20_refresh_forecasts.py](20_refresh_forecasts.py) | Static building/demand CSVs and current weather/price APIs | Validated local snapshot and viewer launch | Weather/PV live retrieval succeeded; initial price retrieval failed; no-price fallback tested, rerun pending |

Use **Plugins → Python Console → Show Editor → Open** and run the selected script. The first four steps prompt for local input/output folders when needed. Scripts protect existing output files against inadvertent overwrite; for reproduction, use a copy or move existing results aside.

Run script 07 in a terminal **outside QGIS** to keep the progress output visible. From the repository root, use `python -u final/code/07_model_pvgis_generation.py` (or the absolute path to the Python interpreter bundled with QGIS). Raw PVGIS responses are cached under `~/Noetsele_PVGIS_cache`; reruns reuse valid cached responses. No third-party Python packages are needed for this script.

Run script 08 with `Noetsele.qgz` open, explicitly using `runpy.run_path` with `run_name="__main__"` from the QGIS Python Console (assign the return value to `_` to avoid printing the module dictionary); select the original `profielen elektriciteit 2023 versie 1.02.csv` when prompted. This can be executed before script 07. The three output CSVs are described in [data README](../data/README.md).

Chart regeneration (optional): `node final/code/09_plot_demand.js` from the repository root (Node.js, no packages). For the demand map, run `09_create_demand_map.py` in QGIS with the project open; save the project afterwards.

Run script 10 outside QGIS: `python -u final/code/10_fetch_weather_forecast.py`. Each successful run refreshes the latest weather snapshot (CSV and JSON). No API key or extra Python packages required. The Windows system curl is used when available; HTTPS verification stays enabled. The JSON includes retrieval time and raw API response.

Run script 11 outside QGIS after script 10: `python -u final/code/11_model_pv_forecast.py`. It groups panel orientations as in script 07 and estimates plane-of-array radiation using [NOAA approximate solar position](https://www.gml.noaa.gov/grad/solcalc/solareqns.PDF), isotropic diffuse radiation and ground reflection ([Sandia PVPMC modelling guide](https://pvpmc.sandia.gov/app/uploads/sites/243/2022/10/Report-IEA-PVPS-T13-06-2017_PV_Performance_Modeling_Methods_and_Practices_SAND2017-2570-R.pdf)). Assumptions: albedo 0.20, NOCT 45 C, temperature coefficient -0.004/C, 14% system losses, assumed AC rating equals DC capacity. It uses uncalibrated simplified models, not measured output; no local shading or detailed inverter model. Successful runs refresh forecast CSVs. A stored older snapshot can be reproduced and is flagged if its first hour has passed.

Run script 12 outside QGIS after script 10: `python -u final/code/12_fetch_day_ahead_prices.py`. It aligns the Dutch market prices to the weather snapshot, requires four quarter-hour prices for each hourly average, preserves negative prices, and flags incomplete hours. If Energy-Charts fails, the script falls back to SMARD direct chart data; use `--smard` to skip Energy-Charts. Source: Bundesnetzagentur | SMARD.de (CC BY 4.0). Verify Energy-Charts response licence before publishing. Prices are wholesale only, not retail tariffs.

Run script 13 outside QGIS: `python -u final/code/13_model_energy_balance.py`. It matches the stored snapshots and averages the 2023 demand reference for the corresponding month, weekday and fixed CET hour (excluding the proxy). Three demand assumptions and four PV capacity fractions create 12 scenarios. District matching is idealized, not physical network flow or household self-consumption. Prices are used only for available hours; cost is indicative wholesale value, not a retail bill. No holiday or temperature-dependent demand adjustment.

Run script 14 outside QGIS: `python -u final/code/14_plot_energy_balance.py`. The resulting `final/media/screenshots/07_energy_balance.svg` plots the central scenario, full-capacity PV, published wholesale prices and the four PV capacity fractions. No additional libraries are required. Inspect the chart before committing it.

Run script 15 outside QGIS: `python -u final/code/15_generate_energy_advice.py` for the stored snapshot demonstration. For remaining future hours only, use `--live` after refreshing scripts 10–13; `--deadline` accepts an ISO timestamp with offset. Four illustrative constant hourly job profiles are ranked independently by wholesale cost proxy, district surplus use and maximum residual import during the job window. No actual household bill or physical network simulation is implied. Missing prices exclude windows from the cost objective only.

Run script 16 outside QGIS: `python -u final/code/16_serve_api.py`. Open `http://127.0.0.1:8000/api/v1` for the endpoint list. Use `/health`, `/scenarios`, `/hourly?demand=central&pv=100`, `/advice?demand=central&pv=100`, `/buildings` and `/buildings/{bag_id}` under the API prefix. Optional appliance and objective query filters apply to advice. This read-only local standard-library service has no pip dependencies. It cannot provide fresh forecasts without re-running data scripts and restarting. Stop with Ctrl+C; use `--port 8001` if needed. No public deployment or network exposure.

Run script 17 outside QGIS: `python -u final/code/17_export_3d_geometry.py`. Enter the folder containing the six original CityJSON tiles when asked (or provide `--tiles`). It supports compressed and uncompressed files, keeps polygon rings/holes and semantic surface types, and requires exact per-building roof count reconciliation. The output is custom viewer JSON in local RD/NAP coordinates, not a rendered or triangulated model yet. Source: © 3DBAG by tudelft3d and 3DGI, CC BY 4.0.

Run script 18 outside QGIS: `python -u final/code/18_serve_viewer.py`. Stop script 16 first (Ctrl+C). Open `http://127.0.0.1:8000/viewer` manually. Pinned Three.js 0.160.1 loads via jsDelivr (browser internet access required); Python requires no new package. The browser triangulates the exported polygon rings and joins building attributes by BAG ID. Use the layer selector and click buildings. Check rendered building count and skipped surface count; capture visual evidence after verification. The API routes remain available at the same origin. The stored forecast from 30 December is expired and explicitly labelled.

Step 19 updates the viewer HTML through the same script 18 server. Restart script 18 after pulling the file. Select the demand assumption and PV capacity fraction, choose an hour on the timeline and select appliance/objective. Prices are displayed only when available; the stored snapshot and advice start dates are identified as historical/expired where applicable. Building attributes remain annual/48-hour estimates, while the hourly cards represent the district. No real-time scheduling or network simulation.

Step 20: stop the viewer and run `python -u final/code/20_refresh_forecasts.py`. It reruns weather, generation, prices (Energy-Charts, then direct SMARD; explicit unavailable-price fallback), balance and live-as-of advice, validates the outputs and opens the viewer server with a new snapshot under `~/Noetsele_live_snapshots`. The committed evidence CSVs are untouched. Use `--refresh-only` to skip launching the viewer or `--latest` to reopen the last successful local snapshot; an expired snapshot is labelled. No periodic scheduling is implemented. Each new refresh needs an explicit run.

## Next implementation stages

Annual PV yields and weather-based forecast, scenario processing, REST service and 3D dashboard. Add dependency versions, tests and reproducible commands as they are developed.

Price resilience: script 12 `--allow-missing` writes unavailable hours when verified prices cannot be obtained. Script 20 enables this mode after trying both sources. Cost advice is withheld; solar and import-peak objectives remain available. Manual script 12 without this flag still fails when there are zero complete prices.
