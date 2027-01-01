# UC-003: Use the water temperature in an automation

Status: Draft | Date: 2026-12-24 | Spec version: 0.4

**Primary actor:** Automation tinkerer
**Goals:** G-03
**Covered requirements:** FR-009

**Preconditions:** A basin is a configured basin (UC-001), and its water temperature sensor shows values (UC-002).
**Trigger:** The automation tinkerer creates an automation that uses the water temperature sensor, e.g. a notification when the temperature rises above 18 °C.

## Main success scenario
1. The automation tinkerer selects the water temperature sensor of the configured basin as input of a Home Assistant automation.
2. The system provides the water temperature sensor's value, as described in UC-002, under a fixed identity.
3. Home Assistant restarts, or the integration is updated to a new version.
4. The system provides the water temperature sensor under the same identity as before.
5. The automation keeps working with the water temperature sensor, without any change by the automation tinkerer.

## Alternative flows
- **A1 (from step 3):** The integration update changes the basin name of the configured basin, e.g. a corrected spelling. The system shows the new basin name, and the water temperature sensor keeps the same identity. Rejoins at step 5.

## Error flows
- **E1 (from step 2 or 4):** The water temperature sensor is unavailable, e.g. before the first successful retrieval since Home Assistant started (FR-015) or after 48 hours without a successful retrieval (FR-008). The system provides the state "unavailable" instead of a temperature value. The sensor keeps its identity, and as soon as values are available again the automation receives them without any change.

## Postconditions
- **Success:** Automations that use the water temperature sensor keep working across Home Assistant restarts and integration updates.
- **Minimal guarantees:** The identity of the water temperature sensor never changes across restarts and updates, even when the sensor is unavailable or its basin name changes.

## Acceptance criteria
- **UC-003-AC1 (main):** Given an automation uses the water temperature sensor of basin X, when Home Assistant restarts, then the water temperature sensor of X has the same identity as before the restart and the automation still refers to it.
- **UC-003-AC2 (main):** Given an automation uses the water temperature sensor of basin X, when the integration is updated to a new version, then the water temperature sensor of X has the same identity as before the update.
- **UC-003-AC3 (A1):** Given an integration update changes the basin name of X, when the update has been installed, then the new basin name is shown and the identity of the water temperature sensor of X is unchanged.
- **UC-003-AC4 (E1):** Given the water temperature sensor of X is unavailable, then it reports the state "unavailable" and no temperature value, and its identity is unchanged; when values are available again, the same sensor shows them.
