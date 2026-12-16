# Midterm Assignment – Answer Sheet

**Student name:** Bram Hannink  
**Date:** 16 December 2026  
**Study case:** Predictive Neighbourhood Digital Twin for Solar Energy Potential and Electricity Demand – Noetsele, Nijverdal

## Preparation: existing Digital Twins

### Example 1: Helsinki Energy and Climate Atlas

**Link for access:** [City of Helsinki – Helsinki 3D](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d)

| Question | Answer |
|---|---|
| What is the goal of the Digital Twin? | Provide building-scale information on energy, heating demand and renewable energy opportunities. |
| What questions can it answer? | Which roof and wall surfaces have solar potential? How might building heating demand change? |
| What is positive? | The 3D geometry supports energy analysis rather than serving only as a visual background. Open data enables reuse. |
| What would you have done differently? | Add explicit hourly supply–demand comparison and uncertainty indicators if these are not already available in the selected view. |
| Who are the target audience and stakeholders? | City planners, housing companies, residents and energy solution providers. |
| How are outcomes measured? | Building-specific energy attributes, simulated heating demand and solar potential. I would also assess whether users can compare scenarios effectively. |

### Example 2: Rotterdam Open Urban Platform

**Link for access:** [Rotterdam – Open Urban Platform](https://www.rotterdam.nl/open-urban-platform-rotterdam); [Rotterdam in 3D](https://www.rotterdam.nl/rotterdam-in-3d)

| Question | Answer |
|---|---|
| What is the goal of the Digital Twin? | Combine urban information in a shared 3D digital environment to support initiatives and planning. |
| What questions can it answer? | Where are urban assets located and how can different spatial datasets be viewed together? |
| What is positive? | Its shared 3D representation and emphasis on data exchange support multiple applications. |
| What would you have done differently? | For an energy-specific application, provide a dedicated scenario dashboard with clearly defined energy indicators and data provenance. |
| Who are the target audience and stakeholders? | Municipality, businesses, educational institutions and residents. |
| How are outcomes measured? | The published description emphasises data availability and reuse; no quantitative outcome evaluation is reported there. Relevant evaluation measures could include accessible datasets and completed planning tasks. |

*The examples are based on the municipalities' public descriptions, not on independent testing of their interactive applications.*

## 1. Decision Making

### 1.1 Your study case

**Study case:** Noetsele, a residential district in Nijverdal, municipality of Hellendoorn. The intended AOI comprises Noetsele I and Noetsele II en III. An initial pilot of approximately 100 buildings/houses will test the methodology before scaling to the full area. Official CBS boundaries and BAG buildings counts will determine the final scope. Noetsele is particularly relevant because local electricity network reinforcement began there in 2026 ([Municipality of Hellendoorn, 17 April 2026](https://www.hellendoorn.nl/actueel/buurtaanpak-begonnen-verzwaring-elektriciteitsnet-in-noetsele/)).

**What is your Digital Twin goal?**

Develop a predictive 3D neighbourhood digital twin that estimates rooftop Solar potential, forecasts electricity demand and generation and compares electricity self-sufficiency under different solar adoption scenarios.

**What questions can your Digital Twin answer?**

- Which residential roofs have the greatest technical solar potential?
- How much electricity could Noetsele generate if all suitable residential buildings had solar panels?
- What electricity demand and generation can be expected during the next 24 hours?
- How do hourly and seasonal mismatches affect potential self-sufficiency?

**Who are your target audience and stakeholders?**

| Stakeholder | Who are they? | What would make them happy? | What do they demand from a Digital Twin? | Geoinformation literacy | Domain knowledge |
|---|---|---|---|---|---|
| Primary user | Municipal energy-transition policy officer | Evidence for prioritising rooftop solar support | Spatial potential, scenario comparison and understandable uncertainty | Medium – policy maps | High – energy policy |
| Residents / energy cooperative | Local households and community representatives | Understand local solar opportunities | Building selection, simple visualisations and accessible indicators | Low to medium – varied experience | Medium – varied experience |
| Distribution network operator | Regional electricity infrastructure stakeholder | Insight into modelled supply/demand timing | Aggregated hourly balance, assumptions and exportable indicators | High – spatial asset data | High – electricity systems |

*Stakeholder needs and literacy levels are proposed design assumptions; no interviews have been conducted.*

**Summary of the user requirements: what are the expected outcomes and measurements?**

The primary decision is where additional rooftop solar panels should be encouraged and whether increased solar adoption alone can substantially meet neighbourhood demand. Scenario analysis must distinguish annual generation-to-demand ratios from simultaneous local energy matching. It is not a network capacity assessment. The requirements are prioritised below (M = Must, S = Should, C = Could).

| User requirement | Functionality | Priority |
|---|---|---|
| Identify promising roofs | LoD 2.2 roof area, orientation, slope, suitability and solar capacity | M |
| Assess available electricity | Annual solar simulation and automatic weather-based 24-hour generation forecast | M |
| Assess electricity requirements | Hourly modelled household demand and 24-hour forecast | M |
| Compare interventions | Baseline assumption, 25%, 50%, 75%, 100% adoption and maximum rooftop capacity scenarios | M |
| Understand temporal mismatch | Hourly balance, annual matching KPIs and time slider | M |
| Explore spatial results | Interactive 3D building selection and thematic layers | M |
| Trust and reuse results | Source labels, reference sensor comparison, uncertainty and documented REST API | M |
| Improve technical potential estimates | Shadow analysis of nearby obstacles | S |
| Investigate temporal flexibility | Optional demand-shifting scenario | C |

Adoption percentages refer to suitable buildings with a standard installation capped by usable roof area; maximum capacity fills suitable area under the same constraints. Use repeatable selection and test alternative distributions. Existing solar adoption is not yet verified, so an assumed baseline must be labelled.

**How will you measure these outcomes?**

| Indicator name | Description | Unit of measurement | Frequency |
|---|---|---|---|
| Suitable roof area | Estimated usable area per building | m² | Per geometry/model revision |
| Solar capacity | Panel count × rated power | kWp | Per adoption scenario |
| Solar production | Modelled output by building and AOI | kWh/hour; MWh/year | Hourly; annual simulation |
| Electricity demand | Estimated gross demand for residential units | kWh/hour; MWh/year | Hourly; annual simulation |
| Annual generation ratio | Annual generation / annual demand × 100 | % | Annually, per scenario |
| Potential self-sufficiency | Sum of hourly matched energy / sum of demand × 100 | % | Selected day, month or year |
| Local solar utilisation | Sum of matched energy / sum of generation × 100 | % | Selected period, per scenario |
| Net import / export | Positive demand deficit / production surplus | kWh; peak kW | Hourly, aggregated per scenario |

## 2. Collection and Interactions

### 2.1 Data needs

| Data needed | Purpose in the Digital Twin | Available? | Open source or proprietary / sharing | Source and link | How collected / format |
|---|---|---|---|---|---|
| 3D building geometry | Roof calculations and visualisation | Publicly available | CC BY 4.0; credit © 3DBAG by tudelft3d and 3DGI, identify changes | [3DBAG](https://3dbag.nl/); [licence](https://docs.3dbag.nl/en/copyright/) | AOI tiles, CityJSON |
| Building / residential unit attributes | Building IDs, residential use, floor area | Publicly available | BAG extract CC0; check selected product metadata | [BAG catalogue](https://data.overheid.nl/dataset/basisregistratie-adressen-en-gebouwen--bag-) | BAG extract XML/GML or PDOK GeoJSON |
| Neighbourhood boundaries | Select AOI | Publicly available | Open; verify release-specific licence | [PDOK](https://www.pdok.nl/) / [CBS](https://www.cbs.nl/) | CBS Wijk- en Buurtkaart, GeoPackage |
| Residential energy statistics | Annual energy estimates | Partly – exact coverage to check | Public statistics; verify dataset terms and credit CBS | [CBS StatLine](https://opendata.cbs.nl/) | CSV/OData; electricity delivery by housing category |
| Historical solar resource | Annual PV simulation | Publicly available | Check service reuse and attribution before republishing | [PVGIS](https://re.jrc.ec.europa.eu/pvg_tools/en/) | API, JSON/CSV |
| Weather forecast | Hourly PV generation predictions | Publicly available | Open-Meteo data CC BY 4.0; free API for non-commercial use subject to limits | [Open-Meteo](https://open-meteo.com/) | Forecast API, JSON |
| P1 and solar measurements | Reference household calibration and validation | Partly – reported one year history; sampling unknown | Private; no raw public release or personal addresses | [Home Assistant REST API](https://developers.home-assistant.io/docs/api/rest/) | Local JSON/CSV |
| Elevation / obstacles (optional) | Shadow analysis | Publicly available | Verify AHN product licence before sharing | [AHN](https://www.ahn.nl/) | Raster/point cloud |
| Demand profiles and installation assumptions | Model other residential units | To generate | Self-generated; disclose assumptions and underlying source terms | Reference data and CBS | CSV/JSON; normalised hourly profiles |

Each dataset will have a version, source, retrieval date, licence, unit and processing record. The selected releases and remaining licences must be checked before copying data to the public repository. Private data stay local; synthetic public samples will support reproducibility. No access tokens will be committed.

## 3. Process and Analysis

### 3.1 How can the data interact with each other?

BAG building IDs link 3DBAG geometries to residential units; roof IDs identify individual roof planes. Residential units are counted separately from buildings to avoid assigning an entire shared roof to each apartment. Time-series records link to building/scenario IDs and timezone-aware timestamps. Spatial data use RD New (EPSG:28992) for calculations and geographic coordinates for GeoJSON output (RFC 7946). Hourly solar and demand estimates are combined in a common timeline, with measured, simulated and forecast values explicitly distinguished. Forecast issue time and missing-data flags are retained.

### 3.2 How can you process the data?

1. Extract valid roof surfaces; calculate area, azimuth and inclination. Apply documented suitability and usable-area factors, including a distinct flat-roof mounting assumption. Divide usable surface by panel footprint and round down to estimate count. This is screening-level potential, not a structural or installation assessment.
2. Estimate annual solar output under representative historical weather using PVGIS; use a weather-based solar model for the next 24 hours. Archive forecasts and compare them with actual reference solar measurements using MAE and bias.
3. Assign normalised hourly demand profiles to residential units using housing categories and annual consumption estimates. CBS grid delivery is not gross consumption; account for behind-the-meter solar use through documented correction or sensitivity scenarios. Reference demand can be reconstructed as grid import minus export plus solar generation when no other generation or storage complicates the balance. Validate a simple time-of-day/day-type baseline on held-out observations; one house cannot validate all neighbourhood demand.
4. Calculate total hourly generation G and demand D. Matched electricity = min(G,D); import = max(D−G,0); surplus = max(G−D,0). Divide summed hourly matched energy by summed demand or generation to calculate self-sufficiency or solar utilisation respectively (undefined for zero denominators). Compare scenarios under identical demand and weather assumptions. These aggregated values assume unrestricted exchange, no storage and no network losses; they cannot establish physical network feasibility.
5. Test sensitivity to usable roof area, solar losses and demand assumptions. Automatically update forecasts when new data arrive. Publish estimated results with uncertainty and provenance.

### 3.3 Flowchart

![Proposed modelling workflow](figures/workflow.png)

**Proposed system architecture**

![Architecture of the Noetsele twin](figures/architecture.png)

*Both Images are generated by AI*

### 3.4 Methods and tools

| Step | Method | Tool | Why this choice? |
|---|---|---|---|
| Acquire and inspect spatial data | Clip AOI and validate geometry | QGIS, 3DBAG CityJSON | Roof-resolved LoD 2.2 enables quantitative calculations of slope and orientation; LoD 1.2 lacks roof detail. |
| Analyse rooftop PV | Vector geometry and irradiance modelling | Python, PVGIS, weather API | Transparent assumptions and reproducible calculations |
| Integrate and store sensor data | REST ingestion, validation and hourly aggregation | Python, Home Assistant, SQLite | Local storage and limited deployment overhead for prototype |
| Model demand and scenarios | Representative profiles, hourly balance | Python | Reusable, testable methods across buildings |
| Provide services | HTTP REST / JSON, GeoJSON, OpenAPI | FastAPI | External clients can retrieve results independently of the UI |
| Visualise | Georeferenced 3D geometry and thematic styling | CesiumJS, glTF or OGC 3D Tiles | Interactive 3D selection and time-dependent results |

The proposed own service exposes building attributes, solar potential, forecasts and scenario results via GET /api/buildings, GET /api/forecast and POST /api/scenarios. API documentation and a reproducible example request will be provided. A static QGIS or Twinmotion visualisation is simpler and useful for exploration, but does not independently supply reusable, automatically updated model results. The web architecture better supports scenario analysis and external consumption.

## 4. Insights

### 4.1 UI mockup

![Conceptual Noetsele energy dashboard](figures/wireframe.png)

*Conceptual design only, generated by AI. Building shapes and chart curves are illustrative, not actual Noetsele results.*

### 4.2 User interaction and expected outcomes

The user selects a solar adoption scenario and date/hour, then switches between rooftop suitability, potential capacity, generation, estimated demand and net energy balance. Selecting a building reveals its attributes, assumptions and quality classification. Charts compare hourly demand and generation, and annual indicators show the effect of adoption. Forecast timestamps and missing-data warnings help the user interpret results. The intended outcome is evidence to prioritise promising roofs and identify where annual solar potential does not translate into temporal self-sufficiency.

**Weekly work plan and fallback**

| Period | Planned deliverable |
|---|---|
| Until 16 Dec | Midterm plan, confirm AOI/approval, data inventory and Track A exercise evidence |
| 17–23 Dec | Pilot geometry, building joins and roof analysis |
| 24–30 Dec | PV potential, historic simulation and forecast ingestion |
| 31 Dec–6 Jan | Demand profiles, reference validation and scenario engine |
| 7–13 Jan | REST service, integrated 3D dashboard and scaling if feasible |
| 14–20 Jan | Scenario sensitivity, robustness tests and demo |
| 21–29 Jan | Presentation/video by 22 Jan and final submission by 29 Jan |

## References

- City of Helsinki. [Helsinki 3D / Energy and Climate Atlas](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d).
- Municipality of Rotterdam. [Open Urban Platform](https://www.rotterdam.nl/open-urban-platform-rotterdam).
- Municipality of Hellendoorn. (2026, 17 April). [Buurtaanpak begonnen: verzwaring elektriciteitsnet in Noetsele](https://www.hellendoorn.nl/actueel/buurtaanpak-begonnen-verzwaring-elektriciteitsnet-in-noetsele/).
- Biljecki, F., Ledoux, H., & Stoter, J. (2016). An improved LOD specification for 3D city models. *Computers, Environment and Urban Systems, 59*, 25–37.
- University of Twente. (2026). *3D Modelling for City Digital Twins – Assignment Description and Assessment Rubric*.
- Technical documentation: [CityJSON](https://www.cityjson.org/), [FastAPI](https://fastapi.tiangolo.com/), [CesiumJS](https://cesium.com/platform/cesiumjs/).

