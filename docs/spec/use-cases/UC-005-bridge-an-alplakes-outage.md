# UC-005: Bridge an Alplakes outage

Status: Draft | Date: 2027-01-01 | Spec version: 0.6

**Primary actor:** Alplakes API (triggers by failing); observed by the lake swimmer
**Goals:** G-03
**Covered requirements:** FR-008, FR-015
**Related NFRs:** NFR-003, NFR-006

**Preconditions:** A basin is a configured basin (UC-001), and at least one retrieval for it has succeeded since Home Assistant last started.
**Trigger:** A retrieval for the basin fails.

## Main success scenario
1. The system attempts to retrieve the model series of the configured basin, and the retrieval fails.
2. The system keeps showing, from the most recently retrieved model series, the temperature at the latest time step that is not later than the current time. The time of the last successful retrieval stays unchanged.
3. The system tries again later, within the limits of NFR-003.
4. A retrieval succeeds within 48 hours after the last successful retrieval.
5. The system shows the temperature from the new model series and the time of this retrieval, as described in UC-002.

## Alternative flows
- **A1 (from step 1):** Alplakes rejects the request as too frequent (HTTP 429). The system sends no further request for a model series within 1 hour after this response. Continues at step 2.
- **A2 (from step 1):** Alplakes no longer offers the configured basin. The system handles this as a failed retrieval. Continues at step 2; if Alplakes never offers the basin again, E1 follows.

## Error flows
- **E1 (from step 3):** 48 hours pass since the last successful retrieval without another one succeeding. The water temperature sensor becomes unavailable. When a retrieval later succeeds, the system shows values again as described in UC-002.
- **E2 (from step 1):** Home Assistant has started and no retrieval has succeeded since, e.g. because Alplakes is unavailable after a restart. The water temperature sensor is unavailable, even if a model series was retrieved before the restart. It shows values after the first successful retrieval.

## Postconditions
- **Success:** The outage is bridged. The water temperature sensor shows values throughout and, after recovery, shows fresh data.
- **Minimal guarantees:** The water temperature sensor never shows a value when the last successful retrieval is more than 48 hours ago, or when no retrieval has succeeded since Home Assistant last started. The limits of NFR-003 also hold during an outage.

## Assumptions
- The model series reaches at least 48 hours beyond the time of its retrieval; about 4 days were observed (2026-12-21). If a series were shorter, the sensor would show the value of its last time step until the 48-hour limit is reached. No requirement covers this case.

## Acceptance criteria
- **UC-005-AC1 (main):** Given the last successful retrieval was at time T and retrievals fail since then, when the current time is T + 47 hours, then the sensor shows the temperature at the latest time step not later than the current time from the model series retrieved at T, and the time of the last successful retrieval is T.
- **UC-005-AC2 (main):** Given retrievals failed after T, when a retrieval succeeds at T + 20 hours, then the sensor shows the temperature from the new model series and T + 20 hours as the time of the last successful retrieval.
- **UC-005-AC3 (A1):** Given Alplakes answers a request for a model series with HTTP 429, then no further request for a model series is sent within 1 hour after that response, and no more than 24 requests per configured basin are sent within any 24-hour window.
- **UC-005-AC4 (A2):** Given Alplakes no longer offers basin X, then retrievals for X count as failed, and the sensor of X behaves as in UC-005-AC1 and UC-005-AC5.
- **UC-005-AC5 (E1):** Given the last successful retrieval was at time T, when the current time passes T + 48 hours without a successful retrieval, then the sensor is unavailable; when a retrieval later succeeds, the sensor shows values again.
- **UC-005-AC6 (E2):** Given a model series was retrieved before a Home Assistant restart and no retrieval has succeeded since the restart, then the sensor is unavailable; after the first successful retrieval, it shows values.
- **UC-005-AC7 (main):** Over a season (May–September), the water temperature sensor is available at least 99 % of the time, excluding periods in which the Alplakes API is unavailable (NFR-006).
