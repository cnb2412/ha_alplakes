# UC-004: Remove a basin

Status: Draft | Date: 2026-12-24 | Spec version: 0.4

**Primary actor:** Lake swimmer
**Goals:** G-03, G-04, G-05
**Covered requirements:** FR-007, FR-014
**Related NFRs:** NFR-003

**Preconditions:** A basin is a configured basin (UC-001).
**Trigger:** The lake swimmer no longer needs the basin and removes it in the Home Assistant UI.

## Main success scenario
1. The lake swimmer chooses to remove the configured basin in the Home Assistant UI.
2. The system removes the configured basin and its water temperature sensor.
3. The system sends no further requests for the removed basin.
4. The system leaves all other configured basins and their water temperature sensors unchanged.

## Alternative flows
- **A1 (after step 4):** Later, the lake swimmer adds the same basin again. This follows UC-001 as for any basin that is not configured.

## Error flows
- **E1 (from step 2):** A retrieval for the basin is in progress while it is removed. The system discards its result; the water temperature sensor is not recreated, and no further requests for the basin are sent.
- **E2 (from step 1):** Alplakes is unreachable. The system removes the configured basin and its water temperature sensor all the same; removal does not depend on Alplakes.

## Postconditions
- **Success:** The basin is no longer configured, its water temperature sensor no longer exists, and no requests for it are sent.
- **Minimal guarantees:** Removing one configured basin never changes other configured basins or their water temperature sensors.

## Acceptance criteria
- **UC-004-AC1 (main):** Given basin X is configured, when the lake swimmer removes X in the UI, then X is no longer a configured basin and its water temperature sensor no longer exists.
- **UC-004-AC2 (main):** Given basin X has been removed, then no request for X is sent to Alplakes afterwards.
- **UC-004-AC3 (main):** Given basins X and Y are configured, when X is removed, then Y and its water temperature sensor are unchanged and keep being updated.
- **UC-004-AC4 (A1):** Given basin X has been removed, when the lake swimmer adds X again, then X is configured as in UC-001 with exactly one water temperature sensor.
- **UC-004-AC5 (E1):** Given a retrieval for X is in progress, when X is removed, then the water temperature sensor of X is not recreated when the retrieval completes, and no further request for X is sent.
- **UC-004-AC6 (E2):** Given Alplakes is unreachable, when the lake swimmer removes X, then X and its water temperature sensor are removed.
