# UC-001: Add a basin

Status: Draft | Date: 2026-12-24 | Spec version: 0.4

**Primary actor:** Lake swimmer
**Goals:** G-01, G-05
**Covered requirements:** FR-001, FR-003, FR-006, FR-011, FR-012, FR-015
**Related NFRs:** NFR-002

**Preconditions:** The integration is installed in Home Assistant through HACS.
**Trigger:** The lake swimmer starts adding a basin in the Home Assistant UI.

## Main success scenario
1. The lake swimmer starts adding a basin in the Home Assistant UI.
2. The system retrieves the basins from Alplakes. It shows them for selection: every basin covered by the 1D model except research variants, each known basin with its basin name.
3. The lake swimmer selects a basin and confirms.
4. The system creates a configured basin for the selected basin, together with exactly one water temperature sensor with the unit °C.
5. The system shows the water temperature sensor as unavailable until the first successful retrieval for the basin, and then shows its value as described in UC-002.

## Alternative flows
- **A1 (from step 1):** Other basins are already configured. The system handles the new basin independently of them; existing configured basins and their water temperature sensors stay unchanged. If the integration has already been added, the lake swimmer adds the basin to it; otherwise adding the integration and the first basin happen in one go. Rejoins at step 2.
- **A2 (from step 2):** A basin offered by Alplakes is not a known basin. The system shows it with a readable form of its Alplakes identifier, and it can be selected like any other basin. Rejoins at step 3.

## Error flows
- **E1 (from step 2):** The basins cannot be retrieved from Alplakes (e.g. Alplakes is unavailable or rejects the request as too frequent). The system tells the lake swimmer that Alplakes is unreachable, creates no configured basin, and lets the lake swimmer try again; trying again restarts at step 2.
- **E2 (from step 3):** The selected basin is already configured. The system rejects the selection, tells the lake swimmer that this basin is already configured, and creates nothing.

## Postconditions
- **Success:** The selected basin is a configured basin with exactly one water temperature sensor (°C). The sensor is unavailable until the first successful retrieval.
- **Minimal guarantees:** Without a confirmed selection, no configured basin is created. A basin is never configured twice. Configured basins that existed before are not changed.

## Acceptance criteria
- **UC-001-AC1 (main):** Given the integration is installed and Alplakes is reachable, when the lake swimmer adds the integration through the UI and selects a basin, then exactly one configured basin and exactly one water temperature sensor with the unit °C exist for that basin, and no configuration file was edited.
- **UC-001-AC2 (main):** Given the basin list is shown, then it contains every basin covered by the 1D model except research variants, and every known basin appears with its basin name.
- **UC-001-AC3 (main):** Given a basin has just been added and no retrieval for it has succeeded yet, then its water temperature sensor is unavailable.
- **UC-001-AC4 (main):** Given a first-time user who has installed the integration through HACS, when they add one basin, then they complete it in under 5 minutes (NFR-002).
- **UC-001-AC5 (A1):** Given basin X is already configured, when the lake swimmer adds a different basin Y, then X and Y are both configured, each with its own water temperature sensor, and the sensor of X is unchanged.
- **UC-001-AC6 (A2):** Given Alplakes offers a basin that is not a known basin, when the basin list is shown, then that basin appears with a readable form of its Alplakes identifier and can be selected.
- **UC-001-AC7 (E1):** Given the basins cannot be retrieved from Alplakes, when the lake swimmer starts adding a basin, then the system says that Alplakes is unreachable, no configured basin is created, and trying again is possible.
- **UC-001-AC8 (E1):** Given a first attempt failed because Alplakes was unreachable, when Alplakes is reachable again and the lake swimmer tries again, then the basin list is shown.
- **UC-001-AC9 (E2):** Given basin X is already configured, when the lake swimmer selects X again, then the system rejects it with a message that X is already configured and no second configured basin or sensor is created.
