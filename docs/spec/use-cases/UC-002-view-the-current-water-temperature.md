# UC-002: View the current water temperature

Status: Draft | Date: 2026-12-24 | Spec version: 0.4

**Primary actor:** Lake swimmer
**Goals:** G-02
**Covered requirements:** FR-004, FR-005, FR-010
**Related NFRs:** NFR-003, NFR-005, NFR-008

**Preconditions:** A basin is a configured basin (UC-001), and at least one retrieval for it has succeeded since Home Assistant last started (FR-015).
**Trigger:** The lake swimmer looks at the basin's water temperature sensor, e.g. on a dashboard.

## Main success scenario
1. The lake swimmer opens a view that shows the water temperature sensor of the configured basin.
2. The system shows the 1D model temperature of the basin's top layer, in °C, at the latest time step that is not later than the current time, taken from the most recently retrieved model series.
3. The system shows the time of the last successful retrieval for the basin.
4. The system shows the attribution with the water temperature sensor.

## Alternative flows
- **A1 (from step 2):** The current time passes the next time step without a new retrieval. The system shows the temperature of that time step from the most recently retrieved model series; the time of the last successful retrieval stays unchanged. Rejoins at step 3.
- **A2 (from step 2):** In normal operation, the system retrieves the basin's model series again, at least once every 6 hours, and the retrieval succeeds. The system shows the temperature from the new model series and the time of this retrieval. Rejoins at step 4.

## Error flows
- **E1 (from A2):** The retrieval fails, or it returns no valid temperature for the current time. This does not count as a successful retrieval. The system keeps showing the value as in steps 2 to 4 from the most recently retrieved model series, and the time of the last successful retrieval stays unchanged. The further behavior, including the 48-hour limit, is described in UC-005.

## Postconditions
- **Success:** The lake swimmer sees the current water temperature of the basin (°C), the time of the last successful retrieval, and the attribution.
- **Minimal guarantees:** The water temperature sensor never shows a value from a time step later than the current time. The attribution is always shown with the sensor. The time shown is always that of an actually successful retrieval.

## Acceptance criteria
- **UC-002-AC1 (main):** Given a model series with time steps 10:00, 13:00 and 16:00 and the current time 14:30, when the lake swimmer looks at the water temperature sensor, then it shows the top-layer temperature of the 13:00 time step in °C.
- **UC-002-AC2 (main):** Given the last successful retrieval happened at time T, then the water temperature sensor shows T as the time of the last successful retrieval.
- **UC-002-AC3 (main):** Given any configured basin, then its water temperature sensor carries the attribution "Data: Alplakes, Eawag (CC BY 4.0)".
- **UC-002-AC4 (A1):** Given the sensor shows the 13:00 value and no new retrieval takes place, when the current time passes 16:00, then the sensor shows the 16:00 value and the time of the last successful retrieval is unchanged.
- **UC-002-AC5 (A2):** Given normal operation over 24 hours, then the model series of the basin has been retrieved at least once in every 6-hour period, no more than 24 requests have been sent for the basin, and every request carried a User-Agent with the integration's name, version and public repository URL.
- **UC-002-AC6 (A2):** Given a new retrieval succeeds with a changed model series, then the sensor shows the temperature from the new model series and the time of this retrieval.
- **UC-002-AC7 (E1):** Given a retrieval fails or contains no valid temperature for the current time, then the sensor keeps showing the value from the most recently retrieved model series and the time of the last successful retrieval is unchanged.
