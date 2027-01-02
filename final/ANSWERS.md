# Final Assignment – Answer Sheet

**Student name:** Bram Hannink  
**Date:** _Submission date to be completed_  
**Working version:** 2 January 2027  
**Project:** Predictive Neighbourhood Energy Digital Twin – Noetsele, Nijverdal

> Work in progress. This document distinguishes completed processing from planned modelling and visualisation. The original midterm plan is in [midterm/ANSWERS.md](../midterm/ANSWERS.md).

## Area of interest

**Location:** Noetsele I and Noetsele II en III, Nijverdal, municipality of Hellendoorn, Netherlands.

**Why this area?** The project supports decisions concerning rooftop PV opportunities and neighbourhood-level hourly electricity supply and demand. See the midterm for the problem definition and stakeholder requirements. We began with the full two-buurt study area for geometry processing rather than the proposed 100-dwelling pilot, because the six selected tiles were manageable in the initial QGIS workflow. Full spatial tile coverage still needs to be independently verified.

## Description of methods

### Data

The completed steps use the CBS Wijk- en Buurtkaart 2026 version 1 (study area), 3DBAG v2025.09.03 (building geometries and roof surfaces), and PDOK BAG OGC API Features v2 (building and dwelling attributes). See [data/README.md](data/README.md) for precise sources, licences, access dates and derived files. CBS 2023 electricity delivery benchmarks and the 2023 standard electricity profile have been integrated into the district demand scenario model. Open-Meteo weather forecasts and Dutch day-ahead prices are integrated. The EnergyZero public API supplies an example consumer tariff for local runs only. Historical annual PVGIS generation and private household energy data are not yet integrated.

### Processing and modelling

#### Step 1 – Define the study area (completed)

A QGIS project was created using EPSG:28992 (Amersfoort / RD New), allowing metric spatial calculations. An initial WFS query to obtain the CBS neighbourhood geometries failed in QGIS; we instead downloaded the CBS GeoPackage and filtered the neighbourhood layer locally for Noetsele. The two selected neighbourhoods were exported to `noetsele_boundaries.gpkg`, then dissolved into one AOI (`noetsele_aoi.gpkg`). The original neighbourhood polygons were retained for statistical comparisons.

#### Step 2 – Select the building inventory (completed)

Six 3DBAG tiles were downloaded in CityJSON and GeoPackage formats: 8-848-712, 8-848-720, 9-856-712, 9-856-716, 9-856-720 and 9-860-712. The GeoPackage `pand` layers were processed using [01_extract_buildings.py](code/01_extract_buildings.py) in QGIS. Buildings were selected when a representative point within the footprint intersects the AOI. Complete footprints were retained, avoiding clipping at the boundary, and BAG identifiers were deduplicated. A total of 2,332 unique building footprints were extracted; no duplicated IDs were encountered. The output is `noetsele_buildings.gpkg`.

| 3DBAG tile | Selected buildings |
| --- | ---: |
| 8-848-712 | 262 |
| 8-848-720 | 123 |
| 9-856-712 | 518 |
| 9-856-716 | 1,353 |
| 9-856-720 | 62 |
| 9-860-712 | 14 |
| **Total** | **2,332** |

![Selected building footprints in Noetsele](media/screenshots/01_building_selections.png)

#### Step 3 – Extract roof geometry metrics (completed)

[02_extract_roof_planes.py](code/02_extract_roof_planes.py) decodes the CityJSON vertex transformation, matches selected buildings by BAG ID and processes LoD 2.2 roof surfaces. Polygon area is obtained from the 3D oriented area vector with interior holes subtracted; the surface normal determines slope and grid-north azimuth. Flat faces have no intrinsic azimuth. The script flags nonplanar and invalid geometry and records roof coverage per building.

The first execution failed because at least one file named `.gz` actually contained uncompressed JSON. The script was corrected to detect gzip compression from the file's byte signature. The subsequent execution produced 7,092 valid extracted roof faces for all 2,332 selected buildings, with zero skipped invalid faces and zero faces flagged as nonplanar by its checks. The sum of reported surface areas is 207,230.76 m² (all building uses combined); 1,968 faces have a slope of at most 5°. These are geometric measurements, not solar suitability results or an independent validation of reconstruction accuracy.

Outputs: `noetsele_roof_planes.csv` and `noetsele_roof_coverage.csv`.

#### Step 4 – Link residential building and dwelling attributes (completed)

[03_download_bag_data.py](code/03_download_bag_data.py) requests both BAG pand and verblijfsobject features from the PDOK OGC API. The query bbox is the selected building inventory extent plus 100 m, converted to WGS84. Pagination follows next links. The download returned 6,570 pand features and 5,395 verblijfsobject features. These raw files are kept locally, outside the public repository.

[04_link_bag_dwellings.py](code/04_link_bag_dwellings.py) links BAG building IDs and relation identifiers to the 3DBAG inventory. Dwelling counts are based on unique active verblijfsobject records with woonfunctie. All 2,332 selected building IDs matched BAG. The 1,497 unique active residential objects are linked to 1,327 buildings with residential or mixed use. One dwelling was linked to multiple buildings and is assigned once (to the lowest selected BAG ID) for demand accounting; this allocation is provisional.

| Building classification | Count |
| --- | ---: |
| Residential | 1,315 |
| Mixed residential | 12 |
| Non-residential | 86 |
| No verblijfsobject | 916 |
| Unknown / unresolved | 3 |
| **Total** | **2,332** |

The CBS 2026 buurtkaart household counts are 995 and 465 (1,460 households). This is only a plausibility check, because households and dwellings differ. A secondary comparison to published CBS 2025 dwelling-stock figures (1,025 + 473 = 1,498) differs from the model by one dwelling; the different reference dates and secondary source mean this is not proof of complete coverage. Confirm against a primary CBS extract before final submission. See [references](#references).

Output: `noetsele_building_use.csv`. No address fields or private household measurements are published.

#### Step 5 – Rooftop PV capacity screening (completed)

[05_estimate_pv_capacity.py](code/05_estimate_pv_capacity.py) combines roof metrics and residential classifications. It uses a provisional 450 Wp panel with 2 m² area, usable roof fractions of 65% for sloped and 45% for nearly flat roofs, and a 15° south-facing mounting assumption for flat roofs. It excludes steep (>60°), steeply north-facing (north ±45°, slope ≥15°), too-small or unsuitable-quality surfaces and non-residential/unknown buildings. The script uses an ellipsoidal bearing to correct RD grid azimuth to geographic north. The usable area is divided by panel area and rounded down per roof face. These are screening assumptions, not an actual panel layout, structural assessment, shading model or evidence of installed PV. The script ran successfully on 24 December 2026; the grid-to-true-north correction ranged from 0.8374° to 0.8562°. Sensitivity checks remain pending.

| Indicator | Result |
| --- | ---: |
| Roof area of residential/mixed buildings | 163,119.3 m² |
| Estimated usable surface | 79,890.0 m² |
| Eligible roof faces | 4,374 |
| Excluded north-facing faces | 791 |
| Excluded small faces | 243 |
| Excluded steep faces | 55 |
| Excluded building-use faces | 1,629 |
| Residential/mixed buildings with positive modelled capacity | 1,327 |
| Maximum estimated panel count | 37,792 |
| Maximum estimated installed capacity | 17,006.4 kWp |

The capacity and panel totals were also independently summed from the committed building output. All residential/mixed buildings have positive screening capacity under the chosen assumptions. This is not a guarantee of installation feasibility.

#### Step 6 – PV capacity map (completed)

[06_create_pv_map.py](code/06_create_pv_map.py) joins the screened capacity table to building footprints by BAG ID and applies a categorical map style. The 2D map distinguishes capacity bands, unknown use and non-residential buildings, and provides a visual check of the spatial distribution. The resulting GeoPackage is `noetsele_pv_map.gpkg`.

![Estimated rooftop PV capacity (kWp)](media/screenshots/04_solar_potential.png)

*Modelled screening capacity, not installed PV. Data: CBS and Kadaster; © 3DBAG by tudelft3d and 3DGI ([licence](https://docs.3dbag.nl/en/copyright/)).*

#### Step 7 – Annual PV generation (script prepared; execution pending)

The [PVGIS hourly script](code/07_model_pvgis_generation.py) groups eligible panel orientations into 15° inclination and 45° azimuth bins. At the centre of the district, it requests a 1 kWp hourly PV profile per group from PVGIS 5.3 (SARAH3, 2023, crystalline silicon, 14% system losses, free-standing mounting approximation, terrain horizon enabled). It scales each normalized profile by the modelled capacity and checks that summed hourly generation equals the sum of annual building estimates. The 2023 weather year is a historical scenario, not a long-term average or forecast. Hourly PVGIS powers are treated as representative over each one-hour UTC interval; finer time resolution and site-specific shading are not modelled. Raw API responses are cached outside Git; processing is not yet verified. Execution attempts encountered certificate and non-JSON response errors. JRC announced a service interruption from 23 December 2026 through 3 January 2027, with expected resumption on 4 January; this likely explains the non-JSON response. Demand modelling proceeds independently.

#### Step 8 – Residential electricity demand (completed)

CBS table 85999NED (2023, all dwelling types) provides mean annual grid delivery of 2,710 kWh per dwelling in Noetsele I and 3,550 kWh in Noetsele II en III; corresponding mean net deliveries are 1,840 and 1,980 kWh. These means were transcribed from the filtered StatLine table. Grid delivery excludes directly self-consumed PV and is not end-use demand; net delivery additionally reflects export and is floored at zero per connection. The two averages cannot establish exact PV self-consumption or export.

[08_model_electricity_demand.py](code/08_model_electricity_demand.py) assigns each building to one of the two neighbourhood polygons using its footprint representative point and counts only allocated dwellings to avoid double counting. It applies the corresponding CBS mean grid delivery and scales the shared 2023 E1A standard profile (Energiedatawijzer, v1.02). The supplied quarter-hour profile has been successfully parsed into 8,760 normalized UTC hourly fractions; the final UTC hour uses a flagged cyclic proxy to preserve annual totals. E1A is a reference allocation shape based on a weighted mix of small-connection categories, not measured 2023 load for Noetsele. The gross demand sensitivity scenarios use 0%, 20%, and 40% illustrative uplifts above annual grid delivery for self-consumed PV, with 20% as a provisional central scenario. These choices are uncalibrated; they do not represent confidence bounds. Dwelling stock/reference-year differences, non-residential demand and collective loads are not modelled. Spatial assignment and profile processing ran successfully on the local QGIS project. The committed hourly and building CSVs were independently summed and checked for 8,760 consecutive UTC hours, 2,332 unique building IDs and 1,497 allocated dwellings. The hourly and annual building totals agree to within 0.01 kWh (rounding). The final hour proxy flag occurs once.

| Neighbourhood | Allocated dwellings | Annual grid-delivery reference (MWh) | Central demand scenario (MWh) |
| --- | ---: | ---: | ---: |
| Noetsele I | 1,026 | 2,780.46 | 3,336.55 |
| Noetsele II en III | 471 | 1,672.05 | 2,006.46 |
| **Total** | **1,497** | **4,452.51** | **5,343.01** |

| Scenario | Annual demand (MWh) | Maximum hourly average power (kW) |
| --- | ---: | ---: |
| Low (+0%) | 4,452.51 | 1,056.62 |
| Central (+20%) | 5,343.01 | 1,267.95 |
| High (+40%) | 6,233.51 | 1,479.27 |

#### Step 9 – Demand visualisation (completed)

[09_plot_demand.js](code/09_plot_demand.js) creates monthly energy totals and mean hourly profiles based on the committed central scenario. December has the largest monthly modelled demand (547.26 MWh), June the smallest (382.75 MWh). The mean UTC-hour profile peaks at 17:00 (922.19 kW); winter demand is higher than summer and has a stronger evening peak. These patterns reflect the standard E1A profile, not a local measurement.

![Modelled residential demand profiles for 2023](media/screenshots/05_demand_profiles.svg)

[09_create_demand_map.py](code/09_create_demand_map.py) joins the annual per-building scenarios to the building geometry by BAG ID and classifies central demand in MWh per year. The student ran the script locally; the resulting GeoPackage, updated QGIS project and screenshot are committed. Buildings without allocated dwellings are labelled not modelled, not actual zero demand.

![Estimated annual residential demand by building](media/screenshots/06_electricity_demand.png)

*Central residential demand scenario, 2023; data: CBS, Energiedatawijzer, BAG; © 3DBAG by tudelft3d and 3DGI.*

#### Step 10 – Live weather forecast (completed)

[10_fetch_weather_forecast.py](code/10_fetch_weather_forecast.py) requests hourly solar irradiance (GHI, direct horizontal, DNI, DHI), temperature, cloud cover and wind speed from [Open-Meteo](https://open-meteo.com/en/docs) at the representative study-area centre. The script selects the next 48 complete UTC hours; radiation values represent the preceding hour and are assigned to the interval ending at the reported timestamp. Instantaneous meteorological variables are sampled at interval start. Retrieval time is recorded, not treated as model initialization time. This is a forecast stream independent of the historical PVGIS service. The parser was tested with synthetic data across year rollover, including missing-value rejection; The live retrieval succeeded on 30 December 2026 at 12:42:45 UTC. The snapshot spans 30 December 13:00 to 1 January 2027 13:00 UTC, with 48 complete intervals. Total horizontal irradiation in the two consecutive 24-hour blocks is 0.319 and 0.354 kWh/m². The selected model grid centre is 52.366°N, 6.467°E. Both the processed weather CSV and raw JSON snapshot are committed. Data licence: [CC BY 4.0](https://open-meteo.com/en/license).

#### Step 11 – Short-term PV generation forecast (completed)

[11_model_pv_forecast.py](code/11_model_pv_forecast.py) groups the screened roof capacities as in script 07 and calculates approximate solar direction using the [NOAA solar equations](https://www.gml.noaa.gov/grad/solcalc/solareqns.PDF). Direct irradiance is projected onto the tilted plane using sampled daylight incidence; diffuse sky and reflected irradiance use isotropic radiation and assumed ground albedo 0.20. Flat panels use supplied GHI. A simple NOCT cell-temperature model (45°C), power temperature coefficient −0.004/°C, system loss 14% and an assumed AC power cap equal to the DC nameplate convert irradiance to energy. This is a simplified, uncalibrated model; wind is recorded but not used in the cell temperature equation, local shading and actual equipment are not modelled. Reference: [PV performance modelling guide](https://pvpmc.sandia.gov/app/uploads/sites/243/2022/10/Report-IEA-PVPS-T13-06-2017_PV_Performance_Modeling_Methods_and_Practices_SAND2017-2570-R.pdf).

| Result (full screened-capacity scenario) | Value |
| --- | ---: |
| Capacity | 17,006.4 kWp |
| Forecast length | 48 hours |
| Orientation groups | 37 |
| Buildings | 2,332 |
| Forecast generation | 11.169 MWh |
| First 24h / second 24h | 5.489 / 5.680 MWh |
| Maximum hourly average power | 2,128.07 kW (31 December 09:00 UTC) |

The committed 48 hourly records, 1,776 orientation-group records and 2,332 building records have matching generation totals within 0.01 kWh. Forecast and weather timestamps match. These are predicted outputs for the stored weather snapshot and maximum screened PV scenario, not measured generation or currently installed capacity.

#### Step 12 – Day-ahead price integration (live retrieval successful)

[12_fetch_day_ahead_prices.py](code/12_fetch_day_ahead_prices.py) requests Dutch wholesale day-ahead prices from the [Energy-Charts API](https://www.energy-charts.info/api.html?c=DE&l=en) for the weather forecast window. The Dutch bidding-zone prices are published via SMARD under CC BY 4.0; the response licence is checked before use. Four complete quarter-hour prices are averaged per UTC hour to align with the hourly load and PV models. EUR/MWh is divided by 1,000 for EUR/kWh. Future unpublished or incomplete hours remain unavailable; no price extrapolation is made. Market price retrieval time and weather retrieval time are stored separately. These values exclude retail surcharges, tax and VAT; they are not actual residential bills. Synthetic tests verified negative prices, missing values and licence checks. Energy-Charts returned HTTP 503; the script was extended with a direct [SMARD](https://www.smard.de/) fallback (Dutch price filter 256). The student successfully retrieved 34 of 48 complete forecast hours on 30 December 2026 at 13:03:52 UTC; 14 were unavailable. Available hours start at 30 December 13:00 UTC and end with the 31 December 22:00 UTC interval. The hourly minimum was 71.68 EUR/MWh at 31 December 02:00 UTC and maximum 158.38 EUR/MWh at 30 December 16:00 UTC. Source: Bundesnetzagentur | SMARD.de, CC BY 4.0. CSV and JSON from this historical SMARD snapshot are committed; all 48 CSV timestamps and price values match the combined balance input.

**Price-source resilience and tariff separation (2 January 2027).** Energy-Charts and direct SMARD both failed to provide prices during a current forecast refresh. Script 12 now prioritises Energy-Charts, then direct SMARD for missing hours, and uses the EnergyZero public price API in local staged refreshes only. It also requests EnergyZero when the wholesale series is complete, to obtain the separate consumer example rate. Each hourly value requires four valid quarter-hour intervals from one source; no mixing of partial hours, extrapolation or zero filling is allowed. EnergyZero `base` is the wholesale market price excluding tax, VAT and supplier surcharges. `all_in_with_vat` is the EnergyZero consumer example rate including VAT and surcharges, not the actual tariff of every household. Both are returned in EUR/kWh; the market series is normalised internally to EUR/MWh and then converted back for the hourly output. The hourly CSV records availability independently for both price types; raw source and per-hour provenance are stored in JSON. No API key is required. The student's 2 January console confirms that the fallback provided complete price hours and allowed the automatic refresh to finish despite the two primary-source failures. Live API retrieval and a historical price comparison were tested before extending the consumer rate; subsequent tests verified both price streams and complete-hour alignment. EnergyZero's data reuse licence has not been confirmed, so raw prices, consumer tariffs and derived price-dependent results must remain local, including screenshots displaying those values. Only implementation and synthetic tests are published. See [EnergyZero API documentation](https://docs.api.energyzero.nl/docs/api/swagger/public/energy-market-service-get-prices/) and the [data inventory](data/README.md).

#### Step 13 – Hourly district energy balance (executed locally)

[13_model_energy_balance.py](code/13_model_energy_balance.py) aligns the same 48-hour weather, PV and price snapshots by UTC timestamp and retrieval metadata. It estimates demand from mean 2023 reference hours with the same month, weekday and fixed CET hour, excluding the flagged annual boundary proxy. No holiday-specific or current-temperature demand adjustment is made. Three demand assumptions and four uniform capacity fractions (0%, 25%, 50%, 100% of screened capacity, not fractions of actual installed systems or households) create 12 scenarios. Per hour, district matching is the minimum of demand and generation; residual import/export are the positive deficits/surpluses. This is idealized aggregate matching, not physical grid flows or household self-consumption. Indicative net wholesale cost is calculated only for hours with published prices; it excludes retail terms and is not a household bill. Synthetic tests checked conservation, year rollover, missing and negative prices, and inconsistent snapshots. The student executed the script successfully: 576 hourly scenario records, 12 scenarios, 34 priced hours. The historical CSVs are committed; independent checks verified all 576 unique scenario-hour records, 12 summaries, hourly energy conservation and price alignment. In the 2 January extension, the consumer rate and its availability/source are propagated separately through the hourly balance; the district net wholesale cost formula remains unchanged. This distinction prevents a household tariff from being incorrectly applied to district-level residual energy flows.

| Screened capacity fraction | Demand (MWh) | PV (MWh) | Residual import (MWh) | Residual export (MWh) | Demand matched (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0% | 34.798 | 0.000 | 34.798 | 0.000 | 0.0 |
| 25% | 34.798 | 2.792 | 32.005 | 0.000 | 8.0 |
| 50% | 34.798 | 5.585 | 29.745 | 0.532 | 14.5 |
| 100% | 34.798 | 11.169 | 27.521 | 3.893 | 20.9 |

*Central demand, 30 December 2026 13:00 to 1 January 2027 13:00 UTC. Values are rounded from the student-reported console output.* At full screened capacity, PV generation exceeds demand in some individual hours, yet the district still has residual import in other hours. The estimated matching covers 20.9% of demand in this winter snapshot. These are neither annual results nor measured energy or network congestion.

#### Step 14 – Energy-balance visualisation (completed)

[14_plot_energy_balance.py](code/14_plot_energy_balance.py) generates an SVG figure with the 48-hour demand and full-capacity PV profiles, day-ahead prices (unavailable intervals shaded), and demand matching/import/export comparisons for all four central capacity scenarios. The standard-library SVG generation and missing-price handling were tested with synthetic data. The student generated and committed the SVG; it was inspected visually and the displayed results agree with the reported balance. 

![48-hour energy balance, prices and capacity comparison](media/screenshots/07_energy_balance.svg)

#### Step 15 – Flexible appliance scheduling (executed locally)

[15_generate_energy_advice.py](code/15_generate_energy_advice.py) ranks all feasible uninterrupted hourly start windows for four illustrative jobs: dishwasher (1 kWh/2 h), washer (0.8 kWh/2 h), dryer (2 kWh/2 h), and EV charging (22 kWh/4 h). Constant hourly load is assumed; these are not measured profiles. The original snapshot evaluated three independent objectives: minimum wholesale energy cost proxy (sum of job kWh × published hourly price; only fully priced windows), maximum incremental district surplus use (sum of min(job kWh, baseline residual export)), and lowest maximum hourly residual import during the job window after adding the load. The latter is a district import proxy, not a network constraint or proof of congestion relief. All jobs are independent additional loads; no simultaneous deployment, actual shift of a measured baseline load or household PV allocation is modelled in the original snapshot. Ties are broken deterministically using secondary objectives and start time. Default evaluation starts at the first whole hour after both source retrieval times, with optional live as-of time and deadline; an expired window is rejected. Missing prices remain unavailable for non-price objectives. The script was tested against the committed balance data: 144 recommendation records and 2,184 candidate windows; ranking, conservation, missing price handling and expiry verified. The student executed the same snapshot demonstration successfully (144 recommendation records, 2,184 candidate windows). In the central/full-capacity scenario, the dishwasher/washer/dryer cheapest start time was 31 December 02:00 UTC, whereas the maximum-surplus and minimum-window-peak start was 10:00 UTC. EV charging was cheapest at 01:00 UTC (EUR 1.61 indicative wholesale value); maximum surplus use at 08:00 UTC (75% of the example 22 kWh, EUR 2.09); the lowest window import peak was on 1 January 09:00 UTC with unpublished prices and 50% surplus use. The historical wholesale-only advice and candidate CSVs are committed.

**Consumer appliance cost extension (2 January 2027).** A fourth objective, lowest consumer cost, has been added. For a feasible start hour `s`, the estimated cost is `C(s) = Σ e[i] × p_consumer(s+i)`, where `e[i]` is the example hourly job energy in kWh and `p_consumer` is the EnergyZero all-in EUR/kWh example. Wholesale cost uses the same formula with the wholesale series. A full job must have complete prices for the relevant objective; unavailable costs remain null. The reference is the first feasible start in the forecast window. Estimated consumer saving is `C(reference) − C(recommended)`; a negative result denotes a higher cost than the reference. The estimate assumes the entire job energy is purchased from the grid, with no deduction for district surplus or individual rooftop PV. It excludes fixed contract costs and is not a household bill. The display also reports recommended local start time and time remaining until start, alongside duration, energy and district surplus matching.

The expanded inventory has 12 scenarios × 4 jobs × 4 objectives = **192 recommendation/status records**; candidate windows are not multiplied by objective. The historical 144-record snapshot remains readable. [Synthetic regression tests](tests/test_retail_prices.py) passed for distinct cheapest windows, consumer cost and savings, independent unavailable-price handling, unchanged wholesale balance, legacy snapshots and API responses. The actual EnergyZero response was checked for both tariff streams without publishing prices. The new implementation has been committed; the student ran the updated dashboard on 2 January 2027 and confirmed the paired price cards and lowest-consumer-cost EV advice. A second local screenshot on 2 January confirms that wholesale cost, example consumer cost, first feasible start cost, savings and countdown are displayed. Subtracting the displayed recommended cost from the displayed reference cost yields the displayed saving, to cent precision. The specific tariff-derived amounts and screenshots are retained privately, not published.

#### Step 16 – Own REST/JSON service (executed and verified)

[16_serve_api.py](code/16_serve_api.py) provides versioned read-only endpoints on localhost for snapshot metadata, 12 scenario summaries, hourly balance, appliance recommendations, and 2,332 joined building records. Instead of the originally proposed FastAPI dependency, the first working prototype uses Python's standard-library HTTP server to run directly with the existing QGIS Python installation. It binds to 127.0.0.1 only; it is not an internet deployment. It loads consistent CSV snapshots on startup, preserves missing numeric values as JSON null, and flags expired forecast windows. A local HTTP test using the committed data and regenerated advice confirmed valid endpoints plus HTTP 400 for invalid parameters and 404 for absent building IDs. The student ran the service locally and supplied browser evidence showing HTTP JSON responses for the API index and health endpoint with status ok, 2,332 buildings, 12 scenarios and 144 advice records. Screenshot files are to be committed as evidence. The geometry route and refresh process were subsequently added (Steps 18–21). API v1.1 now exposes separate hourly consumer-price fields and consumer cost/saving fields in advice; old snapshots without retail data return null/unavailable and remain compatible.

#### Step 17 – Prepare 3D geometry for the interactive viewer (executed locally)

[17_export_3d_geometry.py](code/17_export_3d_geometry.py) selects the same LoD 2.2 buildings from the six original CityJSON tiles using the full BAG IDs and source-tile information in the roof coverage CSV. BuildingPart precedence matches script 02; roof counts must reconcile for every building. The custom JSON viewer input retains polygon rings and holes, roof/wall/ground semantic types and per-building vertex indices. Positions are stored in metres relative to a shared RD/NAP origin with millimetre rounding. This is derived viewer input, not a standard CityJSON or glTF file; triangulation and visualization are later stages. Synthetic tests covered solid, multisolid, multisurface, holes, gzip and uncompressed files, part selection and missing IDs. The student successfully exported all 2,332 LoD 2.2 buildings (2,333 ground, 32,345 wall and 7,092 roof surfaces; 41,770 total) with every per-building roof count reconciled. The 3.68 MiB viewer JSON has origin RD/NAP [227000, 486000, 0] m and local bounds [102.964, −725.093, 8.829] to [1764.782, 1069.709, 35.479] m. Local output is saved; repository verification is pending.

#### Step 18 – Interactive 3D energy viewer (initial rendering verified)

[18_serve_viewer.py](code/18_serve_viewer.py) serves [the viewer](viewer/index.html), the geometry endpoint and the existing REST service from one localhost origin. The prototype uses pinned Three.js 0.160.1 via jsDelivr rather than the earlier proposed CesiumJS, since a local metre-based scene can display the original RD/NAP geometry without conversion to a global globe. It verifies exact building-ID agreement, projects each polygon to its dominant plane for hole-aware triangulation, retains 3D vertex heights, and batches triangles into one mesh with face-to-building picking. The user can rotate, pan, zoom and select a building or choose colour layers for screened PV capacity, central annual demand and full-capacity 48-hour PV forecast. Skipped/invalid surfaces are counted and shown; the flat background is not a terrain model. The viewer identifies expired stored snapshots and does not present them as live data. HTTP routes and ID validation passed synthetic tests, JavaScript syntax checked; the student's screenshot on 2 January 2027 confirms successful WebGL rendering of 2,332/2,332 buildings, 119,028 triangles and 17.01 MWp screened capacity. Triangulation skipped 35 of 41,770 surfaces (0.084%), including zero roof surfaces; these omissions are reported, not silently filled. Picking and layer-switching still require user verification. The screenshot is to be committed as evidence.

#### Step 19 – Interactive scenario and hourly dashboard (initial visual verification)

The viewer now requests the existing hourly and advice API endpoints using the selected demand assumption and PV capacity fraction. The user can explore each of 48 stored hours with a slider, compare district demand, generation, residual imports and exports, and view available wholesale and example consumer prices separately, with independent appliance start advice. A 48-hour chart highlights unavailable price periods; displayed time labels use Europe/Amsterdam. Building layers and details update for the selected demand and PV assumptions; building demand is annual and generation is a 48-hour value, not building-level hourly measurements. The camera fit and viewport layout were adjusted after inspecting the initial screenshot. Static HTML/control-ID checks and JavaScript syntax passed. The student's screenshot on 2 January verifies the central/50% scenario, 8.5 MWp, 34.8 MWh demand, 5.58 MWh PV generation and 14.5% matching, along with a displayed hourly balance, price and dishwasher solar-surplus recommendation. The screenshot confirms the scenario and advice display; other slider positions and building picking still require explicit user tests. No actual device control or live alert delivery is implemented. The 2 January viewer extension adds two labelled price cards, price coverage per tariff, a lowest-consumer-cost objective, estimated device costs and savings against the first feasible start. JavaScript syntax and backend tests passed. A student screenshot on 2 January confirms all 2,332 buildings render, the central-demand/25% PV scenario is selected, both price cards show data, the two coverage counters are displayed and the lowest-consumer-cost electric-car objective returns a start time. A second screenshot confirms the lower cost and savings rows, countdown and explanatory assumption text for the EV consumer-cost objective. The displayed saving reconciles to the difference between the two displayed consumer costs. Other appliances/objectives and additional interactions still require explicit browser checks. The screenshot contains local-only tariff values and is retained privately, not committed. Existing historical screenshots show the earlier wholesale-only design.

#### Step 20 – Reproducible forecast refresh pipeline (implemented)

[20_refresh_forecasts.py](code/20_refresh_forecasts.py) runs scripts 10, 11, 12 (Energy-Charts, direct SMARD and local EnergyZero fallback/consumer rate), 13 and 15 (live as-of) in sequence using copies of four static input CSVs. Outputs are produced in a staging directory under the user's local home folder, validated through the REST loader and checked against geometry IDs. Successful runs retain an individual snapshot with SHA256 file provenance and atomically update a latest pointer; failed runs do not select partial data or overwrite the committed 30 December evidence. The script starts the existing viewer with the newly validated data directory; optional refresh-only and latest modes are available. Synthetic staging, failure and pointer tests passed; the first current external API run on 2 January 2027 successfully retrieved 48 weather hours (2 January 13:00 to 4 January 13:00 UTC) and calculated 39.105 MWh full-capacity PV generation, but SMARD provided no prices for the requested interval, so staging was correctly discarded. The pipeline was revised to try both price sources and explicitly allow unavailable prices if neither yields a verified complete hour. No fictitious values or old prices are used; the price CSV has 48 unavailable hourly rows, the raw metadata records the failed attempts, and no price-based advice is issued. Solar surplus and import-peak advice remain available. Synthetic end-to-end testing confirmed 576 balance records, 12 summaries, 48 unavailable cost advice records and 96 available non-cost advice records, as well as successful API loading. The revised live run succeeded on 2 January 2027: weather retrieved 12:41:46 UTC, price attempt 12:43:22 UTC (0/48 verified hours; both sources unavailable), and snapshot activated with 2,332 buildings, 12 scenarios, 144 advice records and 2,232 candidate windows. Forecast period 2 January 13:00 to 4 January 13:00 UTC. In the central/full-capacity scenario, 35.147 MWh demand, 39.105 MWh PV, 23.818 MWh residual import and 27.776 MWh residual export give 32.2% hourly demand matching. This illustrates that a 48-hour net energy surplus does not imply absence of hourly import. All price recommendations were unavailable, while the independent solar-surplus objectives selected 3 January 08:00 UTC in the central/full-capacity scenario. The local snapshot was validated and the viewer server started; the original historical evidence remains untouched. Do not archive EnergyZero-derived prices, costs or price-bearing screenshots to GitHub without confirmed reuse permission. Step 20 is a one-command workflow. The browser continues to identify expired snapshots.

#### Step 21 – Periodic forecast refresh (implemented)

[21_run_auto_refresh.py](code/21_run_auto_refresh.py) serves the latest validated local snapshot (or committed evidence when no local snapshot exists) and runs the refresh pipeline in a background worker every 60 minutes by default, with a configurable minimum of 15 minutes. A successful refresh replaces the in-memory model atomically; failed source updates that prevent validation leave the previous model available. The HTTP handler retrieves one consistent model reference per request. The browser checks snapshot metadata every 30 seconds, reloads when the source snapshot changes and preserves the selected scenario/layer/appliance/objective. The service remains local and runs only while the terminal is open. Synthetic tests confirmed HTTP snapshot switching without restart, retaining old data after a simulated failure and stopping the loop; JavaScript syntax checked. A student-reported run on 2 January with the EnergyZero fallback confirmed successful immediate background refresh, new snapshot activation, HTTP 200 responses and automatic browser reload; the next refresh was scheduled 60 minutes later. A full unattended interval still needs verification; the consumer-price cards, EV start recommendation and full cost/savings panel are verified locally through two screenshots. The updated pipeline validates 192 advice records per freshly generated snapshot and preserves the 144-record historical snapshot.

#### Further processing (planned)

Historical annual PV generation execution, unattended periodic refresh verification, additional appliance/objective and dashboard interaction tests, terrain/context modelling and model validation remain to be completed.

### Visualization

The QGIS project displays the selected AOI, building footprints and PV and demand maps. The local Three.js dashboard renders the 2,332 LoD 2.2 buildings and joins their energy attributes using BAG IDs. It includes a time slider, scenario controls, district balance and appliance advice (Steps 18–21). Terrain, roads, detailed surroundings and individual household measurements are not yet modelled. The consumer-price cards, EV recommendation and full cost/saving panel are student-verified. Other appliances and objectives still need browser checks.

### How to reproduce

- Software used so far: QGIS (record exact version from Help → About), bundled Python 3.12 (shown in the QGIS traceback), GitHub Desktop (record version if needed).
- Clone this repository and open [Noetsele.qgz](models/qgis/Noetsele.qgz).
- Use the source links in [data/README.md](data/README.md) to obtain the original CBS, 3DBAG and BAG datasets. Keep large originals and raw address records outside the public repository.
- Open the QGIS Python Console editor and run scripts 01–06 in order, following the [code README](code/README.md). Scripts do not intentionally overwrite existing outputs; if reproducing, work on a copy or move previous output files aside.
- The existing GeoPackages and CSVs are already available as intermediate results. Run script 07 separately in a Python terminal (see [code README](code/README.md)); its results are pending.
- To run the live viewer after pulling the latest code: `python -u final/code/21_run_auto_refresh.py --refresh-now` from the repository root, then open `http://127.0.0.1:8000/viewer`. Keep PowerShell running; Ctrl+C stops the process. Live EnergyZero outputs remain outside Git. To reproduce the new price and advice logic without API calls: `python final/tests/test_retail_prices.py`.

## Results

### Screenshots

The building selection screenshot is embedded in Step 2. Additional evidence to collect: a clean map of the AOI and building selection, roof metric table or thematic map, BAG dwelling classification map or summary, and later the live forecast and final dashboard. Capture screenshots as each stage is verified, rather than at the end. Include attribution on maps: CBS and Kadaster; © 3DBAG by tudelft3d and 3DGI ([licence](https://docs.3dbag.nl/en/copyright/)).

### Video of the final visualization

**Video:** _Pending final demonstration._

### Model files or code

**Delivered in:** [code/](code/) and [models/](models/). Intermediate results are in [data/processed/](data/processed/). The [local 3D dashboard](viewer/index.html), [REST API](code/16_serve_api.py) and [automatic refresh runner](code/21_run_auto_refresh.py) are implemented. The historical reproducible evidence remains in the repository; local live snapshots are not published.

**Live demo (optional):** Local viewer at `http://127.0.0.1:8000/viewer` after launching the refresh runner. No public deployment is configured.

## Questions

### 1. Why was this method selected?

QGIS, Python and CityJSON provide a reproducible workflow for selecting buildings and deriving true 3D roof metrics. Unlike a manual workflow in Blender or Twinmotion, the scripts preserve BAG identifiers and allow calculations to be repeated for many buildings. The original WFS approach was replaced by a downloaded CBS GeoPackage after connection/query errors. This is a practical fallback, not a change to the project objective. A complete assessment of alternatives will follow after the dashboard is implemented.

### 2. What LOD will be reached, and why?

LoD 2.2 is used for roof analysis, as sloping roof faces are necessary for calculating orientation, surface area and slope. LoD 1.2 provides a simpler extruded representation and is less suitable for this purpose. The final visualisation must demonstrate that detail is useful for answering the energy planning questions rather than merely decorative.

### 3. What sensor information can be integrated into your 3D model to call it a Digital Twin model?

| Sensor or data stream | What it measures | Concrete application | Status |
| --- | --- | --- | --- |
| Weather forecast | Predicted irradiance and temperature | 48-hour PV generation forecast | Implemented |
| Home Assistant P1 and PV data | Reference dwelling grid electricity and PV generation | Model calibration/validation; not representative of all Noetsele homes | Planned |
| CBS electricity statistics | Aggregated electricity delivery | Annual demand scaling, with assumptions about behind-the-meter solar use | Implemented |
| Day-ahead prices | Published Dutch market prices and an example consumer tariff | Economic scenario analysis and estimated appliance scheduling | Implemented; paired price cards and EV recommendation verified locally |

### 4. What services, standards and applications are possible?

CityJSON preserves the 3D geometry and roof semantics; GeoPackage stores metric spatial results; the BAG OGC API Features service was consumed to obtain building and dwelling records. A local standard-library REST/JSON service is implemented and HTTP-tested; it exposes building attributes, forecast, scenario and advice results for other applications. It replaces the planned FastAPI prototype to avoid extra dependencies. Student local API execution and connection to the Three.js application are verified. The API also supports separately estimated consumer appliance costs and wholesale district value. Potential applications include identifying candidate roofs and comparing neighbourhood energy balance under different PV adoption assumptions.

### 5. Who can be a logical user of your model?

A municipal energy-transition policy officer is the primary target user; local residents/cooperatives and the grid operator are secondary users. See the midterm for the proposed stakeholder needs. No stakeholder interviews have been conducted.

### 6. If you had more time, what would your next steps be to improve your 3D model?

_Pending final evaluation._ Potential improvements include detailed shadow modelling, validation with additional measured households, and more precise panel placement; these are not yet completed.

## How did I use AI? (working notes)

ChatGPT was used as a programming and documentation assistant to draft PyQGIS/Python scripts, explain QGIS steps and help troubleshoot errors. The student ran the scripts on the local data, checked the output and committed the resulting files. Example: the roof reader originally assumed that the .gz filename guaranteed compression. A `BadGzipFile: Not a gzipped file (b'{"')` traceback showed the assumption was false. The revised script checks the file signature, after which the student reported valid roof outputs for all selected buildings. A later example is the user's observation that the displayed wholesale price differed from consumer price websites. The project was revised to distinguish the two price definitions, validate both streams and add a consumer-cost objective. ChatGPT implemented and ran synthetic regression tests; the user verified the earlier EnergyZero fallback locally, and supplied a screenshot confirming the updated paired price cards and EV recommendation. A second screenshot verifies the cost/savings panel and the displayed calculation; other appliances/objectives remain to be tested. These notes describe observed use; further critical evaluation will be added before submission.

## References

- CBS. (2026). [Wijk- en buurtkaart 2026, versie 1](https://www.cbs.nl/nl-nl/dossier/nederland-regionaal/geografische-data/wijk-en-buurtkaart-2026).
- 3DBAG. (2025). [3DBAG downloads and documentation](https://3dbag.nl/en/download); [copyright and licence](https://docs.3dbag.nl/en/copyright/).
- Peters, R., Dukai, B., Vitalis, S., van Liempt, J., & Stoter, J. (2022). Automated 3D reconstruction of LoD2 and LoD1 models for all 10 million buildings of the Netherlands. *Photogrammetric Engineering & Remote Sensing, 88*(3), 165–170. https://doi.org/10.14358/PERS.21-00032R2
- PDOK/Kadaster. (2026). [BAG OGC API Features](https://api.pdok.nl/kadaster/bag/ogc/v2).
- European Commission, Joint Research Centre. [PVGIS 5.3 API documentation](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en).
- CityJSON. [Specification](https://www.cityjson.org/specs/).
- Open-Meteo. [Weather Forecast API](https://open-meteo.com/en/docs).
- Fraunhofer ISE. [Energy-Charts API](https://api.energy-charts.info/); Bundesnetzagentur. [SMARD](https://www.smard.de/) (NL market prices, CC BY 4.0).
- EnergyZero. [Public API – GetPrices](https://docs.api.energyzero.nl/docs/api/swagger/public/energy-market-service-get-prices/). Accessed 2 January 2027; redistribution licence unverified, live data kept local.
- Secondary plausibility check (CBS 2025 figures): [AlleCijfers, Noetsele I](https://allecijfers.nl/buurt/noetsele-i-hellendoorn/) and [GeoMap, Nijverdal West](https://geomap.nl/wijk/wk016303/). Replace or supplement these with the primary CBS data before final submission.
