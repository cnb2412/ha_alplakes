# Specification: HA Alplakes

Status: Approved | Version: 0.6 | Date: 2027-01-01 | Brief: [docs/brief.md](../brief.md)

## 1. Scope
This version covers a Home Assistant custom integration, distributed through HACS. It provides the current surface water temperature of Alplakes lake basins as sensors. The user adds one or more basins through the Home Assistant UI. Each basin gets one temperature sensor (°C) that shows when data was last retrieved successfully. All values come from the Alplakes one-dimensional lake model; they are simulated, not measured. The integration gives the required attribution, follows the Alplakes fair-use rules, and bridges short Alplakes outages.

## 2. Glossary
| Term | Definition |
|------|------------|
| Alplakes | Lake data platform run by Eawag (SURF department). It publishes lake model output through a public API under CC BY 4.0. |
| 1D model | The Alplakes one-dimensional lake model (Simstrat). It gives one value per depth and time step for a whole basin and covers all Alplakes lakes. |
| Basin | The unit the user selects: a lake, or one part of a large lake that the 1D model treats on its own (e.g. Lake Lucerne – Urnersee). |
| Research variant | A 1D model entry run with data assimilation for research purposes (identifier suffix `_python_enkf`). |
| Basin name | The English name of a basin, maintained by this project (e.g. "Lake Lucerne – Urnersee"). |
| Known basin | A basin for which this project maintains a basin name. |
| Top layer | The shallowest depth of a basin that the 1D model computes (between 0.1 m and 1 m, depending on the basin). |
| Time step | A point in time for which the 1D model gives a value (currently every 3 hours). |
| Model series | The time steps of a basin retrieved from Alplakes. It includes model forecast time steps that lie in the future. |
| Water temperature sensor | The Home Assistant sensor entity the integration creates for one basin. |
| Last successful retrieval | The time at which the integration last received valid data for a basin from Alplakes. |
| Attribution | The credit text "Data: Alplakes, Eawag (CC BY 4.0)". |
| User documentation | The documentation published with the integration in its public repository. |

## 3. Actors
- **Lake swimmer**: adds a basin and reads its water temperature on a dashboard. Not a developer; installs through HACS and the UI.
- **Automation tinkerer**: uses the water temperature sensor as an input for automations and notifications. Depends on stable sensor identities.
- **Maintainer**: the owner. Runs the integration, publishes it through HACS and maintains it on a best-effort basis.
- **Home Assistant**: the host system. Shows the integration's UI, stores the configuration and records sensor history.
- **Alplakes API**: an external system that provides basin lists and model series. It is rate limited and has no availability guarantee.

## 4. Functional requirements
| ID | Requirement (MUST/SHOULD/MAY) | Rationale | Goals | Use cases | Status |
|----|-------------------------------|-----------|-------|-----------|--------|
| FR-001 | The system MUST let the user add a basin entirely through the Home Assistant UI, without editing configuration files. | Users are not developers. | G-01 | UC-001 | Active |
| FR-002 | The system MUST offer for selection every basin covered by the 1D model, except research variants, each shown with a human-readable name. | Users must be able to find their basin; research variants would confuse them. | G-01 | TBD | Deprecated (v0.2): Alplakes provides no names for split basins; replaced by FR-012. |
| FR-003 | The system MUST create exactly one water temperature sensor, with the unit °C, for each configured basin. | One well-defined value per basin. | G-02 | UC-001 | Active |
| FR-004 | The water temperature sensor MUST show the 1D model temperature of the basin's top layer at the latest time step that is not later than the current time. | Defines "current surface water temperature"; later time steps are forecasts. | G-02 | UC-002 | Active |
| FR-005 | The water temperature sensor MUST show the time of the last successful retrieval for its basin. | Lets users judge whether data is still arriving. | G-02 | UC-002 | Active |
| FR-006 | The system MUST let several different basins be configured at the same time, and MUST reject adding a basin that is already configured. | Multiple lakes; no duplicate sensors or duplicate requests. | G-05 | UC-001 | Active |
| FR-007 | When the user removes a configured basin, the system MUST remove its water temperature sensor. | Home Assistant integration conventions require clean removal. | G-04, G-05 | UC-004 | Active |
| FR-008 | If a retrieval fails, the water temperature sensor MUST keep showing the value for the current time from the most recently retrieved model series, and MUST become unavailable once 48 hours have passed since the last successful retrieval. | Bridges Alplakes outages without showing stale values indefinitely. A basin that Alplakes no longer offers counts as a failed retrieval. | G-03 | UC-005 | Active |
| FR-009 | The identity of each water temperature sensor MUST stay the same across Home Assistant restarts and integration updates. | Automations and history must not break. | G-03 | UC-003 | Active |
| FR-010 | The water temperature sensor MUST carry the attribution. | Required by the CC BY 4.0 license. | G-04 | UC-002 | Active |
| FR-011 | If the basins cannot be retrieved from Alplakes while the user adds a basin, the system MUST tell the user that Alplakes is unreachable, MUST NOT create a configuration, and MUST let the user try again. | A basin without data is of no use; no half-configured state. | G-01 | UC-001 | Active |
| FR-012 | The system MUST offer for selection every basin covered by the 1D model, except research variants; a known basin MUST be shown with its basin name, and an unknown basin with a readable form of its Alplakes identifier. | Users must find their basin, including split basins of large lakes; new basins remain selectable. | G-01 | UC-001 | Active |
| FR-013 | Until the first successful retrieval for a configured basin, its water temperature sensor MUST be unavailable. | No invented value before any data exists; FR-008 only covers an existing model series. | G-02, G-03 | UC-001 | Deprecated (v0.4): open whether a model series survives a Home Assistant restart; replaced by FR-015. |
| FR-014 | After a configured basin is removed, the system MUST NOT send further requests for it. | Fair use: NFR-003 only limits requests for configured basins. | G-03 | UC-004 | Active |
| FR-015 | Until the first successful retrieval for a configured basin since Home Assistant last started, its water temperature sensor MUST be unavailable, even if a model series was retrieved before that start. | No invented value without data; model series are not kept across restarts, as a restart during an outage is rare. | G-02, G-03 | UC-001, UC-005 | Active |

## 5. Non-functional requirements
| ID | Category | Requirement (measurable) | Rationale | Goals | Status |
|----|----------|--------------------------|-----------|-------|--------|
| NFR-001 | constraint | The integration MUST be distributed as a HACS custom integration from a public repository and MUST pass the validation checks that HACS and Home Assistant publish for custom integrations with zero errors. | Precondition for the HACS default store. | G-04 | Active |
| NFR-002 | usability | A first-time user MUST be able to add one basin, starting after installation through HACS, in under 5 minutes. | Brief goal and success metric. | G-01 | Active |
| NFR-003 | compliance | Not counting requests for the basin list and the first request for each configured basin after Home Assistant starts, the system MUST NOT send more than 24 requests per configured basin within any 24-hour window, and MUST NOT send another request within 1 hour after receiving an HTTP 429 response. | Alplakes fair-use rules; data changes once a day. Request history is not kept across restarts (FR-015), so the first request after a start cannot respect earlier requests. The basin list is only requested while the user adds a basin, and the user must be able to try again (FR-011). | G-03 | Active |
| NFR-004 | performance | In normal operation, new 1D model output MUST be shown by the water temperature sensor no later than 6 hours after Alplakes publishes it. | Keeps the value "current" while respecting NFR-003. | G-02 | Deprecated (v0.2): the publication time is not documented, so this is not testable; replaced by NFR-008. |
| NFR-005 | compliance | 100 % of requests to the Alplakes API MUST carry a User-Agent that names the integration, its version and its public repository URL. | Alplakes may block clients with generic User-Agents. | G-03 | Active |
| NFR-006 | reliability | The water temperature sensor MUST be available at least 99 % of the time over a swimming season (May–September), excluding periods in which the Alplakes API is unavailable. | Brief success metric. | G-03 | Active |
| NFR-007 | compliance | The user documentation MUST state all three of the following: (1) values are simulated by a lake model, not measured; (2) model accuracy varies by lake, with a link to Alplakes where accuracy per lake is shown; (3) the attribution. | License and honest presentation of the data. | G-02, G-04 | Active |
| NFR-008 | performance | In normal operation, the system MUST retrieve the model series of each configured basin at least once every 6 hours. | Keeps the value "current" whenever Alplakes publishes; within the NFR-003 limit. | G-02 | Active |

## 6. Data (conceptual)
- **Basin**: Alplakes identifier, top layer depth, and for a known basin its basin name. The identifier and depth come from Alplakes; basin names are maintained by this project. Not edited by the user.
- **Configured basin**: a reference to one basin, created by the user. At most one per basin (FR-006). Owns one water temperature sensor.
- **Model series**: for one basin, the time steps with water temperature at the top layer, including future (forecast) time steps. Kept until it is replaced by a newer retrieval; used only to determine the current value (FR-004, FR-008).
- **Water temperature reading**: the current temperature value (°C), the time of the last successful retrieval and the attribution. Belongs to one configured basin.

No entity contains personal data. Requests to Alplakes contain only basin identifiers, time ranges and the integration's User-Agent.

## 7. Use case index
| ID | Title | Source scenario | Status |
|----|-------|-----------------|--------|
| UC-001 | Add a basin | Lake swimmer sets up the integration through the UI (G-01, G-05) | Written |
| UC-002 | View the current water temperature | Lake swimmer checks the dashboard (G-02) | Written |
| UC-003 | Use the water temperature in an automation | Automation tinkerer triggers a notification on a temperature threshold (G-03) | Written |
| UC-004 | Remove a basin | User no longer needs a basin (G-05) | Written |
| UC-005 | Bridge an Alplakes outage | Alplakes API unavailable or rate limiting (G-03) | Written |

## 8. Won't have (this version)
- NG-01: Integration into Home Assistant Core.
- NG-02: Forecasts, depth profiles, time series or historical data import. (The model series is used internally only, to determine the current value.)
- NG-03: Other variables (currents, oxygen, chlorophyll, etc.).
- NG-04: Arbitrary coordinates / custom points within a lake.
- NG-05: Showing model metadata or uncertainty in the UI (origin documented only).
- NG-06: Custom dashboard cards, maps or visualisations.
- NG-07: Lakes or data sources outside Alplakes.
- NG-08: Guaranteed support, SLAs or a fixed release cadence.

## 9. Ambiguities to resolve
None.

## 10. Changelog
| Version | Date | Change | Breaking |
|---------|------|--------|----------|
| 0.1 | 2026-12-21 | Initial draft | no |
| 0.2 | 2026-12-23 | Added FR-011: clear error and no configuration when Alplakes is unreachable while a basin is added. | no |
| 0.2 | 2026-12-23 | Deprecated FR-002, replaced by FR-012: English basin names maintained by this project; unknown basins shown by a readable form of their identifier. Basin names are English only. | yes |
| 0.2 | 2026-12-23 | Clarified FR-008: a basin that Alplakes no longer offers is handled as a failed retrieval; behavior unchanged. | no |
| 0.2 | 2026-12-23 | Deprecated NFR-004, replaced by NFR-008: freshness is measured as a retrieval interval of at most 6 hours, because the Alplakes publication time is unknown. | yes |
| 0.3 | 2026-12-24 | Added FR-013: the water temperature sensor is unavailable until the first successful retrieval (gap found while writing UC-001). | no |
| 0.4 | 2026-12-24 | Added FR-014: no requests for a basin after it is removed (gap found while writing UC-004). | no |
| 0.4 | 2026-12-24 | Deprecated FR-013, replaced by FR-015: the sensor is unavailable until the first successful retrieval since Home Assistant last started; model series are not kept across restarts. | yes |
| 0.5 | 2026-12-25 | Changed NFR-003: the first request for each configured basin after Home Assistant starts is not counted against the request limit or the pause after HTTP 429, because request history is not kept across restarts (gap found in ADR-005). | yes |
| 0.6 | 2027-01-01 | Changed NFR-003: requests for the basin list are not counted against the request limit or the pause after HTTP 429, because FR-011 lets the user try again at once while adding a basin (gap found in STEP-04). | yes |
