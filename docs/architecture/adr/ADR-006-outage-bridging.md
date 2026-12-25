# ADR-006: Current value and outage bridging from the in-memory series

Status: Proposed | Date: 2026-12-25

## Context
One retrieval returns the model series for about 5 days in 3-hour time steps. The sensor shows the value of the latest time step not later than now (FR-004), so the value must advance at each time step without a new retrieval. After a failed retrieval it keeps showing values from the last retrieved series and becomes unavailable 48 h after the last success (FR-008). After a Home Assistant start it stays unavailable until the first success (FR-015). It shows when the last successful retrieval happened (FR-005). By default a Home Assistant coordinator entity becomes unavailable on the first failed update, and coordinator ticks are not aligned to the time steps of the series.

## Decision drivers
- FR-004: value of the latest time step not later than now.
- FR-005: time of the last successful retrieval.
- FR-008, UC-005: bridge failures for 48 h, then unavailable.
- FR-015: no persistence across restarts.
- NFR-006: availability per season.
- ADR-003, ADR-005.

## Considered options
1. The coordinator reports failures as usual and keeps the last series and success time in memory; the sensor decides availability itself and sets a timer to the next time step or the 48-hour limit.
2. Like option 1, but without a timer; the value is recomputed only at coordinator ticks.
3. The coordinator hides failures and returns the old series as if the retrieval had succeeded.
4. Store values with Home Assistant's restore state.

## Decision
We use option 1. The coordinator raises `UpdateFailed` on every failure, so logging and diagnostics stay standard. It keeps the last successfully retrieved series and the time of that retrieval in memory only. The sensor is available while a series exists and the last success is less than 48 h ago. Its value comes from a pure function that picks the latest time step not later than now. The sensor schedules a point-in-time callback for the earlier of the next time step and the end of the 48 hours, and writes its state then. The time of the last successful retrieval is a state attribute (FR-005), next to the attribution (FR-010).

A response counts as invalid data, and so as a failed retrieval, if it has no time step not later than now, no values, or a unit other than °C. The request window starts 6 h before now (ADR-003), so a valid response always has such a time step.

## Consequences
- **Positive:** FR-004 and FR-008 hold to the minute, independently of the polling interval. The framework's error handling stays intact. The selection logic is a pure function that is easy to test.
- **Negative:** Overriding `available` and adding a timer goes beyond the plain coordinator pattern, so this part needs careful tests (time travel in tests).
- **Follow-ups:** Value selection function; availability rule; timer handling on add and remove; tests for UC-002 and UC-005.

## Rejected options
**No timer** is the simplest option but lets the value lag up to 3 h behind the time steps (breaks FR-004) and ends the 48 hours up to 3 h late (breaks FR-008).

**Hiding failures** makes Home Assistant see every retrieval as a success, so its error state and logging no longer work, and the code works against the framework.

**Restore state** breaks FR-015 and is excluded.

## Sources
- [Fetching data with a coordinator (Home Assistant developer docs)](https://developers.home-assistant.io/docs/integration_fetching_data)
